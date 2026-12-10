"""A save state made on a computer with numpy 2 loads where numpy 1 is installed (the phone), and a state that cannot be
read is reported as an error instead of ending the game."""
import collections
import io
import os
import pickle
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from khvcemu.savestate import StateError, _CompatUnpickler  # noqa: E402


def global_ref(module: str, name: str) -> bytes:
    """A pickle that only looks up module.name (protocol 0 GLOBAL opcode)."""
    return b"c" + module.encode() + b"\n" + name.encode() + b"\n."


class NumpyNamesTests(unittest.TestCase):
    def test_a_missing_numpy_core_module_is_tried_under_its_numpy_1_name(self):
        with self.assertRaises(ModuleNotFoundError) as caught:
            _CompatUnpickler(io.BytesIO(global_ref("numpy._core.no_such_module", "thing"))).load()
        self.assertIn("numpy.core.no_such_module", str(caught.exception))       # the fallback name was the one tried

    def test_other_modules_are_refused_before_import(self):
        with self.assertRaises(StateError) as caught:
            _CompatUnpickler(io.BytesIO(global_ref("no_such_package.x", "thing"))).load()
        self.assertIn("no_such_package", str(caught.exception))

    def test_an_array_round_trips(self):
        import pickle
        arr = np.arange(12, dtype=np.uint16).reshape(3, 4)
        back = _CompatUnpickler(io.BytesIO(pickle.dumps(arr))).load()
        self.assertTrue((back == arr).all())

    def test_the_old_package_name_is_still_mapped(self):
        cls = _CompatUnpickler(io.BytesIO(global_ref("khemu.files", "File"))).load()
        self.assertEqual(cls.__module__, "khvcemu.files")


@unittest.skipUnless(os.environ.get("KH_DUMP"), "needs the game files (KH_DUMP)")
class UnreadableStateTests(unittest.TestCase):
    def test_a_state_that_cannot_be_decoded_is_a_state_error_and_changes_nothing(self):
        import tempfile
        from unittest import mock

        from khvcemu import savestate
        from khvcemu.runtime import Emulator
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        emu = Emulator(os.environ["KH_DUMP"], tempfile.mkdtemp(), realtime=False, audio=False, log=lambda s: None)
        emu.start()
        for _ in range(300):
            emu.advance(10)
            emu.run_due()
        path = os.path.join(tempfile.mkdtemp(), "s.khs")
        emu.save_state(path)
        clock = emu.clock_ms()

        class Broken(savestate._Unpickler):
            def load(self):
                raise ModuleNotFoundError("No module named 'somewhere_else'")

        with mock.patch.object(savestate, "_Unpickler", Broken):
            with self.assertRaises(savestate.StateError) as caught:
                emu.load_state(path)
        self.assertIn("cannot be read here", str(caught.exception))
        self.assertEqual(emu.clock_ms(), clock, "nothing was changed")
        emu.advance(100)                                   # and the game still runs
        emu.run_due()


@unittest.skipUnless(os.environ.get("KH_DUMP"), "needs the game files (KH_DUMP)")
class ResumeVersusRewindTests(unittest.TestCase):
    """Continue loads the newest state and is a resume; an older state is a rewind."""

    def boot(self, data_dir, logs):
        from khvcemu.runtime import Emulator
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        emu = Emulator(os.environ["KH_DUMP"], data_dir, realtime=False, audio=False, log=logs.append)
        emu.start()
        for _ in range(300):
            emu.advance(10)
            emu.run_due()
        return emu

    def test_the_newest_autosave_resumes_and_an_older_one_rewinds(self):
        import tempfile

        from khvcemu import savestate
        data = tempfile.mkdtemp()
        emu = self.boot(data, [])
        slots = savestate.StateSlots(emu)
        slots.autosave()
        slots.autosave()
        emu.playtime.save()
        marks = [self.payload(slots.path(s))["playtime_mark"] for s in (0, "auto2")]
        self.assertEqual(marks[0]["seq"], marks[1]["seq"] + 1, "the second state's number is one higher")

        logs = []
        fresh = self.boot(data, logs)               # a new process, as Continue starts
        fresh_slots = savestate.StateSlots(fresh)
        fresh_slots.load(0)                          # the newest
        self.assertTrue(any("resumed from the newest save state" in m for m in logs), logs)
        fresh_slots.load("auto2")
        self.assertTrue(any("went back to an earlier save state" in m for m in logs), logs)

    @staticmethod
    def payload(path):
        import struct
        import zlib

        from khvcemu.savestate import MAGIC
        with open(path, "rb") as f:
            data = f.read()
        hlen = struct.unpack_from("<I", data, len(MAGIC))[0]
        return _CompatUnpickler(io.BytesIO(zlib.decompress(data[len(MAGIC) + 4 + hlen:]))).load()


class _Evil:
    def __reduce__(self):
        return (os.system, ("exit 0",))


class AllowListTests(unittest.TestCase):
    def load(self, data):
        return _CompatUnpickler(io.BytesIO(data)).load()

    def test_code_running_globals_are_refused(self):
        for module, name in (("os", "system"), ("builtins", "eval"), ("builtins", "getattr"),
                             ("khvcemu.savestate", "os.system"), ("khvcemu.savestate", "load_state"),
                             ("khvcemu.runtime", "Emulator")):
            with self.subTest(module=module, name=name), self.assertRaises(StateError):
                self.load(global_ref(module, name))

    def test_a_pickled_os_system_call_is_refused(self):
        with self.assertRaises(StateError) as caught:
            self.load(pickle.dumps(_Evil()))
        self.assertIn("system", str(caught.exception))

    def test_state_classes_load(self):
        self.assertEqual(self.load(global_ref("khvcemu.runtime", "Timer")).__name__, "Timer")
        self.assertEqual(self.load(global_ref("khvcemu.files", "File")).__name__, "File")

    def test_arrays_scalars_and_containers_load(self):
        data = {"a": np.arange(12, dtype=np.uint16).reshape(3, 4)[:, ::2], "c": np.arange(4),
                "s": np.uint16(7), "set": {1}, "b": bytearray(b"x"), "d": collections.deque([1])}
        back = self.load(pickle.dumps(data, protocol=pickle.HIGHEST_PROTOCOL))
        self.assertTrue(np.array_equal(back["a"], data["a"]))
        self.assertTrue(np.array_equal(back["c"], data["c"]))
        self.assertEqual(back["s"], data["s"])
        self.assertEqual(back["set"], {1})
        self.assertEqual(back["b"], bytearray(b"x"))
        self.assertEqual(back["d"], collections.deque([1]))


class CanonPathTests(unittest.TestCase):
    def test_paths_never_leave_the_games_folder(self):
        from khvcemu.files import canon
        self.assertEqual(canon("../../x.dat"), "x.dat")
        self.assertEqual(canon("C:/Windows/x.dat"), "Windows/x.dat")
        self.assertEqual(canon("a/../b.dat"), "a/b.dat")
        self.assertEqual(canon("fs:/~/a/b.dat"), "a/b.dat")


if __name__ == "__main__":
    unittest.main()
