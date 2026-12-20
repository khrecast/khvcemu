import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from khvcemu import language, m3g
from khvcemu.display import Display
from khvcemu.files import Vfs
from khvcemu.playtime import PlayTimer
from khvcemu.runtime import Emulator
from khvcemu.savestate import StateSlots


def section(comp, body, declared_size):
    payload = struct.pack("<BII", comp, len(body) + 13, declared_size) + body
    return payload + struct.pack("<I", zlib.adler32(payload))


def object_bytes(obj_type, body):
    return struct.pack("<BI", obj_type, len(body)) + body


class ReadSectionsTests(unittest.TestCase):
    def test_round_trip_at_limit(self):
        sections = [(0, b"Good morning"), (1, b"Good evening")]
        for ident in (m3g.IDENT, m3g.SWERVE_IDENT):
            with self.subTest(ident=ident):
                data = m3g.write_sections(sections, ident)
                self.assertEqual(m3g.read_sections(data, limit=12), sections)
                self.assertEqual(m3g.read_sections(data), sections)

    def test_empty_sections_at_zero_limit(self):
        sections = [(0, b""), (1, b"")]
        self.assertEqual(m3g.read_sections(m3g.write_sections(sections), limit=0), sections)

    def test_without_limit_keeps_legacy_behavior(self):
        body = b"Hello"
        payload = section(2, body, 999)
        data = m3g.IDENT + payload[:-4] + b"oops" + b"extra"
        self.assertEqual(m3g.read_sections(data), [(2, body)])

    def test_rejects_invalid_section_framing(self):
        valid = section(0, b"Hello", 5)
        cases = {
            "zero length": struct.pack("<BII", 0, 0, 0) + b"\0" * 4,
            "short length": struct.pack("<BII", 0, 12, 0) + b"\0" * 4,
            "past end of file": valid[:-1],
            "unknown compression": section(2, b"Hello", 5),
            "bad checksum": valid[:-1] + bytes([valid[-1] ^ 1]),
            "trailing bytes": valid + b"extra",
        }
        for problem, payload in cases.items():
            with self.subTest(problem=problem):
                with self.assertRaises(ValueError):
                    m3g.read_sections(m3g.IDENT + payload, limit=32)

    def test_rejects_sizes_over_limit(self):
        cases = {
            "declared": section(0, b"Hello", 33),
            "uncompressed": section(0, b"Hello" * 10, 5),
            "inflated": section(1, zlib.compress(b"Hello" * 1000), 5),
        }
        for problem, payload in cases.items():
            with self.subTest(problem=problem):
                with self.assertRaisesRegex(ValueError, "limit"):
                    m3g.read_sections(m3g.IDENT + payload, limit=32)

    def test_rejects_size_mismatches(self):
        for comp, body in ((0, b"Hello"), (1, zlib.compress(b"Hello"))):
            with self.subTest(comp=comp):
                with self.assertRaisesRegex(ValueError, "declaration"):
                    m3g.read_sections(m3g.IDENT + section(comp, body, 4), limit=32)

    def test_rejects_invalid_zlib_payloads(self):
        compressed = zlib.compress(b"Hello")
        cases = {
            "truncated stream": compressed[:-1],
            "trailing bytes": compressed + b"extra",
            "second stream": compressed + zlib.compress(b""),
            "invalid stream": b"Hello",
        }
        for problem, body in cases.items():
            with self.subTest(problem=problem):
                with self.assertRaises(ValueError):
                    m3g.read_sections(m3g.IDENT + section(1, body, 5), limit=32)


class UserParamsTests(unittest.TestCase):
    def test_reads_two_objects_from_a_section(self):
        first = (struct.pack("<5I", 42, 2, 7, 8, 2)
                 + struct.pack("<II", 10, 5) + b"Hello"
                 + struct.pack("<II", 11, 0) + b"first tail")
        second = struct.pack("<3I", 99, 0, 0) + b"second tail"
        raw = object_bytes(9, first) + object_bytes(10, second)
        data = m3g.write_sections([(1, raw)])
        [(comp, decoded)] = m3g.read_sections(data, limit=len(raw))
        self.assertEqual(comp, 1)
        self.assertEqual(m3g.user_params(decoded), [
            (9, 42, [7, 8], [(10, b"Hello"), (11, b"")], b"first tail"),
            (10, 99, [], [], b"second tail"),
        ])

    def test_rejects_out_of_bounds_object_data(self):
        next_object = object_bytes(9, struct.pack("<3I", 0, 0, 0))
        cases = {
            "short object header": b"\x09\x0c",
            "object exceeds section": struct.pack("<BI", 9, 13) + struct.pack("<3I", 0, 0, 0),
            "short object data": object_bytes(9, struct.pack("<2I", 1, 0)) + next_object,
            "missing track index": object_bytes(9, struct.pack("<3I", 1, 2, 7)) + next_object,
            "missing parameter count": object_bytes(9, struct.pack("<3I", 1, 1, 7)) + next_object,
            "short parameter header": object_bytes(9, struct.pack("<4I", 1, 0, 1, 2)) + next_object,
            "parameter exceeds object": object_bytes(9, struct.pack("<5I", 1, 0, 1, 2, 5)
                                                     + b"Hi") + next_object,
        }
        for problem, raw in cases.items():
            with self.subTest(problem=problem):
                with self.assertRaises(ValueError):
                    m3g.user_params(raw)


class MatchLabelsTests(unittest.TestCase):
    def test_language_lines_fixture(self):
        fixture = Path(__file__).with_name("fixtures") / "language_lines.json"
        for case in json.loads(fixture.read_text(encoding="utf-8")):
            with self.subTest(case=case["name"]):
                pairs = case["pairs"]
                if "error" in case:
                    with self.assertRaisesRegex(language.LanguageError, case["error"]):
                        language.match_labels(pairs)
                else:
                    labels, loading = language.match_labels(pairs)
                    self.assertEqual(labels, case["labels"])
                    self.assertEqual(loading, tuple(case["loading"]))


def game_object(params=((10, b"Munny"),), *, obj_type=9, user_id=42,
                tracks=(7, 8), rest=b"object tail"):
    body = struct.pack("<II", user_id, len(tracks))
    body += struct.pack(f"<{len(tracks)}I", *tracks)
    body += struct.pack("<I", len(params))
    for key, data in params:
        body += struct.pack("<II", key, len(data)) + data
    return object_bytes(obj_type, body + rest)


def game_file(raw, *, header=b"made-up header", compression=1):
    return m3g.write_sections([(0, header), (compression, raw)])


class LoadFolderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.log = []
        self.originals = {"menu.m3g": game_file(game_object())}

    def load(self):
        return language.load_folder(self.folder, self.originals.get, self.log.append)

    def test_accepts_different_text_lengths_and_pairs_latin1_lines(self):
        old = game_object(((10, b"\0SUMMARY\x01\x1fEXP\tLoading...\n"),
                           (11, b"Hello"), (12, b"Level")))
        new = game_object(((10, b"RESUMEN\x02Experiencia\0Cargando....."),
                           (11, b"Hola\0Otra l\xednea"), (12, b"Categor\xeda")))
        self.originals["menu.m3g"] = game_file(old)
        data = game_file(new, header=b"changed header with a different length")
        (self.folder / "MENU.M3G").write_bytes(data)
        (self.folder / "unknown.m3g").write_bytes(b" " * (256 * 1024 + 1))

        pack = self.load()

        self.assertEqual(pack.files, {"menu.m3g": data})
        self.assertEqual(pack.labels, {"RESUMEN": "SUMMARY", "Experiencia": "EXP", "Categoría": "Level"})
        self.assertEqual(pack.loading, ("Loading", "Cargando"))
        self.assertEqual(pack.lines, {
            "SUMMARY": {"RESUMEN"}, "EXP": {"Experiencia"},
            "Loading...": {"Cargando....."}, "Level": {"Categoría"},
        })
        self.assertTrue(any("unknown.m3g" in message and "matching" in message for message in self.log))

    def test_other_files_are_counted_without_opening_them(self):
        (self.folder / "menu.m3g").write_bytes(game_file(game_object()))
        (self.folder / "run.bat").write_text("echo Example", encoding="utf-8")
        (self.folder / "run.py").write_text("print('Example')", encoding="utf-8")
        (self.folder / "nested.m3g").mkdir()
        (self.folder / "nested.m3g" / "ignored.m3g").write_bytes(b"")
        with mock.patch("builtins.open", wraps=open) as builtin_open, mock.patch("io.open", wraps=io.open) as io_open:
            pack = self.load()
        self.assertEqual(list(pack.files), ["menu.m3g"])
        for call in builtin_open.call_args_list + io_open.call_args_list:
            self.assertNotIn(Path(call.args[0]).suffix, {".bat", ".py"})
        self.assertTrue(any("Ignored 2 " in message for message in self.log))

    def test_rejects_folders_without_a_usable_file(self):
        with self.assertRaisesRegex(language.LanguageError, "No usable"):
            self.load()
        (self.folder / "unknown.m3g").write_bytes(b"")
        with self.assertRaisesRegex(language.LanguageError, "No usable"):
            self.load()

    def test_rejects_oversized_file_and_section(self):
        path = self.folder / "menu.m3g"
        for data, reason in [
            (b" " * (256 * 1024 + 1), "256 KiB"),
            (game_file(game_object(rest=b" " * (1024 * 1024))), "section size exceeds limit"),
        ]:
            with self.subTest(reason=reason):
                path.write_bytes(data)
                with self.assertRaisesRegex(language.LanguageError, rf"menu\.m3g:.*{reason}"):
                    self.load()

    def test_rejects_invalid_m3g_in_either_file(self):
        path = self.folder / "menu.m3g"
        data = self.originals[path.name]
        broken = data[:-1] + bytes([data[-1] ^ 1])
        for old, new in ((data, broken), (broken, data)):
            with self.subTest(original_is_broken=(old == broken)):
                self.originals[path.name] = old
                path.write_bytes(new)
                with self.assertRaisesRegex(language.LanguageError, r"menu\.m3g:.*checksum"):
                    self.load()

    def test_rejects_layout_changes(self):
        path = self.folder / "menu.m3g"
        for reason, data in [
            ("section count", m3g.write_sections([(0, b"header only")])),
            ("section compression", game_file(game_object(), compression=0)),
            ("object count", game_file(game_object() + game_object())),
            ("object type", game_file(game_object(obj_type=10))),
            ("user ID", game_file(game_object(user_id=9))),
            ("animation tracks", game_file(game_object(tracks=(8, 7)))),
            ("parameter IDs", game_file(game_object(((11, b"Munny"),)))),
            ("parameter IDs", game_file(game_object(()))),
            ("remaining object data", game_file(game_object(rest=b"changed"))),
            ("object header", game_file(b"\x09")),
        ]:
            with self.subTest(reason=reason):
                path.write_bytes(data)
                with self.assertRaisesRegex(language.LanguageError, rf"menu\.m3g:.*{reason}"):
                    self.load()

    def test_rejects_label_in_parameter_with_a_different_line_count(self):
        path = self.folder / "menu.m3g"
        path.write_bytes(game_file(game_object(((10, b"Monedas\0M\xe1s"),))))
        for english in (b"Munny", b'setLabel "Score"'):
            with self.subTest(english=english):
                self.originals[path.name] = game_file(game_object(((10, english),)))
                with self.assertRaisesRegex(language.LanguageError, r"menu\.m3g:.*label.*line count"):
                    self.load()


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.folder = root / "language"
        self.folder.mkdir()
        self.base = root / "base"
        self.base.mkdir()
        self.original = game_file(game_object())
        self.translation = game_file(game_object(((10, b"Monedas"),)))
        (self.base / "menu.m3g").write_bytes(self.original)
        (self.folder / "menu.m3g").write_bytes(self.translation)
        self.log = []
        vfs = Vfs([str(self.base)], str(root / "overlay"), self.log.append)
        self.emu = SimpleNamespace(vfs=vfs, log=self.log.append, text_labels={},
                                   loading_words=("Loading",), playtime=SimpleNamespace(notices=deque()))

    def test_empty_folder_leaves_emulator_alone(self):
        empty = self.folder / "empty"
        empty.mkdir()
        self.assertFalse(language.install(self.emu, ""))
        self.assertFalse(language.install(self.emu, empty))
        self.assertEqual(self.emu.vfs.read_file("menu.m3g"), self.original)
        self.assertEqual(self.emu.vfs.patchers, {})
        self.assertEqual(self.emu.text_labels, {})
        self.assertEqual(self.emu.loading_words, ("Loading",))
        self.assertEqual(self.log, [])
        self.assertFalse(self.emu.playtime.notices)

    def test_serves_translated_bytes_without_changing_the_game_file(self):
        self.assertTrue(language.install(self.emu, self.folder))
        self.assertEqual(self.emu.vfs.read_file("menu.m3g"), self.translation)
        self.assertEqual((self.base / "menu.m3g").read_bytes(), self.original)
        self.assertFalse(self.emu.playtime.notices)

    def test_keeps_existing_patcher_and_serves_replacement_after_remove(self):
        vfs = self.emu.vfs
        loading_original = game_file(game_object(((10, b"Loading..."),)))
        loading_translation = game_file(game_object(((10, b"Cargando..."),)))
        (self.base / "loading.m3g").write_bytes(loading_original)
        (self.folder / "loading.m3g").write_bytes(loading_translation)

        def patch_header(data):
            sections = m3g.read_sections(data)
            sections[0] = (0, b"patched header")
            return m3g.write_sections(sections)

        vfs.patchers["menu.m3g"] = patch_header
        self.assertEqual(vfs.read_file("menu.m3g"), patch_header(self.original))

        self.assertTrue(language.install(self.emu, self.folder))
        self.assertEqual(self.emu.text_labels, {"Monedas": "Munny"})
        self.assertEqual(self.emu.loading_words, ("Loading", "Cargando"))
        self.assertEqual(vfs.read_file("loading.m3g"), loading_translation)
        self.assertEqual(vfs.read_file("MENU.M3G"), patch_header(self.translation))
        self.assertTrue(vfs.remove("menu.m3g"))
        self.assertEqual(vfs.read_file("menu.m3g"), patch_header(self.translation))
        self.assertEqual((self.base / "menu.m3g").read_bytes(), self.original)
        self.assertEqual((self.base / "loading.m3g").read_bytes(), loading_original)
        self.assertEqual({path.name for path in self.base.iterdir()}, {"menu.m3g", "loading.m3g"})
        self.assertEqual((self.folder / "menu.m3g").read_bytes(), self.translation)
        self.assertEqual(sum("Installed" in message for message in self.log), 1)

    def test_rejected_file_leaves_all_files_and_recognition_unchanged(self):
        (self.base / "z.m3g").write_bytes(self.original)
        (self.folder / "z.m3g").write_bytes(b"invalid M3G")
        patcher = mock.Mock(side_effect=lambda data: data)
        self.emu.vfs.patchers["menu.m3g"] = patcher
        self.emu.text_labels = {"Puntos": "Score"}
        self.emu.loading_words = ("Loading", "Cargando")

        self.assertFalse(language.install(self.emu, self.folder))
        self.assertEqual(self.emu.vfs.patchers, {"menu.m3g": patcher})
        self.assertEqual(self.emu.vfs.read_file("menu.m3g"), self.original)
        self.assertEqual(self.emu.text_labels, {"Puntos": "Score"})
        self.assertEqual(self.emu.loading_words, ("Loading", "Cargando"))
        self.assertTrue(any("z.m3g" in message and "not an M3G" in message for message in self.log))
        self.assertEqual(list(self.emu.playtime.notices), [
            "Language folder not used: the game's text stays English. The log says why.",
        ])

    def test_logs_folder_io_error_without_playtime(self):
        del self.emu.playtime
        self.assertFalse(language.install(self.emu, self.folder / "missing"))
        self.assertEqual(self.emu.vfs.patchers, {})
        self.assertTrue(any("missing" in message for message in self.log))

    def test_refuses_pack_if_existing_patcher_cannot_read_the_game_file(self):
        for error in (ValueError("not an M3G file"), zlib.error("invalid compressed data")):
            with self.subTest(error=error):
                patcher = mock.Mock(side_effect=error)
                self.emu.vfs.patchers["menu.m3g"] = patcher
                self.assertFalse(language.install(self.emu, self.folder))
                self.assertEqual(self.emu.vfs.patchers, {"menu.m3g": patcher})
                self.assertEqual(self.emu.text_labels, {})
                self.assertIn(f"menu.m3g: {error}", self.log[-1])


class LanguageStateTests(unittest.TestCase):
    def test_serializes_and_merges_text_recognition(self):
        source = SimpleNamespace(text_labels={"Categoría": "Level"}, loading_words=("Loading", "Cargando"))
        target = SimpleNamespace(text_labels={"Puntos": "Score"}, loading_words=("Loading", "Chargement"))

        value = language.state_value(source)
        self.assertEqual(value, {"labels": {"Categoría": "Level"}, "loading": ["Loading", "Cargando"]})
        language.apply_state_value(target, value)
        self.assertEqual(target.text_labels, {"Puntos": "Score", "Categoría": "Level"})
        self.assertEqual(target.loading_words, ("Loading", "Chargement", "Cargando"))
        value["labels"].clear()
        value["loading"].clear()
        self.assertEqual(source.text_labels, {"Categoría": "Level"})
        self.assertEqual(source.loading_words, ("Loading", "Cargando"))


class StateTextTests(unittest.TestCase):
    def test_newest_translated_state_resumes_and_shares_in_english(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = root / "data"

            def new_emu():
                emu = Emulator(str(root), str(data), realtime=False, audio=False, log=mock.Mock())
                emu.vfs = Vfs([], str(data / "files"), emu.log)
                return emu

            source = new_emu()
            source.applet_ptr = source.shell.ptr  # Allow a snapshot without booting a guest applet.
            source.text_labels = {"RESUMEN": "SUMMARY", "Monedas": "Munny", "Experiencia": "EXP",
                                  "Nivel": "Level", "Puntos": "Score"}
            source.loading_words = ("Loading", "Cargando")
            source.playtime.file_opened("island.m3g")
            for _ in range(20):
                source.advance(10_000)
                source.playtime.tick()
            StateSlots(source).autosave()

            target = new_emu()
            self.assertEqual(target.text_labels, {})
            StateSlots(target).load(0)
            self.assertEqual(target.loading_words, ("Loading", "Cargando"))
            for _ in range(20):
                target.advance(10_000)
                target.playtime.tick()

            text_ptr = target.heap.malloc(64)

            def draw(text, x, y):
                target.cpu.write(text_ptr, (text + "\0").encode("utf-16-le"))
                args = (0, 0, text_ptr, -1, x, y, 0, 0)
                target.display.DrawText(SimpleNamespace(arg=args.__getitem__, sarg=args.__getitem__))

            with mock.patch.object(target.display, "_font", return_value=None):
                draw("RESUMEN", 60, 12)
                for label, value, y in (("Monedas", "931", 55), ("Experiencia", "6", 112),
                                        ("Nivel", "2", 131), ("Puntos", "1531", 150)):
                    draw(label, 26, y)
                    draw(value, 142, y)

            url = "http://x/disney/rank.php?lid=island&s=1531"
            self.assertIsNone(target.playtime.world)
            self.assertEqual(target.playtime.stats_for_url(url), {"munny": 931, "exp": 6, "level": 2})
            self.assertEqual(target.playtime.seconds_for_url(url), 400)

    def test_ignores_wrong_shapes(self):
        for value in (None, [], {}, {"labels": {}, "loading": "Cargando"},
                      {"labels": [("Puntos", "Score")], "loading": ["Cargando"]}):
            with self.subTest(value=value):
                emu = SimpleNamespace()
                language.apply_state_value(emu, value)
                self.assertEqual(vars(emu), {})

    def test_ignores_bad_values_and_limits_entries(self):
        long_word = "a" * 65
        max_word = "b" * 64
        labels = {"Unknown": "Other", "Wrong type": [], 123: "Munny", long_word: "Level", max_word: "Score"}
        labels.update({f"Label {i}": "Munny" for i in range(40)})
        loading = [long_word, None, "", max_word] + [f"Loading {i}" for i in range(40)]
        emu = SimpleNamespace()
        language.apply_state_value(emu, {"labels": labels, "loading": loading})
        self.assertEqual(emu.text_labels, {max_word: "Score", **{f"Label {i}": "Munny" for i in range(27)}})
        self.assertEqual(emu.loading_words, ("Loading", max_word, *(f"Loading {i}" for i in range(28))))


class DrawnLabelTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.now = 0
        self.emu = SimpleNamespace(
            clock_ms=lambda: self.now, log=mock.Mock(), logv=mock.Mock(),
            language_dir="test-pack", last_loading_ms=None,
            text_labels={"RESUMEN": "SUMMARY", "Monedas": "Munny", "Experiencia": "EXP",
                         "Nivel": "Level", "Puntos": "Score"},
            loading_words=("Loading", "Cargando"),
        )
        self.timer = PlayTimer(self.emu, str(Path(temp.name) / "playtime.json"))
        self.emu.playtime = self.timer

        self.display = Display.__new__(Display)
        self.display.emu = self.emu
        self.display.cpu = SimpleNamespace(wstr=mock.Mock())
        self.display.dest = None
        self.display.colors = {Display.CLR_USER_TEXT: 0}
        self.display._font = mock.Mock(return_value=None)  # Skip painting pixels.

    def draw(self, text, x, y):
        self.display.cpu.wstr.return_value = text
        args = (0, 0, 1, -1, x, y, 0, 0)
        self.display.DrawText(SimpleNamespace(arg=args.__getitem__, sarg=args.__getitem__))

    def check_summary(self, heading, labels):
        self.timer.file_opened("island.m3g")
        for _ in range(18):
            self.now += 10_000
            self.timer.tick()

        self.draw(heading, 60, 12)
        for label, value, y in zip(labels, ("931", "6", "2", "1531"), (55, 112, 131, 150)):
            self.draw(label, 26, y)
            self.draw(value, 142, y)

        self.assertIsNone(self.timer.world)
        self.assertEqual(self.timer.stats, {"munny": 931, "exp": 6, "level": 2, "score": 1531})
        url = "http://x/disney/rank.php?lid=island&s=1531"
        self.assertEqual(self.timer.seconds_for_url(url), 180)

    def test_translated_summary_ends_the_run_and_reads_stats(self):
        self.check_summary("RESUMEN", ("Monedas", "Experiencia", "Nivel", "Puntos"))

    def test_english_summary_still_works_with_a_language_set(self):
        self.check_summary("SUMMARY", ("Munny", "EXP", "Level", "Score"))

    def test_loading_prefix_updates_the_autosave_clock(self):
        self.draw("Downloading...", 0, 0)
        self.assertIsNone(self.emu.last_loading_ms)
        for text in ("Cargando...", "Loading....."):
            with self.subTest(text=text):
                self.now += 1000
                self.draw(text, 0, 0)
                self.assertEqual(self.emu.last_loading_ms, self.now)


class LanguageReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.game = self.root / "game"
        self.originals = self.game / "mod" / "11839"
        self.originals.mkdir(parents=True)
        self.folder = self.root / "pack"
        self.folder.mkdir()

    def write_pair(self, name, english, translation):
        (self.originals / name).write_bytes(game_file(game_object(english)))
        (self.folder / name.lower()).write_bytes(game_file(game_object(translation)))

    def run_report(self, *args):
        tool = Path(__file__).resolve().parents[1] / "tools" / "language_report.py"
        return subprocess.run([sys.executable, "-I", str(tool), "--game", str(self.game),
                               "--folder", str(self.folder), *args], cwd=self.root,
                              capture_output=True, text=True, check=False)

    def test_flags_commands_on_either_side_without_refusing(self):
        self.write_pair("MENU.M3G", ((10, b"Hello\0setVar old\0Plain text\0break\0It works"),
                                    (11, b"Munny\0Loading...")),
                        ((10, b"Hola\0Otra frase\0  addUIText new\0break\0Funciona"),
                         (11, b"Monedas\0Cargando...")))
        report = self.run_report()
        self.assertEqual(report.returncode, 0, report.stderr or report.stdout)
        self.assertEqual(report.stdout.count("Review script command"), 2)
        self.assertIn("menu.m3g: layout accepted, 6 changed, 1 unchanged", report.stdout)
        self.assertIn("Munny -> 'Monedas'", report.stdout)
        self.assertIn("Loading words: 'Loading', 'Cargando'", report.stdout)
        self.assertIn("accepted (1 M3G files)", report.stdout)
        self.assertNotIn("'Hola'", report.stdout)

        shown = self.run_report("--show")
        self.assertEqual(shown.returncode, 0, shown.stderr or shown.stdout)
        self.assertIn("'Hello' -> 'Hola'", shown.stdout)
        self.assertIn("'setVar old' -> 'Otra frase'", shown.stdout)
        self.assertIn("'Plain text' -> '  addUIText new'", shown.stdout)
        self.assertNotIn("'break' -> 'break'", shown.stdout)

    def test_flags_a_command_added_to_a_parameter(self):
        self.write_pair("extra.m3g", ((10, b"Example\0break"),),
                        ((10, b"Example\0saveGame\0break"),))
        report = self.run_report("--show")
        self.assertEqual(report.returncode, 0, report.stderr or report.stdout)
        self.assertIn("different line counts (2 -> 3)", report.stdout)
        self.assertIn("Review script command at extra.m3g parameter 1, line 2: None -> 'saveGame'",
                      report.stdout)
        self.assertEqual(report.stdout.count("Review script command"), 1)
        self.assertIn("1 changed, 2 unchanged", report.stdout)

    def test_refuses_layout_changes(self):
        self.write_pair("bad.m3g", ((10, b"Example"),), ((11, b"Ejemplo"),))
        self.write_pair("good.m3g", ((1, b"Hello"),), ((1, b"Hola"),))
        report = self.run_report()
        self.assertEqual(report.returncode, 1, report.stderr or report.stdout)
        self.assertIn("good.m3g: layout accepted", report.stdout)
        self.assertIn("Refused: bad.m3g: object parameter IDs differ", report.stdout)

    def test_refuses_labels_that_do_not_pair(self):
        self.write_pair("labels.m3g", ((10, b'setLabel "Score"'),),
                        ((10, b'otherLabel "Puntos"'),))
        report = self.run_report()
        self.assertEqual(report.returncode, 1, report.stderr or report.stdout)
        self.assertIn("labels.m3g: layout accepted", report.stdout)
        self.assertIn("Refused: No matching translation for Score", report.stdout)


if __name__ == "__main__":
    unittest.main()
