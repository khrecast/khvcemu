"""End-to-end tests against the real game. They need the dump:

    KH_DUMP=/path/to/dump python -m unittest tests.test_game -v

(the folder that contains mif/ and mod/). Each test runs the game headless on a
virtual clock, so they take ~20-60 s of wall time each. Set KH_LANGUAGE_DIR
as well to run the language folder tests.
"""

import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from khvcemu import chapters, language, m3g  # noqa: E402
from khvcemu.display import fix_text  # noqa: E402
from khvcemu.keys import AVK  # noqa: E402
from khvcemu.runtime import Emulator  # noqa: E402

DUMP = os.environ.get("KH_DUMP")
LANGUAGE_DIR = os.environ.get("KH_LANGUAGE_DIR")


class Recorder:
    def __init__(self):
        self.opened = []

    def on_file_opened(self, name, mode):
        self.opened.append(name.lower())


class GameTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="khvcemu_test_")
        self.logs = []
        self.emu = Emulator(DUMP, self.tmp, realtime=False, audio=False, log=self.logs.append)
        self.emu.audio.capture = []
        self.rec = Recorder()
        self.emu.hooks.append(self.rec)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_ms(self, ms, keys=(), holds=()):
        """keys: [(t, name)], holds: [(t0, t1, name)] relative to now."""
        emu = self.emu
        events = []
        for t, k in keys:
            events += [(t, "down", k), (t + 150, "up", k)]
        for a, b, k in holds:
            events += [(a, "down", k), (b, "up", k)]
        events.sort()
        t = 0
        while t < ms:
            while events and events[0][0] <= t:
                _, what, k = events.pop(0)
                (emu.key_down if what == "down" else emu.key_up)(AVK[k])
            emu.advance(10)
            emu.run_due()
            t += 10

    def _verbose(self):
        """Swap in an emulator that logs what the game draws, so a test can react to
        the screen instead of counting on how many pages the text takes."""
        self.emu = Emulator(DUMP, self.tmp, realtime=False, audio=False, verbose=True,
                            log=self.logs.append)
        self.emu.audio.capture = []
        self.emu.hooks.append(self.rec)

    def run_auto(self, ms, keys=(), holds=(), until=None, step=1500):
        """run_ms, but also press Continue whenever the game has been drawing it: the
        number of journal and splash pages depends on the text font. Needs _verbose().
        Stops early once until() is true. Returns the game ms that ran."""
        emu = self.emu
        events = []
        for t, k in keys:
            events += [(t, "down", k), (t + 150, "up", k)]
        for a, b, k in holds:
            events += [(a, "down", k), (b, "up", k)]
        events.sort()
        t, mark = 0, len(self.logs)
        while t < ms:
            while events and events[0][0] <= t:
                _, what, k = events.pop(0)
                (emu.key_down if what == "down" else emu.key_up)(AVK[k])
            emu.advance(10)
            emu.run_due()
            t += 10
            if t % step == 0:
                drawn = self._drawn_text(mark)
                mark = len(self.logs)
                if "Continue" in drawn:
                    events += [(t, "down", "SOFT1"), (t + 150, "up", "SOFT1")]
                    events.sort()
                if until and until():
                    break
        return t

    def _assert_title_menu(self):
        self.run_ms(11000)
        self.assertGreater(self.emu.frames, 200)
        self.assertEqual(self.emu.faults, 0)
        lit = np.count_nonzero(self.emu.last_frame) / self.emu.last_frame.size
        self.assertGreater(lit, 0.2, "title screen should be drawn")
        self.assertIn("swerve.m3g", self.rec.opened)
        self.assertTrue(any("training.mid" in n for n, _ in self.emu.audio.capture), "title music")

    def _drawn_text(self, mark=0):
        return [match.group(1) for line in self.logs[mark:] if "DrawText" in line
                for match in [re.search(r"'(.*)' @\(", line, re.DOTALL)] if match]

    def _start_game(self):
        self.emu.start()

    def _patch_island_ending(self):
        old = b"ifVar ENGINE_VER == 1\r\nplaySequence ME gems_collectable_seq\r\nelse\r\nsetCollectables GEMS 4\r\nendif"
        new = b"loadClipart ME island_exit 1 1\r\nbreak".ljust(len(old), b" ")

        def install(vfs):
            previous = vfs.patchers.get("island.m3g")

            def inject(data):
                if previous is not None:
                    data = previous(data)
                patched, count = m3g.replace_text(data, old, new)
                self.assertGreater(count, 0, "Island ending script should be injected")
                return patched

            vfs.patchers["island.m3g"] = inject

        self.emu.vfs_hooks.append(install)

    def _start_island_ending(self):
        if "island" not in chapters.find_save_files(DUMP):
            self.skipTest("no savegame(island).dat in the dump")
        self._patch_island_ending()
        chapters.install_save(self.emu, "island")
        self.emu.leaderboard_url = "http://example.invalid"
        self.shared = []
        patcher = mock.patch("khvcemu.web.share_scores",
                             side_effect=lambda url, base, *a, **k: self.shared.append(url) or b"*r|ok|anon~|island~1")
        patcher.start()
        self.addCleanup(patcher.stop)
        self._start_game()
        self.run_ms(14000, keys=[(11000, "DOWN"), (12000, "SELECT")])
        self.assertEqual(self.emu.faults, 0, "game fault while loading the Island")

    def _prompt_variants(self, prompt):
        return {prompt}

    def _next_page_drawn(self, drawn):
        return False

    def _drive_island_ending(self, stop_at="agrabah_intro.m3g"):
        high_score = self._prompt_variants("HIGH SCORE")
        action = self._prompt_variants("Press <Action>")
        advance = self._prompt_variants("Continue")
        posted = ranked = False
        for _ in range(60):
            if stop_at in self.rec.opened:
                break
            mark = len(self.logs)
            self.run_ms(1500)
            self.assertEqual(self.emu.faults, 0, "game fault during the Island ending")
            if "wonderland.m3g" in self.rec.opened:
                self.assertGreater(self.emu.playtime.clears.get("island", 0), 0,
                                   "Island Summary did not record a clear before Wonderland")
            drawn = self._drawn_text(mark)
            ranked = ranked or "Rank" in drawn
            if stop_at in self.rec.opened:
                break
            text = " ".join(drawn)
            if any(prompt in text for prompt in high_score):
                key = "SOFT2" if posted else "SOFT1"
                posted = True
            elif any(prompt in text for prompt in action):
                key = "SELECT"
            elif advance.intersection(drawn):
                key = "SOFT1"
            elif self._next_page_drawn(drawn):
                key = "SELECT"
            else:
                continue
            self.run_ms(300, keys=[(0, key)])
            self.assertEqual(self.emu.faults, 0, "game fault during the Island ending")
        self.assertIn(stop_at, self.rec.opened, f"Island ending stalled before {stop_at}")
        return ranked

    def _assert_island_score(self):
        clear_ms = self.emu.playtime.clears.get("island", 0)
        self.assertGreater(clear_ms, 0, "the play timer saw the Island and its Summary")
        stats = self.emu.playtime.stats
        self.assertTrue({"munny", "exp", "level", "score"} <= stats.keys(),
                        f"read off the Summary screen: {stats}")
        self.assertEqual(stats["munny"] + 100 * stats["exp"], stats["score"], "the game's own rule, as drawn")
        requests = map(urlsplit, self.shared)
        posts = [request for request in requests if request.path.endswith("/rank.php")]
        self.assertEqual(len(posts), 1, "the Island score is sent once")
        query = parse_qs(posts[0].query)
        for field, value in (("lid", "island"), ("s", stats["score"]), ("pt", round(clear_ms / 1000)),
                             ("mn", stats["munny"]), ("ex", stats["exp"]), ("lv", stats["level"])):
            self.assertEqual(query.get(field), [str(value)], f"score request field {field}")
        self.assertEqual(self.emu.faults, 0)


@unittest.skipUnless(DUMP and os.path.isdir(os.path.join(DUMP, "mif")), "set KH_DUMP to run")
class GameTests(GameTestCase):
    def test_boots_to_title_menu(self):
        self.emu.start()
        self._assert_title_menu()

    def _load_world(self, world):
        self._verbose()
        chapters.install_save(self.emu, world)
        self.emu.start()
        # Load Game, then page through the journal text and the world splash
        self.run_ms(14000, keys=[(11000, "DOWN"), (12000, "SELECT")])
        self.run_auto(60000, until=lambda: any(
            n.startswith(world + "_") for n in self.rec.opened))
        self.assertIn(f"{world}.m3g", self.rec.opened)
        after = self.rec.opened[self.rec.opened.index(f"{world}.m3g") + 1:]
        self.assertTrue(any(n.startswith(world + "_") for n in after),
                        f"{world} scene assets should load after Continue")
        self.assertEqual(self.emu.faults, 0)
        self.assertFalse(any("0x01005000" in l or "AEECLSID_WEB" in l for l in self.logs),
                         "an installed episode must not trigger a download")

    def test_load_each_world(self):
        saves = chapters.find_save_files(DUMP)
        if not saves:
            self.skipTest("no savegame(<world>).dat files in the dump")
        for world in sorted(saves):
            with self.subTest(world=world):
                if world != sorted(saves)[0]:
                    self.tearDown()
                    self.setUp()
                self._load_world(world)

    def test_world_end_continues_past_lost_wonderland(self):
        """Make training end at once with 'summary wonderland' (what the Island's
        last script says) and check the game moves on to Agrabah."""
        old = b"addUIText 0 -1 1 -1 training_language mytext3 0"

        def inject(d):
            d, _ = m3g.replace_text(d, old, b"summary wonderland".ljust(len(old), b" "))
            d, _ = m3g.replace_text(d, chapters.WONDERLAND_SUMMARY, chapters.AGRABAH_SUMMARY)
            return d

        self._verbose()
        self.emu.vfs_hooks.append(lambda v: v.patchers.__setitem__("training_part1.m3g", inject))
        self.emu.start()
        self.run_ms(12000, keys=[(11000, "SELECT")])                  # New Game
        # Continue through the training journal until the level loads
        self.run_auto(60000, until=lambda: "training.m3g" in self.rec.opened)
        # dismiss the first tutorial dialog, then walk and jump while walking (plays a
        # .pmd sound effect). The jump has to land at the right moment, so press Action
        # every 2.5 s; the patched script then ends the world, and Continue is pressed
        # through the Summary, journals and splashes as they come
        jumps = [(9000 + 2500 * i, "SELECT") for i in range(8)]
        self.run_auto(120000, keys=[(5000, "SELECT")] + jumps, holds=[(8000, 50000, "UP")],
                      until=lambda: "agrabah_intro.m3g" in self.rec.opened)
        save = open(os.path.join(self.tmp, "files", "savegame.dat"), "rb").read()
        self.assertEqual(chapters.save_world(save), "agrabah", "autosave should name Agrabah")
        self.assertIn("agrabah.m3g", self.rec.opened)
        self.assertTrue(any(n.startswith("agrabah_") for n in self.rec.opened))
        played = [n for n, _ in self.emu.audio.capture]
        self.assertTrue(any(n.endswith(".pmd") for n in played), f"sound effects played: {played}")
        self.assertTrue(any("agrabah.mid" in n for n in played), "Agrabah music")
        self.assertEqual(self.emu.faults, 0)

    def test_island_ending_shows_wonderland_then_agrabah(self):
        """The Island's real ending ('summary wonderland'): the game shows the
        Wonderland journal and splash from the dump, then the stand-in
        wonderland.m3g carries on to Agrabah. Keys are chosen by reading what
        the game draws (dialog -> Action, high-score prompt -> Yes the first time and
        No after that, else Continue). The first score is posted to the offline
        leaderboard and the Summary shows its rank."""
        self.emu = Emulator(DUMP, self.tmp, realtime=False, audio=False, verbose=True,
                            log=self.logs.append)
        self.emu.hooks.append(self.rec)
        self._start_island_ending()
        ranked = self._drive_island_ending()
        opened = self.rec.opened
        for name in ("ro_wonderland_jtext.m3g", "wonderland.m3g", "ro_agrabah_jtext.m3g", "agrabah_intro.m3g"):
            self.assertIn(name, opened)
        self.assertLess(opened.index("ro_wonderland_jtext.m3g"), opened.index("ro_agrabah_jtext.m3g"))
        self.assertTrue(any("ro_wonderland_splash.png" in l for l in self.logs), "Wonderland splash")
        save = open(os.path.join(self.tmp, "files", "savegame.dat"), "rb").read()
        self.assertEqual(chapters.save_world(save), "agrabah")
        rows = self.emu.leaderboard.db.execute("SELECT lid, uid FROM scores").fetchall()
        self.assertEqual(rows, [("island", "local")], "the posted score is in the leaderboard")
        self.assertTrue(ranked, "the Summary should show the rank the leaderboard returned")
        self._assert_island_score()
        with open(self.emu.playtime.csv_path(), encoding="utf-8") as f:
            self.assertIn(",island,", f.read(), "the posted score was logged with its time")

    def test_a_recording_can_replace_the_title_music(self):
        """--music-file: the title screen plays the player's own recording instead of the MIDI,
        cut where the MIDI's music ends so the game's timing is unchanged."""
        import wave
        from khvcemu import midi_synth
        if not shutil.which("ffmpeg"):
            self.skipTest("needs ffmpeg")
        rec = os.path.join(self.tmp, "title.wav")
        t = np.arange(int(40 * midi_synth.RATE)) / midi_synth.RATE        # longer than the 16 s loop
        with wave.open(rec, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(midi_synth.RATE)
            w.writeframes((np.sin(2 * np.pi * 220 * t) * 8000).astype(np.int16).tobytes())
        self.emu = Emulator(DUMP, self.tmp, realtime=False, audio=False, log=self.logs.append,
                            music_files={"training.mid": {"path": rec, "gain": 0.5}})
        self.emu.audio.capture = []
        self.emu.start()
        self.run_ms(12000)
        name, pcm = self.emu.audio.capture[0]
        self.assertIn("training.mid", name)
        with open(os.path.join(DUMP, "mod", "11839", "training.mid"), "rb") as f:
            synth = midi_synth.render_midi(f.read())
        with open(os.path.join(DUMP, "mod", "11839", "training.mid"), "rb") as f:
            total = midi_synth.parse_midi(f.read())[1]
        self.assertGreater(len(synth), int(total * midi_synth.RATE), "the synth keeps its overlap tail")
        self.assertEqual(len(pcm), int(total * midi_synth.RATE), "a loop is cut where its music ends")
        self.assertAlmostEqual(np.abs(pcm[: midi_synth.RATE]).max(), 4000, delta=40, msg="the recording, at volume 0.5")
        self.assertEqual(self.emu.faults, 0)

    def test_save_state_round_trip(self):
        """A state saved mid-level reproduces the game exactly, both in a fresh
        emulator and in the running one; music resumes; autosaves rotate."""
        from khvcemu.savestate import StateError, StateSlots
        saves = chapters.find_save_files(DUMP)
        if "agrabah" not in saves:
            self.skipTest("no savegame(agrabah).dat in the dump")
        self._load_world("agrabah")
        self.run_ms(15000, keys=[(t, "SELECT") for t in range(0, 15000, 2500)])
        path = os.path.join(self.tmp, "s.khs")
        self.emu.save_state(path)
        self.assertTrue(os.path.isfile(os.path.splitext(path)[0] + ".png"), "thumbnail")
        walk = dict(holds=[(500, 2500, "UP")])
        self.run_ms(4000, **walk)
        ref = self.emu.last_frame.copy()

        fresh = Emulator(DUMP, os.path.join(self.tmp, "fresh"), realtime=False, audio=False,
                         log=self.logs.append)
        fresh.load_state(path)
        main, self.emu = self.emu, fresh
        self.run_ms(4000, **walk)
        self.assertTrue(np.array_equal(fresh.last_frame, ref), "fresh emulator diverged")
        self.assertEqual(fresh.faults, 0)

        self.emu = main
        main.load_state(path)                 # in place, over a later state
        self.run_ms(4000, **walk)
        self.assertTrue(np.array_equal(main.last_frame, ref), "in-place load diverged")
        self.assertEqual(main.faults, 0)

        # music: on the Agrabah splash, a loaded state keeps the tune going
        splash = Emulator(DUMP, os.path.join(self.tmp, "splash"), realtime=False, audio=False,
                          log=self.logs.append)
        chapters.install_save(splash, "agrabah")
        splash.start()
        self.emu = splash
        self.run_ms(14000, keys=[(11000, "DOWN"), (12000, "SELECT")])
        music = [o for o in splash.objects.values() if getattr(o, "voice", None) is not None
                 and o.name == "agrabah.mid"]
        self.assertTrue(music, "agrabah.mid should be playing on the splash")
        splash.save_state(path)
        splash.load_state(path)
        music = [o for o in splash.objects.values() if getattr(o, "voice", None) is not None
                 and o.name == "agrabah.mid"]
        self.assertTrue(music, "music should resume after loading")

        # autosaves: newest is auto1, three kept
        slots = StateSlots(main, os.path.join(self.tmp, "states"))
        for _ in range(4):
            slots.autosave()
            self.emu = main
            self.run_ms(200)
        names = sorted(f for f in os.listdir(slots.folder) if f.endswith(".khs"))
        self.assertEqual(names, ["auto1.khs", "auto2.khs", "auto3.khs"])
        self.assertIn("Loaded the autosave", slots.load(0))
        self.assertIn("empty", slots.load(5))

        # a damaged or foreign file is refused without touching the game
        bad = os.path.join(self.tmp, "bad.khs")
        with open(bad, "wb") as f:
            f.write(b"not a state")
        frames = main.frames
        with self.assertRaises(StateError):
            main.load_state(bad)
        self.run_ms(500)
        self.assertGreater(main.frames, frames)


@unittest.skipUnless(DUMP and LANGUAGE_DIR, "set KH_DUMP and KH_LANGUAGE_DIR to run")
class LanguageFolderTests(GameTestCase):
    def setUp(self):
        super().setUp()
        self._verbose()
        self.emu.language_dir = LANGUAGE_DIR

    def _start_game(self):
        load_folder = language.load_folder

        def record_pack(*args, **kwargs):
            self.pack = load_folder(*args, **kwargs)
            return self.pack

        with mock.patch.object(language, "load_folder", side_effect=record_pack):
            super()._start_game()
        self.assertEqual(self.emu.faults, 0)
        self.assertTrue(any(line.startswith("[language] Installed ") for line in self.logs),
                        "language folder should be accepted")

    def _prompt_variants(self, prompt):
        variants = super()._prompt_variants(prompt)
        for english, choices in self.pack.lines.items():
            if english == prompt or (prompt != "Continue" and prompt in english):
                for choice in choices:
                    # the game swaps the key placeholder for the key's name before drawing,
                    # so only the text in front of it can be matched
                    line = fix_text(choice).split("<#")[0].strip()
                    if line:
                        variants.add(line)
        return variants

    def _next_page_drawn(self, drawn):
        # a longer translated dialogue runs to a second page: the first page ends
        # in "....." with no Continue and waits for SELECT
        return "....." in drawn

    def test_boots_to_title_menu_with_language_folder(self):
        self._start_game()
        self._assert_title_menu()
        translations = {fix_text(choice) for english, choices in self.pack.lines.items()
                        for choice in choices if fix_text(choice) != fix_text(english)}
        self.assertTrue(translations.intersection(self._drawn_text()), "boot should draw a translated line")

    def test_translated_island_ending_shares_score_and_reaches_agrabah(self):
        self._start_island_ending()
        self._drive_island_ending()
        self._assert_island_score()

    def test_translated_island_state_stays_shareable_without_language_folder(self):
        self._start_island_ending()
        self._drive_island_ending(stop_at="island_exit.m3g")
        self.assertEqual(self.emu.playtime.world, "island")
        self.assertNotIn("island", self.emu.playtime.clears, "save before the Island Summary")
        played_ms = self.emu.playtime.totals.get("island", 0)
        self.assertGreater(played_ms, 0)
        path = os.path.join(self.tmp, "island.khs")
        self.emu.save_state(path, thumbnail=False)

        leaderboard_url = self.emu.leaderboard_url
        self._verbose()
        self.emu.leaderboard_url = leaderboard_url
        self._patch_island_ending()
        self.emu.load_state(path)
        self.assertFalse(self.emu.language_dir)
        self.assertEqual(self.emu.playtime.totals.get("island"), played_ms)
        if self.pack.labels:
            self.assertTrue(self.emu.text_labels, "the state should restore Summary labels")
        self._drive_island_ending()
        self._assert_island_score()


if __name__ == "__main__":
    unittest.main()
