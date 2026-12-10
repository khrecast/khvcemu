"""The play timer: no game files needed."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from khvcemu.playtime import MAX_GAP_MS, PlayTimer  # noqa: E402


class FakeEmu:
    def __init__(self):
        self.now = 0
        self.logs = []

    def clock_ms(self):
        return self.now

    def log(self, s):
        self.logs.append(s)


class PlayTimerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "playtime.json")
        self.emu = FakeEmu()
        self.t = PlayTimer(self.emu, self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def play(self, seconds, step=40):
        for _ in range(int(seconds * 1000 / step)):
            self.emu.now += step
            self.t.tick()

    def test_time_counts_only_inside_a_world(self):
        self.play(5)                                   # title screen
        self.t.file_opened("mif/island.m3g")
        self.play(90)
        self.assertEqual(self.t.totals["island"], 90_000)

    def test_summary_ends_the_run_and_the_next_one_starts_from_zero(self):
        self.t.file_opened("island.m3g")
        self.play(120)
        self.t.summary()
        self.t.summary()                               # drawn every frame: must act once
        self.assertEqual(self.t.clears, {"island": 120_000})
        self.assertNotIn("island", self.t.totals)
        self.play(30)                                  # Wonderland screens: nobody's world
        self.t.summary()                               # the stand-in's second Summary
        self.assertEqual(self.t.clears, {"island": 120_000}, "not overwritten by a ghost clear")
        self.t.file_opened("island.m3g")
        self.play(10)
        self.assertEqual(self.t.totals["island"], 10_000)

    def test_loading_a_save_state_neither_adds_nor_removes_time(self):
        self.t.file_opened("castle.m3g")
        self.play(60)
        self.emu.now = 5_000                           # a state from earlier: the clock jumps back
        self.t.resync("castle")
        self.play(20)
        self.assertEqual(self.t.totals["castle"], 80_000, "time already played is not taken back")
        self.emu.now = 9_999_000                       # a state from later: the clock jumps forward
        self.t.resync("castle")
        self.play(5)
        self.assertEqual(self.t.totals["castle"], 85_000, "the jump itself is not counted")

    def test_a_state_taken_outside_a_world_counts_nothing(self):
        self.t.resync(None)
        self.play(30)
        self.assertEqual(self.t.totals, {})

    def test_a_long_silence_is_not_play(self):
        self.t.file_opened("agrabah.m3g")
        self.play(10)
        self.emu.now += MAX_GAP_MS + 1
        self.t.tick()
        self.assertEqual(self.t.totals["agrabah"], 10_000)

    def test_totals_survive_quitting_and_adding_up_across_sittings(self):
        self.t.file_opened("island.m3g")
        self.play(100)
        self.t.save()
        again = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(again.totals, {"island": 100_000})
        again.emu.now = 0
        again.resync("island")                         # Load Game puts you back in the world
        for _ in range(500):
            again.emu.now += 40
            again.tick()
        self.assertEqual(again.totals["island"], 120_000)

    def test_a_damaged_file_is_ignored(self):
        with open(self.path, "w") as f:
            f.write("{not json")
        self.assertEqual(PlayTimer(self.emu, self.path).totals, {})

    def test_every_posted_score_is_logged_with_its_time(self):
        self.t.file_opened("island.m3g")
        self.play(754)
        self.t.summary()
        url = "http://x/disney/rank.php?uid=&aid=KH&lid=wonderland&s=918&t=8526672&u1=44&u2="
        self.t.on_post(url)                            # the Wonderland prompt repeats the Island run
        self.t.on_post("http://x/disney/rankex.php?lid=island&s=1&t=0")    # not a post
        self.assertTrue(any("12:34 of play" in m and "918" in m for m in self.emu.logs), self.emu.logs)
        with open(self.t.csv_path(), encoding="utf-8") as f:
            lines = f.read().strip().split("\n")
        self.assertEqual(lines[0], "when,event,world,score,play_seconds,game_t")
        self.assertEqual(len(lines), 3, lines)
        self.assertTrue(lines[1].endswith(",clear,island,,754,"), lines[1])
        self.assertTrue(lines[2].endswith(",post,wonderland,918,754,8526672"), lines[2])

    def test_every_clear_is_logged_even_when_no_score_is_posted(self):
        self.t.file_opened("island.m3g")
        self.play(300)
        self.t.summary()
        self.t.summary()                               # drawn again on the next frame: still one row
        self.t.file_opened("agrabah.m3g")
        self.play(200)
        self.t.summary()
        with open(self.t.csv_path(), encoding="utf-8") as f:
            lines = f.read().strip().split("\n")
        self.assertEqual(len(lines), 3, lines)
        self.assertTrue(lines[1].endswith(",clear,island,,300,"), lines[1])
        self.assertTrue(lines[2].endswith(",clear,agrabah,,200,"), lines[2])

    def test_a_log_from_before_clears_were_logged_keeps_its_rows(self):
        with open(self.t.csv_path(), "w", encoding="utf-8") as f:
            f.write("when,world,score,play_seconds,game_t\n"
                    "2026-10-01 12:00:00,island,931,1430,8526672\n")
        self.t.file_opened("castle.m3g")
        self.play(250)
        self.t.summary()
        with open(self.t.csv_path(), encoding="utf-8") as f:
            lines = f.read().strip().split("\n")
        self.assertEqual(lines[0], "when,event,world,score,play_seconds,game_t")
        self.assertEqual(lines[1], "2026-10-01 12:00:00,post,island,931,1430,8526672")
        self.assertTrue(lines[2].endswith(",clear,castle,,250,"), lines[2])

    def test_the_time_to_send_is_whole_seconds_for_the_right_world(self):
        self.t.file_opened("island.m3g")
        self.play(754.4)
        self.t.summary()
        url = "http://x/disney/rank.php?uid=&aid=KH&lid=%s&s=918&t=1&u1=1&u2="
        self.assertEqual(self.t.seconds_for_url(url % "island"), 754)
        self.assertEqual(self.t.seconds_for_url(url % "wonderland"), 754, "that screen repeats the Island run")
        self.assertIsNone(self.t.seconds_for_url(url % "castle"))

    URL = "http://x/disney/rank.php?uid=&aid=KH&lid=%s&s=918&t=1&u1=1&u2="

    def test_a_clean_run_is_sent_with_its_time(self):
        self.t.file_opened("island.m3g")
        self.play(400)
        self.t.summary()
        self.assertEqual(self.t.seconds_for_url(self.URL % "island"), 400)

    def test_a_run_with_a_save_state_loaded_is_never_sent(self):
        self.t.file_opened("island.m3g")
        self.play(100)
        self.emu.now = 5_000
        self.t.resync("island")                        # F9 mid-run
        self.play(400)
        self.t.summary()
        self.assertIsNone(self.t.seconds_for_url(self.URL % "island"))
        self.assertIsNone(self.t.seconds_for_url(self.URL % "wonderland"))
        self.assertEqual(self.t.clears["island"], 500_000, "it is still timed and logged")
        self.assertTrue(any("save state" in m for m in self.emu.logs))

    def test_the_next_clean_run_is_sent_again(self):
        self.t.file_opened("island.m3g")
        self.t.resync("island")
        self.play(400)
        self.t.summary()
        self.t.file_opened("island.m3g")
        self.play(500)
        self.t.summary()
        self.assertEqual(self.t.seconds_for_url(self.URL % "island"), 500)

    def test_loading_a_state_after_the_summary_cancels_the_post(self):
        self.t.file_opened("island.m3g")
        self.play(400)
        self.t.summary()                               # the score prompt is up...
        self.t.resync(None)                            # ...and a state taken there is loaded
        self.assertIsNone(self.t.seconds_for_url(self.URL % "island"))

    def test_a_state_in_one_world_does_not_spoil_another(self):
        self.t.file_opened("castle.m3g")
        self.play(500)
        self.t.summary()
        self.t.file_opened("island.m3g")
        self.t.resync("island")
        self.play(400)
        self.t.summary()
        self.assertIsNone(self.t.seconds_for_url(self.URL % "island"))
        self.assertIsNone(self.t.seconds_for_url(self.URL % "castle"),
                          "a state loaded since the Castle clear cancels its post too")

    def test_the_mark_survives_quitting_so_a_run_cannot_be_cleaned(self):
        self.t.file_opened("island.m3g")
        self.play(100)
        self.t.resync("island")
        self.t.save()
        again = PlayTimer(FakeEmu(), self.path)
        again.emu.now = 0
        again.file_opened("island.m3g")
        again.emu.now += 400_000
        again.tick()
        again.summary()
        self.assertIsNone(again.seconds_for_url(self.URL % "island"))

    def test_a_clear_finished_in_an_earlier_sitting_is_sent_after_continue(self):
        """Quit at the score prompt, press Continue: the state written after the Summary is the newest."""
        self.t.file_opened("island.m3g")
        self.play(400)
        self.t.summary()
        mark = self.t.next_mark()
        self.t.state_written(mark)                     # the autosave on quitting, at the score prompt
        again = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(again.clears["island"], 400_000)
        self.assertIn("island", again.fair, "fair survives quitting")
        self.assertFalse(again.resync(None, mark))
        self.assertEqual(again.seconds_for_url(self.URL % "island"), 400)

    def test_continue_after_quit_keeps_the_run_shareable(self):
        self.t.file_opened("island.m3g")
        self.play(200)
        mark = self.t.next_mark()
        self.t.state_written(mark)                     # autosave on quit, mid-Island
        self.t.save()
        again = PlayTimer(FakeEmu(), self.path)
        self.assertFalse(again.resync("island", mark))
        for _ in range(60):
            again.emu.now += 5_000
            again.tick()
        again.summary()
        self.assertEqual(again.seconds_for_url(self.URL % "island"), 500)
        self.assertTrue(any("resumed from the newest save state" in m for m in again.emu.logs))

    def test_25_seconds_after_the_last_autosave_a_restore_in_a_new_timer_is_still_shared(self):
        self.t.file_opened("island.m3g")
        mark = self.t.next_mark()
        self.t.state_written(mark)
        self.play(25)                                  # Android: no autosave within 30 s of the last one
        self.t.save()
        again = PlayTimer(FakeEmu(), self.path)
        self.assertIsNone(again._since_state, "a new timer has no retry counter")
        self.assertFalse(again.resync("island", mark))
        for _ in range(80):
            again.emu.now += 5_000
            again.tick()
        again.summary()
        self.assertIsNotNone(again.seconds_for_url(self.URL % "island"))

    def test_autosave_on_quit_then_continue_in_one_timer_is_a_resume(self):
        self.t.file_opened("island.m3g")
        self.play(60)
        mark = self.t.next_mark()
        self.t.state_written(mark)                     # the counter restarts at each write
        self.assertFalse(self.t.resync("island", mark))
        self.play(400)
        self.t.summary()
        self.assertIsNotNone(self.t.seconds_for_url(self.URL % "island"))

    def test_reloading_the_newest_state_after_playing_on_is_a_retry(self):
        self.t.file_opened("island.m3g")
        mark = self.t.next_mark()
        self.t.state_written(mark)
        self.play(60)
        self.assertTrue(self.t.resync("island", mark), "60 s of play since it was written")
        self.play(400)
        self.t.summary()
        self.assertIsNone(self.t.seconds_for_url(self.URL % "island"))

    def test_an_older_state_then_the_newest_within_seconds_is_a_retry(self):
        older = self.t.next_mark()                     # at the title, no world yet
        self.t.state_written(older)
        self.t.file_opened("agrabah.m3g")
        newest = self.t.next_mark()
        self.t.state_written(newest)
        self.play(300)
        self.assertTrue(self.t.resync(None, older))
        self.play(5)
        self.assertTrue(self.t.resync("agrabah", newest), "the older load must not restart the count")
        self.play(400)
        self.t.summary()
        self.assertIsNone(self.t.seconds_for_url(self.URL % "agrabah"))

    def test_chained_short_reloads_add_up_to_a_retry(self):
        self.t.file_opened("island.m3g")
        mark = self.t.next_mark()
        self.t.state_written(mark)
        self.play(9)
        self.assertFalse(self.t.resync("island", mark))
        self.play(9)
        self.assertTrue(self.t.resync("island", mark), "18 s since the state was written")
        self.play(400)
        self.t.summary()
        self.assertIsNone(self.t.seconds_for_url(self.URL % "island"))

    def test_after_continue_reloading_the_newest_after_playing_on_is_a_retry(self):
        self.t.file_opened("island.m3g")
        mark = self.t.next_mark()
        self.t.state_written(mark)
        self.t.save()
        again = PlayTimer(FakeEmu(), self.path)
        self.assertFalse(again.resync("island", mark), "Continue is a resume")
        for _ in range(1500):
            again.emu.now += 40
            again.tick()
        self.assertTrue(again.resync("island", mark))

    def test_reloading_the_newest_state_within_a_few_seconds_is_not_a_retry(self):
        self.t.file_opened("island.m3g")
        mark = self.t.next_mark()
        self.t.state_written(mark)
        self.play(5)
        self.assertFalse(self.t.resync("island", mark))
        self.play(400)
        self.t.summary()
        self.assertIsNotNone(self.t.seconds_for_url(self.URL % "island"))

    def test_loading_an_older_state_is_a_rewind(self):
        self.t.file_opened("island.m3g")
        first = self.t.next_mark()
        self.t.state_written(first)
        second = self.t.next_mark()
        self.assertEqual(second["seq"], first["seq"] + 1)
        self.t.state_written(second)
        self.assertTrue(self.t.resync("island", first))
        self.play(400)
        self.t.summary()
        self.assertIsNone(self.t.seconds_for_url(self.URL % "island"))
        self.assertTrue(any("went back to an earlier save state" in m for m in self.emu.logs))

    def test_a_mark_higher_than_the_timer_knows_is_a_resume(self):
        self.assertFalse(self.t.resync("island", {"seq": 7}))
        self.assertEqual(self.t.state_seq, 7)
        self.assertTrue(self.t.resync("island", {"seq": 6}))

    def test_an_older_versions_newest_state_is_a_resume_until_a_marked_state_exists(self):
        self.assertFalse(self.t.resync("island", None, newest_file=True))
        self.assertTrue(self.t.resync("island", None, newest_file=False))
        self.t.state_written(self.t.next_mark())
        self.assertTrue(self.t.resync("island", None, newest_file=True))

    def test_fair_survives_a_reload_of_the_file(self):
        self.t.file_opened("island.m3g")
        self.play(400)
        self.t.summary()
        self.assertEqual(PlayTimer(FakeEmu(), self.path).fair, {"island"})

    def test_a_file_from_before_the_fix_loses_its_marks_once(self):
        import json
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"totals": {}, "clears": {}, "state_used": ["island"]}, f)
        old = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(old.state_used, set())
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"totals": {}, "clears": {}, "state_used": ["island"], "state_seq": 3}, f)
        new = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(new.state_used, {"island"})
        self.assertEqual(new.state_seq, 3)

    def test_a_post_from_a_run_with_a_state_says_it_is_not_shared(self):
        self.t.file_opened("island.m3g")
        self.t.resync("island")
        self.play(400)
        self.t.summary()
        self.t.on_post(self.URL % "island")
        self.assertTrue(any("not shared" in m and "[time]" in m for m in self.emu.logs))

    def test_a_file_from_before_the_mark_still_loads(self):
        import json
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"totals": {"island": 1000}, "clears": {"island": 400000}}, f)
        again = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(again.totals, {"island": 1000})
        self.assertEqual(again.state_used, set())

    def test_an_unmeasured_world_is_logged_as_such(self):
        self.t.on_post("http://x/disney/rank.php?uid=&aid=KH&lid=castle&s=5&t=9&u1=1&u2=")
        self.assertTrue(any("not measured" in m for m in self.emu.logs))


class SharedBestTests(unittest.TestCase):
    """A score is shared only when it beats the best this copy has already shared for that world."""
    URL = "http://x/disney/rank.php?uid=&aid=KH&lid=%s&s=%d&t=1&u1=1&u2="

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "playtime.json")
        self.emu = FakeEmu()
        self.t = PlayTimer(self.emu, self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def clear(self, world, seconds):
        self.t.file_opened(world + ".m3g")
        for _ in range(int(seconds * 25)):
            self.emu.now += 40
            self.t.tick()
        self.t.summary()

    def share(self, world, score):
        url = self.URL % (world, score)
        secs = self.t.seconds_for_url(url)
        if secs is not None:
            self.t.shared(url, secs)
        return secs

    def test_only_a_better_run_is_shared(self):
        self.clear("island", 1000)
        self.assertEqual(self.share("island", 939), 1000)
        self.clear("island", 900)
        self.assertIsNone(self.share("island", 918), "a lower score is not shared")
        self.assertTrue(any("not higher than the 939 already sent" in m for m in self.emu.logs))
        self.clear("island", 1100)
        self.assertIsNone(self.share("island", 939), "the same score in more time is not shared")
        self.clear("island", 800)
        self.assertEqual(self.share("island", 939), 800, "the same score faster is")
        self.clear("island", 1200)
        self.assertEqual(self.share("island", 944), 1200, "a higher score is, whatever its time")

    def test_worlds_are_separate_and_the_best_survives_quitting(self):
        self.clear("island", 1000)
        self.share("island", 939)
        self.clear("agrabah", 3000)
        self.assertEqual(self.share("agrabah", 20000), 3000)
        again = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(again.shared_best, {"island": [939, 1000], "agrabah": [20000, 3000]})

    def test_the_wonderland_post_counts_as_the_island(self):
        self.clear("island", 1000)
        self.assertEqual(self.share("wonderland", 939), 1000)
        self.assertEqual(self.t.shared_best, {"island": [939, 1000]})

    def test_a_score_the_server_never_got_is_not_the_one_to_beat(self):
        self.clear("island", 1000)
        self.assertEqual(self.t.seconds_for_url(self.URL % ("island", 939)), 1000)   # asked, but no answer came
        self.clear("island", 900)
        self.assertEqual(self.share("island", 930), 900)

    def test_a_damaged_best_is_ignored(self):
        import json
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"totals": {}, "clears": {}, "shared_best": {"island": "junk"}}, f)
        again = PlayTimer(FakeEmu(), self.path)
        self.assertEqual(again.shared_best, {})


class NoticeTests(unittest.TestCase):
    """A score that is not shared says so to the player, once, and a shared one says nothing."""
    URL = "http://x/disney/rank.php?uid=&aid=KH&lid=%s&s=%d&t=1&u1=1&u2="

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.emu = FakeEmu()
        self.t = PlayTimer(self.emu, os.path.join(self.tmp.name, "playtime.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def clear(self, world="island", seconds=400, rewind=False):
        self.t.file_opened(world + ".m3g")
        if rewind:
            self.t.resync(world)
        for _ in range(int(seconds * 25)):
            self.emu.now += 40
            self.t.tick()
        self.t.summary()

    def test_a_rewound_run_leaves_one_notice_naming_the_save_state(self):
        self.clear(rewind=True)
        self.assertIsNone(self.t.seconds_for_url(self.URL % ("island", 918)))
        self.assertEqual(len(self.t.notices), 1)
        self.assertIn("save state", self.t.notices[0])
        self.assertEqual(sum("not shared" in m and "score 918" in m for m in self.emu.logs), 1)

    def test_a_clean_run_leaves_no_notice(self):
        self.clear()
        self.assertEqual(self.t.seconds_for_url(self.URL % ("island", 918)), 400)
        self.assertEqual(len(self.t.notices), 0)

    def test_an_unmeasured_world_says_it_was_not_timed(self):
        self.assertIsNone(self.t.seconds_for_url(self.URL % ("castle", 5)))
        self.assertEqual(len(self.t.notices), 1)
        self.assertIn("not timed", self.t.notices[0])

    def test_a_high_scores_update_leaves_no_notice_and_no_log_line(self):
        url = "http://x/disney/rankex.php?uid=a&lid=island,agrabah&s=1500,700"
        self.assertIsNone(self.t.seconds_for_url(url))
        self.assertEqual(len(self.t.notices), 0)
        self.assertEqual(self.emu.logs, [])

    def test_the_shared_best_notice_never_claims_the_board_has_the_score(self):
        self.clear()
        url = self.URL % ("island", 939)
        self.t.shared(url, self.t.seconds_for_url(url))
        self.clear(seconds=300)
        self.assertIsNone(self.t.seconds_for_url(self.URL % ("island", 918)))
        self.assertEqual(len(self.t.notices), 1)
        note = self.t.notices[0]
        self.assertIn("not higher than", note)
        self.assertIn("already sent", note)
        for bad in ("already shared", "on the board"):
            self.assertNotIn(bad, note)
            self.assertFalse(any(bad in m for m in self.emu.logs), self.emu.logs)

    def test_undrained_notices_keep_only_the_newest(self):
        for n in range(1, 11):
            self.t.seconds_for_url(self.URL % ("castle", n))
        self.assertEqual(len(self.t.notices), 4)
        self.assertEqual(sum("not shared" in m for m in self.emu.logs), 10)

    def test_an_unanswered_share_says_it_may_not_be_shared(self):
        self.t.share_unanswered(self.URL % ("wonderland", 918))
        self.assertEqual(len(self.t.notices), 1)
        self.assertIn("may not be shared", self.t.notices[0])
        self.assertIn("did not answer in time", self.t.notices[0])
        self.assertNotIn("Score not shared", self.t.notices[0])
        self.assertEqual(sum("island score 918" in m for m in self.emu.logs), 1)


class SummaryStatsTests(unittest.TestCase):
    """Munny, EXP and Level are read off the Summary screen as the game draws it."""

    POST = "http://x/disney/rank.php?uid=&aid=KH&lid=island&s=%s&t=1&u1=1&u2="

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.emu = FakeEmu()
        self.t = PlayTimer(self.emu, os.path.join(self.tmp.name, "playtime.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def summary_screen(self, munny=931, exp=6, level=2, strength=3, defense=2, score=None, only=None):
        """What the game draws, in the order it draws it (taken from a real run): the heading,
        the softkeys, then a label and its number on each row."""
        score = munny + 100 * exp if score is None else score
        t = self.t
        t.text_drawn("SUMMARY", 60, 12)
        t.text_drawn("(Game autosaved)", 35, 28)
        t.text_drawn("Continue", 7, 199)
        t.text_drawn("Replay", 125, 199)
        for i, (label, value) in enumerate((("Munny", munny), ("Strength", strength), ("Defense", defense),
                                            ("EXP", exp), ("Level", level), ("Score", score))):
            y = 55 + 19 * i
            t.text_drawn(label, 26, y)
            if only is None or label in only:
                t.text_drawn(str(value), 142, y)

    def test_the_numbers_on_the_summary_screen_are_read(self):
        self.summary_screen()
        self.assertEqual(self.t.stats, {"munny": 931, "exp": 6, "level": 2, "score": 1531})
        self.assertEqual(self.t.stats_for_url(self.POST % 1531), {"munny": 931, "exp": 6, "level": 2})

    def test_a_label_without_its_number_does_not_borrow_another_rows(self):
        self.summary_screen(only={"Munny", "EXP", "Score"})        # Level's number was never drawn
        self.assertEqual(self.t.stats, {"munny": 931, "exp": 6, "score": 1531})
        self.assertEqual(self.t.stats_for_url(self.POST % 1531), {"munny": 931, "exp": 6},
                         "a missing Level is just left out")

    def test_the_screen_is_drawn_every_frame_and_each_pass_starts_afresh(self):
        self.summary_screen(munny=100, exp=1)
        self.summary_screen(munny=931, exp=6)                       # the next frame, or the next world
        self.assertEqual(self.t.stats["munny"], 931)
        self.t.text_drawn("SUMMARY", 60, 12)                        # a new pass: nothing carried over
        self.assertEqual(self.t.stats, {})

    def test_numbers_that_do_not_make_the_score_are_never_sent(self):
        self.summary_screen()
        self.assertIsNone(self.t.stats_for_url(self.POST % 1530), "another score than the screen showed")
        self.summary_screen(score=1600)                             # the screen contradicts itself
        self.assertIsNone(self.t.stats_for_url(self.POST % 1531))
        self.assertIsNone(self.t.stats_for_url(self.POST % "abc"))
        self.assertIsNone(self.t.stats_for_url("http://x/disney/rankex.php?lid=island&s=1531"), "not a post")
        self.assertIsNone(PlayTimer(self.emu, os.path.join(self.tmp.name, "other.json")).stats_for_url(self.POST % 1531),
                          "nothing read yet")

    def test_other_text_is_not_mistaken_for_a_number(self):
        t = self.t
        t.text_drawn("Munny", 26, 55)
        t.text_drawn("12 coins", 142, 55)
        t.text_drawn("-5", 142, 55)
        t.text_drawn("1234567890123", 142, 55)
        self.assertEqual(t.stats, {})
        t.text_drawn("42", 142, 56)                                 # a different row
        self.assertEqual(t.stats, {})
        t.text_drawn("42", 142, 55)
        self.assertEqual(t.stats, {"munny": 42})

    def test_the_summary_still_ends_the_run(self):
        self.emu.now = 0
        self.t.file_opened("island.m3g")
        self.t.tick()
        for _ in range(75):                          # the game's frames, ten seconds apart
            self.emu.now += 10_000
            self.t.tick()
        self.summary_screen()
        self.assertEqual(self.t.clears["island"], 750_000)
        self.assertIsNone(self.t.world)


if __name__ == "__main__":
    unittest.main()
