"""How long a world took, as the emulator sees it.

The game's own time value (the `t` it sends with a score) is a running clock, not a
completion time, so this measures it directly: the emulated game clock, counted while a
world is on screen. That clock already stops while the window is paused and is not
rewound by loading a save state, so time is never lost or gained by those.

* A world starts counting when the game opens its file (island.m3g and so on), or when a
  save state that was taken inside it is loaded.
* The Summary screen ends the run: the time so far is kept as that world's last clear and
  the count restarts from zero for the next run.
* The same Summary screen shows the Munny, EXP and Level behind the score (Score = Munny +
  100 x EXP). They are read off the screen as the game draws it, each number being the text drawn
  next to its label on the same line, and sent with the score so the shared leaderboard can show
  them (and can tell numbers that do not add up).
* Totals survive quitting (playtime.json in the data folder), so a world played over
  several sittings adds up.
* Every finished world is appended to clear_times.csv as a "clear" row with its time, and
  every score the game posts as a "post" row with the time measured for that world, next to
  the game's own value, so real clear times can be looked at. The measured time is what is
  sent to the shared leaderboard (as `pt`, in seconds).

Loading a save state taken earlier in a world does not take time off: only time spent
watching the game run is ever added.

A run in which the player went back is still timed and logged, but its time is never sent
with the score, so the shared leaderboard (which ignores a score that comes without a time)
does not record it. States make a run easy to repeat, and a time measured across a jump is not
a fair time. The score still goes into your own table, and the player is told it was not shared.

Going back means a rewind: loading a state older than the newest one this data folder has
written, or reloading a state to retry after playing on for more than RESUME_SLACK_MS of game
clock. Resuming is not a rewind: the launcher's Continue, an autosave made on quitting, and the
Android app being restored all load the newest state. Every state carries a number (its
"playtime_mark", taken from state_seq in playtime.json) so that the newest one can be told from
an older one. A state written by an older version has no number: it counts as the newest only
while state_seq is 0 and the file is the most recently modified one in its folder.

The retry rule relies on Continue and the Android restore always loading into a new PlayTimer
(desktop Continue starts a new game process; an Android restore is a new process or a new
_Game, hence a new Emulator): there the retry counter starts unset, so it never fires. A state
write resets the counter to 0, so autosave-on-quit and then Continue reads 0 s even within
one process. Only a write resets it: a load starts it when it is unset but never restarts it,
so loading another state in between cannot hide a retry.
"""

from __future__ import annotations

import collections
import json
import os
import re
import time
from urllib.parse import parse_qs, urlsplit

WORLD_FILES = {"training.m3g": "training", "island.m3g": "island",
               "agrabah.m3g": "agrabah", "castle.m3g": "castle"}
CSV_HEADER = "when,event,world,score,play_seconds,game_t"
OLD_CSV_HEADER = "when,world,score,play_seconds,game_t"      # before clears were logged too
SUMMARY_LABELS = {"Munny": "munny", "EXP": "exp", "Level": "level", "Score": "score"}   # as the game draws them
MAX_GAP_MS = 60_000          # a longer silence between frames is not play (a stall, a prompt)
SAVE_EVERY_MS = 30_000
RESUME_SLACK_MS = 10_000     # reloading the newest state after more game clock than this since a state was last written is a retry (a load in between does not restart the count)
NOTICES_MAX = 4              # newest "not shared" lines kept for the player; a run with no window never drains them


class PlayTimer:
    def __init__(self, emu, path: str):
        self.emu = emu
        self.path = path
        self.totals: dict = {}        # world -> ms played in the current run
        self.clears: dict = {}        # world -> ms of the last finished run
        self.world = None             # the world on screen, if any
        self.last = None              # game clock at the last tick
        self.stats: dict = {}         # munny, exp, level, score read off the latest Summary screen
        self.state_used: set = set()  # worlds whose current run had a save state loaded (kept in the file)
        self.fair: set = set()        # worlds whose last clear may be posted: finished without going back (kept in the file)
        self.state_seq = 0            # the number of the newest save state this data folder has written (kept in the file)
        self.notices: collections.deque = collections.deque(maxlen=NOTICES_MAX)   # what to tell the player (drained by the window or the app; capped, since headless runs never drain it)
        self._since_state = None      # game clock ms since this timer last wrote a state, or since its first load if it wrote none; None: neither yet (a later load never restarts it)
        self.shared_best: dict = {}   # world -> [score, seconds] of the best run this copy has shared (kept in the file)
        self._label = None            # (stat, y) of the label just drawn, waiting for its number
        self._unsaved = 0
        self._load()

    # ---------------------------------------------------------------- file
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(d, dict):
            return
        readers = {                                   # each read on its own, so one damaged field loses only itself
            "totals": (lambda v: {k: int(x) for k, x in v.items()}, {}),
            "clears": (lambda v: {k: int(x) for k, x in v.items()}, {}),
            "state_used": (lambda v: {str(w) for w in v}, []),
            "fair": (lambda v: {str(w) for w in v}, []),
            "state_seq": (int, 0),
            "shared_best": (lambda v: {str(k): [int(x[0]), int(x[1])] for k, x in v.items()}, {}),
        }
        for name, (read, default) in readers.items():
            try:
                setattr(self, name, read(d.get(name, default)))
            except (ValueError, AttributeError, TypeError, IndexError, KeyError):
                pass
        if "state_seq" not in d:
            self.state_used = set()       # written before the fix: the old rule marked runs that were only resumed

    def save(self):
        self.tick()
        self._write()

    def _write(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"totals": self.totals, "clears": self.clears,
                           "state_used": sorted(self.state_used), "fair": sorted(self.fair),
                           "state_seq": self.state_seq, "shared_best": self.shared_best}, f)
            os.replace(tmp, self.path)
            self._unsaved = 0
        except OSError:
            pass                      # the timer must never disturb the game

    # ---------------------------------------------------------------- counting
    def tick(self, _frame=None):
        now = self.emu.clock_ms()
        if self.last is not None:
            d = now - self.last
            if 0 < d <= MAX_GAP_MS:
                if self._since_state is not None:
                    self._since_state += d
                if self.world:
                    self.totals[self.world] = self.totals.get(self.world, 0) + d
                    self._unsaved += d
        self.last = now
        if self._unsaved >= SAVE_EVERY_MS:
            self._write()

    def next_mark(self) -> dict:
        """The number to store in the next save state this timer's data folder writes."""
        return {"seq": self.state_seq + 1}

    def state_written(self, mark):
        """A save state carrying `mark` has just been written: it is now the newest, and the
        retry counter restarts (so loading it at once, as Continue does, is never a retry)."""
        if isinstance(mark, dict) and isinstance(mark.get("seq"), int):
            self.state_seq = max(self.state_seq, mark["seq"])
        self._since_state = 0
        self._write()

    def resync(self, world=None, mark=None, newest_file=False) -> bool:
        """After a save state is loaded: the clock jumped, so start again from here, in the
        world the state was taken in. Returns True when the load was a rewind.

        A rewind keeps that world's run, and any clear finished before the state was loaded, off
        the shared leaderboard. A resume (the newest state: Continue, the autosave on quitting, the
        Android app restored) changes nothing about what may be shared. A state is a rewind when
        its number is below state_seq; a higher or equal number is the newest (a higher one means
        this timer lost track, and state_seq is raised to it). A state with no number (made by an
        older version) is the newest only while state_seq is 0 and `newest_file` says it is the
        most recently modified state in its folder. Either way, reloading the newest state counts
        as a rewind (a retry) when more than RESUME_SLACK_MS of game clock ran since this timer
        last wrote a state (before any write: since its first load; a load in between never
        restarts it). Continue and the Android restore always load into a new
        PlayTimer, where that counter is None, and a state write resets it to 0, so neither
        is ever a retry."""
        if isinstance(mark, dict) and isinstance(mark.get("seq"), int):
            seq = mark["seq"]
            rewind = seq < self.state_seq
            if seq > self.state_seq:
                self.state_seq = seq
        else:
            rewind = not (self.state_seq == 0 and newest_file)
        if not rewind and self._since_state is not None and self._since_state > RESUME_SLACK_MS:
            rewind = True                 # reloaded to retry after playing on: the counter is None after Continue or a restore
        self.world = world
        self.last = self.emu.clock_ms()
        if self._since_state is None:
            self._since_state = 0     # a load starts the retry count but never restarts it
        if rewind:
            self.fair.clear()
            if world:
                self.state_used.add(world)
                self.emu.log(f"[time] went back to an earlier save state: this {world} run will not be shared")
            else:
                self.emu.log("[time] went back to an earlier save state: a finished run waiting to be posted "
                             "will not be shared")
        else:
            self.emu.log("[time] resumed from the newest save state: this run still counts for the shared leaderboard")
        self._write()
        return rewind

    def file_opened(self, name: str):
        world = WORLD_FILES.get(name.lower().replace("\\", "/").rsplit("/", 1)[-1])
        if world and world != self.world:
            self.tick()
            self.world = world

    def text_drawn(self, text: str, x=None, y=None):
        """Every string the game draws comes through here (display.DrawText): the Summary's
        heading ends the run, and its rows are read as a label followed by a number at the
        same height. The screen is drawn again every frame, so the numbers are simply kept
        up to date; the heading starts each pass afresh."""
        if text == "SUMMARY":
            self.stats, self._label = {}, None
            self.summary()
        elif text in SUMMARY_LABELS:
            self._label = (SUMMARY_LABELS[text], y)
        elif self._label is not None and y == self._label[1] and re.fullmatch(r"\d{1,9}", text):
            self.stats[self._label[0]] = int(text)
            self._label = None

    def summary(self):
        """The world is finished. The Summary is drawn on every frame, so this only acts once."""
        if not self.world:
            return
        self.tick()
        ms = self.totals.pop(self.world, 0)
        if ms > 0:
            self.clears[self.world] = ms
            self.log_row("clear", self.world, "", round(ms / 1000), "")
            if self.world in self.state_used:
                self.fair.discard(self.world)
                self.emu.log(f"[time] {self.world}: you went back to an earlier save state in this run, "
                             "so its score stays on your own table and is not shared")
            else:
                self.fair.add(self.world)
        self.state_used.discard(self.world)
        self.world = None
        self.save()

    # ---------------------------------------------------------------- scores
    def on_post(self, url: str):
        """The game is posting a score: note how long that world took."""
        parts = urlsplit(url)
        if not parts.path.lower().endswith("/rank.php"):
            return
        q = {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
        lid = q.get("lid", "").lower()
        world = "island" if lid == "wonderland" else lid      # that screen repeats the Island run
        ms = self.clears.get(world)
        text = "not measured" if ms is None else f"{ms // 60000}:{ms // 1000 % 60:02d} of play"
        if ms is not None and world not in self.fair:
            text += ", not shared (you went back to an earlier save state)"
        self.emu.log(f"[time] {lid} score {q.get('s', '?')}: {text} (the game's own value: {q.get('t', '?')})")
        self.log_row("post", lid, q.get("s", ""), "" if ms is None else round(ms / 1000), q.get("t", ""))

    def stats_for_url(self, url: str):
        """{'munny', 'exp', 'level'} for the score a rank.php request posts, if the Summary
        screen just showed numbers that make exactly that score (Munny + 100 x EXP), else None:
        a score is never sent with numbers it was not made of."""
        parts = urlsplit(url)
        if not parts.path.lower().endswith("/rank.php"):
            return None
        q = {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
        try:
            score = int(q.get("s", ""))
        except ValueError:
            return None
        st = self.stats
        if "munny" not in st or "exp" not in st or st["munny"] + 100 * st["exp"] != score:
            return None
        if "score" in st and st["score"] != score:
            return None
        out = {"munny": st["munny"], "exp": st["exp"]}
        if "level" in st:
            out["level"] = st["level"]
        return out

    def seconds_for_url(self, url: str):
        """The measured time, in whole seconds, for the world a rank.php request is about, or
        None if that run was not measured, or was not a fair one (the player went back to an
        earlier save state in it, or since its Summary), or does not beat the best
        run this copy has already shared for that world (a higher score, or the same score in less
        time): the shared leaderboard records no score that comes without a time."""
        parts = urlsplit(url)
        if not parts.path.lower().endswith("/rank.php"):
            return None             # rankex.php (the HIGH SCORES Update) posts no score
        q = {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}
        lid = q.get("lid", "").lower()
        world = "island" if lid == "wonderland" else lid
        ms = self.clears.get(world)
        shown = q.get("s", "?")
        if ms is None:
            self._not_shared(world, shown, "this run was not timed",
                             "this run was not timed")
            return None
        if world not in self.fair:
            self._not_shared(world, shown, "you went back to an earlier save state",
                             "you went back to an earlier save state in this run")
            return None
        secs = max(0, round(ms / 1000))
        best = self.shared_best.get(world)
        try:
            score = int(q.get("s", ""))
        except ValueError:
            return None
        if best and (score < best[0] or (score == best[0] and secs >= best[1])):
            self._not_shared(world, score, f"it is not higher than the {best[0]} already sent",
                             f"it is not higher than the {best[0]} already sent for {world.capitalize()}")
            return None
        return secs

    def _not_shared(self, world, score, why_log: str, why_player: str):
        """This client keeps a score off the shared leaderboard: log it once, and queue a short
        line for the player (the game window or the app shows it). Never claims a score is on
        the board: the server refuses some posts silently, so the client cannot know."""
        self.emu.log(f"[time] {world} score {score}: not shared, {why_log}")
        self.notices.append(f"Score not shared: {why_player}. It is kept on your own table.")

    def share_unanswered(self, url: str):
        """No reply even after a retry; it may have arrived late, so never say it did not."""
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query, keep_blank_values=True).items()}
        lid = q.get("lid", "").lower()
        world = "island" if lid == "wonderland" else lid
        self.emu.log(f"[time] {world} score {q.get('s', '')}: may not be shared, "
                     "the shared leaderboard didn't answer in time")
        self.notices.append("Score may not be shared: the shared leaderboard did not answer in time. "
                            "It is kept on your own table.")

    def shared(self, url: str, seconds):
        """A score went to the shared leaderboard with this time: it is now the one to beat."""
        if seconds is None:
            return
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query, keep_blank_values=True).items()}
        lid = q.get("lid", "").lower()
        try:
            score = int(q.get("s", ""))
        except ValueError:
            return
        self.shared_best["island" if lid == "wonderland" else lid] = [score, int(seconds)]
        self._write()

    def log_row(self, event: str, world, score, seconds, game_t):
        """Append a line to clear_times.csv: a world finished ("clear") or a score posted ("post")."""
        path = self.csv_path()
        try:
            self._upgrade_csv(path)
            new = not os.path.exists(path)
            with open(path, "a", encoding="utf-8", newline="") as f:
                if new:
                    f.write(CSV_HEADER + "\n")
                f.write("%s,%s,%s,%s,%s,%s\n" % (
                    time.strftime("%Y-%m-%d %H:%M:%S"), event, world, score, seconds, game_t))
        except OSError:
            pass                      # the timer must never disturb the game

    @staticmethod
    def _upgrade_csv(path: str):
        """A file from before clears were logged has one row per posted score and no event
        column: give it one, keeping every row."""
        try:
            with open(path, encoding="utf-8", newline="") as f:
                lines = f.read().splitlines()
        except OSError:
            return
        if not lines or lines[0].strip() != OLD_CSV_HEADER:
            return
        out = [CSV_HEADER]
        for line in lines[1:]:
            when, _, rest = line.partition(",")
            if when:
                out.append(f"{when},post,{rest}")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(out) + "\n")

    def csv_path(self) -> str:
        return os.path.join(os.path.dirname(self.path), "clear_times.csv")
