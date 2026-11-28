"""Chapter (episode) handling for Kingdom Hearts V CAST.

How the real game moves between worlds (read from kh.mod):
  * savegame.dat holds Sora's stats plus the *name of the current world*
    ("island", "wonderland", "agrabah", "castle"); four "0"/"1" characters
    before it are spells Sora has (see SPELL_CHARS).
  * Every world's assets (.m3g scenes, .pmd/.mid audio) sit in the game's
    own folder. The phone only ever had one episode installed; finishing a
    world made the game download the next episode's files from
    http://swervenet.superscape.com/disney/download.php (via IWeb), which
    overwrote the folder.
  * The community package merges the files of every recovered episode into
    one folder, so all worlds except Wonderland are present at once.

What this module does:
  * `install_save` seeds savegame.dat from one of the dump's per-world save
    files (savegame(island).dat etc.) so you can start at any world.
  * `install_patches` supplies a stand-in for the lost Wonderland episode that
    ends at once, so a playthrough continues from the Island to Agrabah. The
    download itself isn't served: the dead server can't be reached.
"""

from __future__ import annotations

import glob
import os
import re
import struct
from typing import Optional

from .files import backup_progress_file
# the Wonderland theme lookup lives in paths (standard library only) so the launcher can check it too
from .paths import MUSIC_EXTS, find_wonderland_music  # noqa: F401

WORLDS = ("training", "island", "wonderland", "agrabah", "castle")
ALIASES = {"maleficent": "castle", "maleficient": "castle", "maleficents": "castle",
           "castle": "castle", "island": "island", "swashbuckler": "island",
           "agrabah": "agrabah", "wonderland": "wonderland", "training": "training"}
MISSING_WORLDS = {"wonderland"}


def find_save_files(game_root: str) -> dict:
    """{world: path} for savegame(<name>).dat files next to the dump."""
    out = {}
    for p in glob.glob(os.path.join(game_root, "savegame*.dat")) + \
            glob.glob(os.path.join(game_root, "saves", "*.dat")):
        m = re.search(r"\(([^)]+)\)", os.path.basename(p)) or \
            re.match(r"(?:savegame[_-])?([a-z]+)\.dat$", os.path.basename(p).lower())
        if m:
            world = ALIASES.get(m.group(1).lower())
            if world:
                out[world] = p
    return out


def save_world(data: bytes) -> Optional[str]:
    """Current world named inside a savegame.dat, if any."""
    for w in WORLDS:
        if w.encode() in data:
            return w
    return None


# The four characters right before the world's name in savegame.dat ("0101agrabah") are spells Sora has, "0" or "1"
# each: the first is Fire and the second Blizzard (seen by making the game run `adjustValue FIRE 1` or
# `adjustValue BLIZZARD 1` and autosave: 0001 became 1001 or 0101). What the last two mean is not known.
SPELL_CHARS = {"fire": 0, "blizzard": 1}
# The spells a world's starting save should carry, the ones the earlier worlds give: Blizzard on the Island
# (island_top.m3g), Fire in Agrabah (agrabah_housing.m3g). The dump's Castle save has neither ("0001"), so the
# Castle's first drawbridge, which only drops to magic, could not be crossed when starting at the Castle.
START_SPELLS = {"agrabah": ("blizzard",), "castle": ("blizzard", "fire")}


# The stats a world's starting save should have, like a player arriving there from the worlds before. The dump's
# Castle save starts at level 9 with 517 EXP (it came from someone's own playthrough, not the game's own data), and
# level 9 seems to be where EXP stops counting: a Castle run from it ended at 506 to 520 EXP, so every Castle start
# beat every real playthrough on the leaderboard (about 51,000 to 52,000 against 37,000 to 47,000). Players who
# finished Agrabah were at level 6 with 227 to 274 EXP and 34 to 106 Munny (the live board, 2026-11), so the Castle
# starts there. A level-up raises Max Health, Strength or Defense; the dump's 9 level-ups gave each +3 over the
# first worlds' 5 / 1 / 1, so 6 give +2 each. The items are a guess. Saved layout (little-endian, worked out
# from the values, not the code): floats health and max health at 0 and 4, then ints from 8: magic, max magic, Munny,
# Strength, Defense, EXP, level, Potion, Hi-Potion, Ether.
START_STATS = {
    "castle": dict(health=7.0, max_health=7.0, magic=5, max_magic=5, munny=75, strength=3, defense=3, exp=240,
                   level=6, potion=2, hipotion=0, ether=2),
}
_INTS = ("magic", "max_magic", "munny", "strength", "defense", "exp", "level", "potion", "hipotion", "ether")


def starting_save(world: str, data: bytes) -> bytes:
    """A world's starting save with the spells the earlier worlds would have given (see START_SPELLS) and, for the
    Castle, the stats of a player arriving from Agrabah (see START_STATS)."""
    m = re.search(rb"([01]{4})" + re.escape(world.encode()) + rb"\x00", data)
    if not m:
        return data
    code = bytearray(m.group(1))
    for spell in START_SPELLS.get(world, ()):
        code[SPELL_CHARS[spell]] = ord("1")
    out = bytearray(data[:m.start(1)] + bytes(code) + data[m.end(1):])
    stats = START_STATS.get(world)
    if stats and len(out) >= 0x30:
        struct.pack_into("<ff", out, 0, stats["health"], stats["max_health"])
        struct.pack_into("<10i", out, 8, *(stats[k] for k in _INTS))
    return bytes(out)


def install_save(emu, world: str) -> str:
    world = ALIASES.get(world.lower(), world.lower())
    saves = find_save_files(emu.game_root)
    if world not in saves:
        raise SystemExit(f"no save for '{world}' found; available: {', '.join(sorted(saves)) or 'none'}")
    data = starting_save(world, open(saves[world], "rb").read())
    overlay = os.path.join(emu.data_dir, "files")
    os.makedirs(overlay, exist_ok=True)
    target = os.path.join(overlay, "savegame.dat")
    if os.path.isfile(target):
        with open(target, "rb") as f:
            current = f.read()
        stock = [open(p, "rb").read() for p in saves.values()]
        stock += [starting_save(w, s) for w, s in zip(saves, stock)]     # also the fixed copies this function writes
        if current != data and current not in stock:
            # a real save with progress: keep a copy before replacing it
            kept = backup_progress_file(target, os.path.join(emu.data_dir, "save_backups"), emu.log)
            emu.log("[chapters] WARNING: --start replaces your current save with the dump's "
                    f"starting {world} save" + (f"; your old one was copied to {kept}" if kept else ""))
    with open(target, "wb") as f:
        f.write(data)
    emu.log(f"[chapters] savegame.dat seeded from {os.path.basename(saves[world])} (world: {world})")
    return world


# island_exit.m3g ends Swashbuckler's Island with this script line. The
# replacement keeps the byte length (scripts are length-prefixed); the
# script parser ignores the trailing spaces.
WONDERLAND_SUMMARY = b"summary wonderland"
AGRABAH_SUMMARY = b"summary agrabah   "


# The world file training.m3g starts with this root script; the stand-in
# Wonderland world is a copy whose root script just ends the world at once.
TRAINING_ROOT_SCRIPT_START = b"if SECTION6\r\n"


def make_wonderland_world(training_m3g: bytes) -> bytes:
    """A stand-in wonderland.m3g: training.m3g with its root script replaced by
    `summary agrabah` (same length, padded with spaces). Loading it makes the
    game show the Summary, autosave and move on to Agrabah's journal and splash."""
    from . import m3g
    for comp, raw in m3g.read_sections(training_m3g):
        i = raw.find(TRAINING_ROOT_SCRIPT_START)
        if i < 0:
            continue
        # the script text runs up to the first non-text byte
        j = i
        while j < len(raw) and (32 <= raw[j] < 127 or raw[j] in (9, 10, 13)):
            j += 1
        old = raw[i:j]
        new = b"summary agrabah".ljust(len(old), b" ")
        patched, n = m3g.replace_text(training_m3g, old, new)
        if n:
            return patched
    raise ValueError("training.m3g root script not found")


def install_patches(emu, skip_wonderland: bool = True):
    """Handle the lost Wonderland episode (the dump on disk is never modified).

    The Island's ending says `summary wonderland`, which makes the game show
    the Wonderland journal text and splash screen (both survive in the dump),
    then look for wonderland.m3g. That file is lost, so khvcemu supplies a
    stand-in that immediately ends the world with `summary agrabah`: Continue
    on the Wonderland splash leads on to Agrabah. If a Wonderland theme is
    present (see find_wonderland_music) it plays on the Wonderland splash as
    wonderland.mid, the name the game asks for."""
    from . import m3g
    if not skip_wonderland:
        return
    vfs = emu.vfs
    if vfs.resolve("wonderland.m3g") is None:
        training = vfs.read_file("training.m3g")
        try:
            world = make_wonderland_world(training) if training else None
        except ValueError:
            world = None
        if world:
            vfs.virtual["wonderland.m3g"] = lambda: world
        else:
            # fall back to skipping the Wonderland screens altogether
            def reroute(data: bytes) -> bytes:
                patched, n = m3g.replace_text(data, WONDERLAND_SUMMARY, AGRABAH_SUMMARY)
                if n:
                    emu.log("[chapters] Wonderland is lost media: Swashbuckler's Island will "
                            "continue to Agrabah")
                return patched
            vfs.patchers["island_exit.m3g"] = reroute
            return
    if vfs.resolve("wonderland.mid") is None:
        music = find_wonderland_music(emu.game_root)
        if music:
            def load(path=music):
                with open(path, "rb") as f:
                    return f.read()
            vfs.virtual["wonderland.mid"] = load
            emu.logv(f"[chapters] Wonderland splash music: {music}")
