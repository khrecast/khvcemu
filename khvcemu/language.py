"""Validate and install translated M3G text from a language folder."""

from __future__ import annotations

import re
import zlib
from collections import defaultdict
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

from . import m3g

_LABELS = ("SUMMARY", "Munny", "EXP", "Level", "Score")
_LABEL_AT_END = re.compile(r"""(.*[ "'\x91-\x94])(""" + "|".join(_LABELS) + r""")(["'\x91-\x94]?)""")
_CONTROL_RUN = re.compile(r"[\x00-\x1f]+")
_LOADING_LINE = re.compile(r"Loading\.+")
_FILE_LIMIT = 256 * 1024
_SECTION_LIMIT = 1024 * 1024
_STATE_ENTRIES = 32
_STATE_LENGTH = 64


class LanguageError(Exception):
    """A language pack cannot be used with the game's files."""


@dataclass
class Pack:
    files: dict
    labels: dict
    loading: tuple
    lines: dict


def _parameter_lines(data):
    return [line for line in _CONTROL_RUN.split(data.decode("latin-1")) if line]


def _file_pairs(original, translated):
    """Match parameter lines only after checking the surrounding M3G layout."""
    old_sections = m3g.read_sections(original, limit=_SECTION_LIMIT)
    new_sections = m3g.read_sections(translated, limit=_SECTION_LIMIT)
    if len(old_sections) != len(new_sections):
        raise ValueError("section count differs")
    if not old_sections:
        raise ValueError("M3G header section is missing")
    if [comp for comp, _ in old_sections] != [comp for comp, _ in new_sections]:
        raise ValueError("section compression differs")

    for (_, old_raw), (_, new_raw) in zip(old_sections[1:], new_sections[1:]):
        old_objects = m3g.user_params(old_raw)
        new_objects = m3g.user_params(new_raw)
        if len(old_objects) != len(new_objects):
            raise ValueError("object count differs")
        for old, new in zip(old_objects, new_objects):
            old_type, old_id, old_tracks, old_params, old_rest = old
            new_type, new_id, new_tracks, new_params, new_rest = new
            if old_type != new_type:
                raise ValueError("object type differs")
            if old_id != new_id:
                raise ValueError("object user ID differs")
            if old_tracks != new_tracks:
                raise ValueError("object animation tracks differ")
            if [key for key, _ in old_params] != [key for key, _ in new_params]:
                raise ValueError("object parameter IDs differ")
            if old_rest != new_rest:
                raise ValueError("remaining object data differs")
            for (key, old_data), (_, new_data) in zip(old_params, new_params):
                english = _parameter_lines(old_data)
                translation = _parameter_lines(new_data)
                if len(english) == len(translation):
                    yield from zip(english, translation)
                elif any(line in _LABELS or _LABEL_AT_END.fullmatch(line) for line in english):
                    raise ValueError(f"parameter {key} contains a label and its line count differs")


def load_folder(folder, read_original, log) -> Pack:
    """Read a folder and check every replacement before returning the pack."""
    files = {}
    lines = defaultdict(set)
    paths = sorted(path for path in Path(folder).iterdir() if path.is_file())
    candidates = [path for path in paths if path.name.lower().endswith(".m3g")]
    if len(paths) != len(candidates):
        log(f"[language] Ignored {len(paths) - len(candidates)} non-M3G file(s)")

    for path in candidates:
        name = path.name.lower()
        try:
            original = read_original(name)
            if original is None:
                log(f"[language] Skipped {path.name}: no matching game file")
                continue
            with path.open("rb") as stream:
                data = stream.read(_FILE_LIMIT + 1)
            if len(data) > _FILE_LIMIT:
                raise ValueError("file exceeds 256 KiB")
            if name in files:
                raise ValueError("duplicate case-insensitive file name")
            for english, translated in _file_pairs(original, data):
                lines[english].add(translated)
        except (ValueError, zlib.error) as exc:
            raise LanguageError(f"{path.name}: {exc}") from exc
        files[name] = data

    if not files:
        raise LanguageError("No usable M3G files in the language folder")
    pairs = ((english, translated) for english, choices in lines.items() for translated in sorted(choices))
    labels, loading = match_labels(pairs)
    return Pack(files, labels, loading, dict(lines))


def match_labels(pairs) -> tuple[dict, tuple]:
    """Find the text drawn for the play timer's labels and loading screens."""
    from .display import fix_text

    whole = defaultdict(set)
    embedded = defaultdict(set)
    loading = {"Loading": None}
    for english, translated in pairs:
        if _LOADING_LINE.fullmatch(english):
            word = fix_text(translated.rstrip("."))
            if word.strip():
                loading[word] = None
        if english in _LABELS:
            choices = whole[english]
            word = translated
        else:
            match = _LABEL_AT_END.fullmatch(english)
            if not match:
                continue
            before, label, after = match.groups()
            choices = embedded[label]
            if not translated.startswith(before) or not translated.endswith(after):
                continue
            word = translated[len(before):len(translated) - len(after)]
        word = fix_text(word)
        if word.strip():
            choices.add(word)

    labels = {}
    for label in _LABELS:
        choices = whole.get(label, embedded.get(label))
        if choices is None:
            continue
        if not choices:
            raise LanguageError(f"No matching translation for {label}")
        for word in sorted(choices):
            unmapped_label = word in _LABELS and word not in whole and word not in embedded
            other = word if unmapped_label else labels.get(word)
            if other is not None and other != label:
                raise LanguageError(f"{word!r} would stand for both {other} and {label}")
            labels[word] = label
    return labels, tuple(loading)


def _replacement(data, previous):
    def patch(_original):
        return previous(data) if previous is not None else data

    return patch


def install(emu, folder) -> bool:
    """Install all of a language pack or leave the emulator's text alone."""
    if not folder:
        return False
    try:
        if next(Path(folder).iterdir(), None) is None:
            return False
        vfs = emu.vfs
        pack = load_folder(folder, vfs.read_file, emu.log)
    except (LanguageError, OSError) as exc:
        emu.log(f"[language] Language folder not used: {exc}")
        playtime = getattr(emu, "playtime", None)
        if playtime is not None:
            playtime.notices.append("Language folder not used: the game's text stays English. The log says why.")
        return False

    cache = getattr(vfs, "_patched", None)
    for name, data in pack.files.items():
        vfs.patchers[name] = _replacement(data, vfs.patchers.get(name))
        if cache is not None:
            cache.pop(name, None)
    emu.text_labels = pack.labels
    emu.loading_words = pack.loading
    emu.log(f"[language] Installed {len(pack.files)} translated M3G file(s)")
    return True


def state_value(emu) -> dict:
    """Return the text recognition data stored as game_text in a save state."""
    return {"labels": dict(getattr(emu, "text_labels", {})),
            "loading": list(getattr(emu, "loading_words", ("Loading",)))}


def apply_state_value(emu, value) -> None:
    """Merge bounded text recognition data from a save state."""
    if not isinstance(value, dict):
        return
    labels, loading = value.get("labels"), value.get("loading")
    if not isinstance(labels, dict) or not isinstance(loading, (list, tuple)):
        return

    merged_labels = dict(getattr(emu, "text_labels", {}))
    for word, label in islice(labels.items(), _STATE_ENTRIES):
        if _state_word(word) and isinstance(label, str) and label in _LABELS:
            merged_labels[word] = label
    merged_loading = dict.fromkeys(getattr(emu, "loading_words", ("Loading",)))
    for word in islice(loading, _STATE_ENTRIES):
        if _state_word(word):
            merged_loading[word] = None
    emu.text_labels = merged_labels
    emu.loading_words = tuple(merged_loading)


def _state_word(word):
    return isinstance(word, str) and 0 < len(word) <= _STATE_LENGTH
