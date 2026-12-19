"""Report whether a language folder fits the game's M3G files."""

import argparse
import sys
import zlib
from difflib import SequenceMatcher
from itertools import zip_longest
from pathlib import Path

# The report is read-only even when run with -I and no existing bytecode cache.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from khvcemu import language  # noqa: E402


SCRIPT_COMMANDS = frozenset({
    "setvar", "ifvar", "setstate", "adjustvalue", "savegame", "loadclipart",
    "playsequence", "adduitext", "setcollectables", "summary",
    "if", "else", "endif", "break",
})


def has_command(line):
    words = line.split(maxsplit=1) if line is not None else []
    return bool(words and words[0].lower() in SCRIPT_COMMANDS)


def parameters(data):
    for _, section in language.m3g.read_sections(data, limit=language._SECTION_LIMIT)[1:]:
        for _, _, _, params, _ in language.m3g.user_params(section):
            for _, value in params:
                yield language._parameter_lines(value)


def report_pairs(english, translation):
    if len(english) == len(translation):
        yield from zip(english, translation)
        return
    # Find unchanged lines around insertions and deletions. The loader only
    # uses parameters with equal line counts to match labels.
    for _, old_start, old_end, new_start, new_end in SequenceMatcher(None, english, translation).get_opcodes():
        yield from zip_longest(english[old_start:old_end], translation[new_start:new_end])


def report_lines(name, original, translated, show):
    changed = unchanged = 0
    for number, (english, translation) in enumerate(zip(parameters(original), parameters(translated)), 1):
        if len(english) != len(translation):
            print(f"  {name} parameter {number} has different line counts "
                  f"({len(english)} -> {len(translation)})")
        for index, (old, new) in enumerate(report_pairs(english, translation), 1):
            if old == new:
                unchanged += 1
                continue
            changed += 1
            location = f"{name} parameter {number}, line {index}"
            flagged = has_command(old) or has_command(new)
            if flagged or show:
                prefix = "Review script command at " if flagged else ""
                detail = f": {old!r} -> {new!r}" if show else ""
                print(f"  {prefix}{location}{detail}")
    print(f"{name}: layout accepted, {changed} changed, {unchanged} unchanged")


def report(game, folder, show):
    # The game argument can point at the BREW dump or directly at its M3G folder.
    mod = game / "mod" / "11839"
    originals = {p.name.lower(): p for p in sorted((mod if mod.is_dir() else game).iterdir())
                 if p.suffix.lower() == ".m3g" and p.is_file()}
    paths = sorted(p for p in folder.iterdir() if p.is_file())
    candidates = [p for p in paths if p.suffix.lower() == ".m3g"]
    if len(paths) != len(candidates):
        print(f"Ignored {len(paths) - len(candidates)} non-M3G file(s)")

    checked = set()
    errors = []
    pairs = []
    for path in candidates:
        name = path.name.lower()
        if name not in originals:
            print(f"{path.name}: skipped, no matching game file")
            continue
        try:
            if name in checked:
                raise ValueError("duplicate case-insensitive file name")
            with path.open("rb") as stream:
                translated = stream.read(language._FILE_LIMIT + 1)
            if len(translated) > language._FILE_LIMIT:
                raise ValueError("file exceeds 256 KiB")
            original = originals[name].read_bytes()
            file_pairs = list(language._file_pairs(original, translated))
        except (OSError, ValueError, zlib.error) as exc:
            errors.append(f"{path.name}: {exc}")
            print(f"{path.name}: layout refused, {exc}")
            continue
        report_lines(path.name, original, translated, show)
        checked.add(name)
        pairs.extend(file_pairs)

    if not checked and not errors:
        errors.append("No usable M3G files in the language folder")
    print("Label table (English -> display text)")
    try:
        labels, loading = language.match_labels(pairs)
    except language.LanguageError as exc:
        print("  Unavailable")
        print("Loading words: unavailable")
        errors.append(str(exc))
    else:
        for label in language._LABELS:
            words = [word for word, english in labels.items() if english == label]
            text = ", ".join(repr(word) for word in words) if words else "no mapping"
            print(f"  {label} -> {text}")
        print("Loading words: " + ", ".join(repr(word) for word in loading))

    if errors:
        raise language.LanguageError("; ".join(errors))
    print(f"accepted ({len(checked)} M3G files)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True, help="BREW dump or original M3G folder")
    parser.add_argument("--folder", type=Path, required=True, help="language folder to check")
    parser.add_argument("--show", action="store_true", help="show every changed line pair")
    args = parser.parse_args()
    try:
        report(args.game, args.folder, args.show)
    except (language.LanguageError, OSError) as exc:
        print(f"Refused: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
