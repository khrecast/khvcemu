"""Read Jiminy's Journal (the website's feedback board) and answer posts, through wrangler.

    python tools/journal.py list [--all]                 posts without a reply (--all: every post, hidden ones too)
    python tools/journal.py show ID                      one post in full, with its reply if it has one
    python tools/journal.py reply ID --file reply.txt    save a public reply under post ID (shows on the site at once)
    python tools/journal.py reply ID --text "..."        the same, with the text on the command line
        --replace    change a reply that is already there (otherwise refused)
        --dry-run    print the SQL and change nothing (it still reads the post, to check for a reply)

It does what the admin page (https://scores.khrecast.com/feedback/admin) does for "Save reply", writing the same
two columns (reply, replied) of the live database directly, so it needs no admin key: only the Cloudflare login
that `npx wrangler` has, on the account that holds the khvcemu-leaderboard database. Reading never fetches email
addresses; it only says whether one was left (the admin page's "Email this reply" button uses it).
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = "khvcemu-leaderboard"
MAX_REPLY = 3000                     # server/feedback.js LIMITS.messageMax, which the admin page's reply is cut to
COLUMNS = ("id, posted, kind, nick, device, version, message, hidden, fixed, reply, replied, "
           "(email IS NOT NULL AND email != '') AS has_email")


def clean_reply(text: str) -> str:
    """What server/feedback.js cleanText(text, MAX_REPLY, true) keeps: newlines and tabs, no other control
    characters, trimmed, at most MAX_REPLY characters."""
    s = str(text).replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", s)
    return s.strip()[:MAX_REPLY].strip()


def sql_text(s: str) -> str:
    """A SQL string literal (single quotes doubled)."""
    return "'" + s.replace("'", "''") + "'"


def reply_sql(post_id: int, text: str, now: int, replace: bool = False) -> str:
    """The UPDATE that saves the reply. Without `replace` it only touches a post that has no reply yet."""
    if not isinstance(post_id, int) or post_id < 1:
        raise ValueError("a post id is a whole number from 1")
    guard = "" if replace else " AND (reply IS NULL OR reply = '')"
    return f"UPDATE feedback SET reply = {sql_text(text)}, replied = {int(now)} WHERE id = {post_id}{guard};"


def parse(text: str) -> list:
    """The rows out of wrangler's --json output (it may print other lines before the JSON)."""
    start = text.find("[")
    if start < 0:
        raise SystemExit("wrangler gave no rows:\n" + text[-600:])
    data = json.loads(text[start:])
    return [row for block in data for row in block.get("results", [])]


def wrangler(args: list, timeout: int = 300) -> str:
    # npx is npx.cmd on Windows; a list (no shell) passes the SQL as one argument
    cmd = ["npx.cmd" if os.name == "nt" else "npx", "--yes", "wrangler", "d1", "execute", DB, "--remote", "--json", *args]
    try:
        r = subprocess.run(cmd, cwd=os.path.join(ROOT, "server"), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise SystemExit("wrangler did not answer in 5 minutes (no internet, or the login needs refreshing).")
    out = r.stdout + r.stderr
    if r.returncode and re.search(r'"code":\s*7404\b', out):
        raise SystemExit(f"Cloudflare has no database {DB} on the account wrangler is signed in to. Sign in to the "
                         "khrecast account: in server/, `npx wrangler logout` then `npx wrangler login`.")
    if r.returncode:
        raise SystemExit("wrangler failed:\n" + out[-600:])
    return r.stdout


def query(sql: str) -> list:
    """A read-only SELECT (one line, no double quotes). Only --command returns rows: --file is an import and
    answers with a summary."""
    assert "\n" not in sql and '"' not in sql
    return parse(wrangler(["--command", sql]))


def run_file(sql: str) -> None:
    """A write, from a file, so the reply's quotes and newlines need no escaping for the command line."""
    fd, path = tempfile.mkstemp(suffix=".sql", prefix="khv_journal_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(sql + "\n")
        wrangler(["--file", path])
    finally:
        os.unlink(path)


def when(ts) -> str:
    return datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if ts else "-"


def describe(row: dict, full: bool = False) -> str:
    flags = [k for k in ("hidden", "fixed") if row.get(k)] + (["email left"] if row.get("has_email") else [])
    who = row.get("nick") or "A player"
    head = (f"#{row['id']}  {when(row['posted'])}  {row['kind']}  {who}  "
            f"{row.get('device') or '-'} {row.get('version') or ''}".rstrip() + (f"  [{', '.join(flags)}]" if flags else ""))
    msg = row["message"] if full else (row["message"][:300] + (" ..." if len(row["message"]) > 300 else ""))
    out = [head, "  " + msg.replace("\n", "\n  ")]
    if row.get("reply"):
        out.append(f"  REPLY ({when(row.get('replied'))}): " + (row["reply"] if full else row["reply"][:200]).replace("\n", "\n  "))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    sh = sub.add_parser("show")
    sh.add_argument("id", type=int)
    rp = sub.add_parser("reply")
    rp.add_argument("id", type=int)
    src = rp.add_mutually_exclusive_group(required=True)
    src.add_argument("--file")
    src.add_argument("--text")
    rp.add_argument("--replace", action="store_true")
    rp.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if a.cmd == "list":
        where = "" if a.all else " WHERE hidden = 0 AND (reply IS NULL OR reply = '')"
        rows = query(f"SELECT {COLUMNS} FROM feedback{where} ORDER BY id DESC LIMIT 500;")
        print("\n\n".join(describe(r) for r in rows) if rows else "No posts" + ("" if a.all else " without a reply") + ".")
        return 0
    if a.cmd == "show":
        rows = query(f"SELECT {COLUMNS} FROM feedback WHERE id = {a.id};")
        print(describe(rows[0], full=True) if rows else f"No post #{a.id}.")
        return 0 if rows else 1

    raw = open(a.file, encoding="utf-8").read() if a.file else a.text
    text = clean_reply(raw)
    if not text:
        raise SystemExit("The reply is empty.")
    rows = query(f"SELECT {COLUMNS} FROM feedback WHERE id = {a.id};")
    if not rows:
        raise SystemExit(f"No post #{a.id}.")
    if rows[0].get("reply") and not a.replace:
        raise SystemExit(f"Post #{a.id} already has a reply (use --replace to change it):\n  {rows[0]['reply'][:300]}")
    sql = reply_sql(a.id, text, int(time.time()), a.replace)
    if a.dry_run:
        print(sql)
        return 0
    run_file(sql)
    after = query(f"SELECT {COLUMNS} FROM feedback WHERE id = {a.id};")
    if not after or after[0].get("reply") != text:
        raise SystemExit("The reply did not save (read back something else).")
    print("Saved. It shows under the post on https://khrecast.com/journal now.\n\n" + describe(after[0], full=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
