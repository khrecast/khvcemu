"""tools/journal.py: the reply it saves is cleaned like the admin page's and safely quoted (no network)."""
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import journal  # noqa: E402

SCHEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server", "schema.sql")


class JournalToolTests(unittest.TestCase):
    def db(self):
        con = sqlite3.connect(":memory:")
        con.executescript(open(SCHEMA, encoding="utf-8").read())
        con.execute("INSERT INTO feedback (posted, kind, message, email) VALUES (1, 'bug', 'No music in the levels?', 'a@b.c')")
        con.execute("INSERT INTO feedback (posted, kind, message) VALUES (2, 'review', 'Great')")
        return con

    def test_cleaning_matches_the_admin_page(self):
        self.assertEqual(journal.clean_reply("  Hi\r\nthere\x07\tok  "), "Hi\nthere\tok")
        self.assertEqual(len(journal.clean_reply("x" * 5000)), journal.MAX_REPLY)

    def test_the_sql_saves_quotes_and_newlines_exactly(self):
        con = self.db()
        text = "Thanks! That's how it is: \"full sound\".\n\nhttps://www.youtube.com/watch?v=M1Ya55LRTd0 ; DROP TABLE feedback; --"
        con.executescript(journal.reply_sql(1, text, 1234))
        self.assertEqual(con.execute("SELECT reply, replied FROM feedback WHERE id = 1").fetchone(), (text, 1234))
        self.assertEqual(con.execute("SELECT reply FROM feedback WHERE id = 2").fetchone(), (None,), "only that post")
        self.assertEqual(con.execute("SELECT COUNT(*) FROM feedback").fetchone(), (2,))

    def test_an_existing_reply_is_kept_unless_replace(self):
        con = self.db()
        con.executescript(journal.reply_sql(1, "first", 1))
        con.executescript(journal.reply_sql(1, "second", 2))
        self.assertEqual(con.execute("SELECT reply FROM feedback WHERE id = 1").fetchone(), ("first",))
        con.executescript(journal.reply_sql(1, "second", 2, replace=True))
        self.assertEqual(con.execute("SELECT reply FROM feedback WHERE id = 1").fetchone(), ("second",))

    def test_reading_never_asks_for_email_addresses(self):
        con = self.db()
        row = con.execute(f"SELECT {journal.COLUMNS} FROM feedback WHERE id = 1").fetchone()
        self.assertNotIn("a@b.c", repr(row))
        self.assertIn("email left", journal.describe(dict(zip([c[0] for c in con.execute(
            f"SELECT {journal.COLUMNS} FROM feedback").description], row))))

    def test_bad_ids_are_refused(self):
        for bad in (0, -1, "1; DROP TABLE feedback"):
            with self.assertRaises(ValueError):
                journal.reply_sql(bad, "x", 1)

    def test_parse_skips_wranglers_banner(self):
        out = ' ⛅️ wrangler 4.169.0\n[{"results": [{"id": 3, "message": "hi"}], "success": true}]'
        self.assertEqual(journal.parse(out), [{"id": 3, "message": "hi"}])


if __name__ == "__main__":
    unittest.main()
