"""The website's search and sharing tags (site/*.html, sitemap.xml, robots.txt, the share pictures).

The page heads are written by hand, so this keeps them consistent: one canonical address per page, matching the
sitemap; a title and description short enough for search results, repeated exactly in og:title, og:description
and the JSON-LD; a 1200x630 share picture that exists; no installer link in the JSON-LD; the disclaimer in every
footer. When a page is added, add it to PAGES, sitemap.xml and its head tags (see the existing pages).
"""
import html
import json
import os
import re
import struct
import unittest
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
BASE = "https://khrecast.com"

# every indexable page: file in site/, canonical address (the extensionless one Cloudflare serves with a 200)
PAGES = {
    "index.html": BASE + "/",
    "download.html": BASE + "/download",
    "android.html": BASE + "/android",
    "leaderboard.html": BASE + "/leaderboard",
    "journal.html": BASE + "/journal",
    "wonderland.html": BASE + "/wonderland",
}
NOT_FOUND = "404.html"       # served for unknown addresses; never indexed, never in the sitemap

INSTALLER = re.compile(r"mega\.nz|https?://[^\s\"']+\.(?:exe|zip|run)(?:[?#\"']|$)", re.I)


class Head(HTMLParser):
    """Collects <title>, <meta>, <link>, JSON-LD blocks and the footer's text of one page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.meta, self.links, self.jsonld, self.h1 = None, {}, {}, [], 0
        self.footer, self._in, self._buf, self._footer_depth = "", None, [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in, self._buf = "title", []
        elif tag == "meta":
            key = a.get("property") or a.get("name")
            if key:
                self.meta.setdefault(key, a.get("content"))
        elif tag == "link" and a.get("rel"):
            self.links.setdefault(a["rel"], a.get("href"))
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in, self._buf = "jsonld", []
        elif tag == "h1":
            self.h1 += 1
        if tag == "footer":
            self._footer_depth += 1

    def handle_endtag(self, tag):
        if tag == "title" and self._in == "title":
            self.title, self._in = "".join(self._buf), None
        elif tag == "script" and self._in == "jsonld":
            self.jsonld.append("".join(self._buf))
            self._in = None
        elif tag == "footer":
            self._footer_depth -= 1

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)
        if self._footer_depth:
            self.footer += data


def read(name):
    with open(os.path.join(SITE, name), encoding="utf-8") as f:
        return f.read()


def parse(name):
    p = Head()
    p.feed(read(name))
    return p


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def squash(text):
    return " ".join(text.split())


class PageHeadTests(unittest.TestCase):
    def test_every_html_page_is_listed(self):
        on_disk = {n for n in os.listdir(SITE) if n.endswith(".html")}
        self.assertEqual(on_disk, set(PAGES) | {NOT_FOUND},
                         "a page was added or removed: update PAGES here, sitemap.xml and the page's head tags")

    def test_one_h1_per_page(self):
        for name in list(PAGES) + [NOT_FOUND]:
            with self.subTest(name):
                self.assertEqual(parse(name).h1, 1)

    def test_title_and_description_fit_search_results(self):
        for name in PAGES:
            with self.subTest(name):
                p = parse(name)
                # under 80: Google shows about 60 characters; the owner chose a longer home title that is cut off there
                # ("... with sound on Android & PC | Re:Cast"), with the words that matter first
                self.assertTrue(p.title and len(p.title) < 80, p.title)
                desc = p.meta.get("description")
                self.assertTrue(desc and len(desc) < 160, desc)

    def test_canonical_and_og_url_match_the_table(self):
        for name, url in PAGES.items():
            with self.subTest(name):
                p = parse(name)
                self.assertEqual(p.links.get("canonical"), url)
                self.assertEqual(p.meta.get("og:url"), url)

    def test_og_and_twitter_tags_repeat_the_title_and_description(self):
        for name in PAGES:
            with self.subTest(name):
                p = parse(name)
                self.assertEqual(p.meta.get("og:title"), p.title)
                self.assertEqual(p.meta.get("og:description"), p.meta.get("description"))
                self.assertEqual(p.meta.get("og:type"), "website")
                self.assertEqual(p.meta.get("og:site_name"), "Kingdom Hearts Re:Cast")
                self.assertEqual(p.meta.get("og:locale"), "en_US")
                self.assertEqual(p.meta.get("twitter:card"), "summary_large_image")
                self.assertTrue(p.meta.get("og:image:alt"))

    def test_share_picture_exists_and_is_1200x630(self):
        for name in list(PAGES) + [NOT_FOUND]:
            with self.subTest(name):
                p = parse(name)
                image = p.meta.get("og:image") or ""
                self.assertTrue(image.startswith(BASE + "/assets/og/"), image)
                path = os.path.join(SITE, *image[len(BASE) + 1:].split("/"))
                self.assertTrue(os.path.isfile(path), path)
                self.assertEqual(png_size(path), (1200, 630), path)
                self.assertEqual((p.meta.get("og:image:width"), p.meta.get("og:image:height")), ("1200", "630"))

    def test_json_ld_parses_matches_the_head_and_has_no_installer_link(self):
        for name, url in PAGES.items():
            with self.subTest(name):
                p = parse(name)
                self.assertEqual(len(p.jsonld), 1)
                raw = p.jsonld[0]
                self.assertIsNone(INSTALLER.search(raw), "installer links live only in the untracked site/links.js")
                graph = json.loads(raw)["@graph"]
                types = {node["@type"]: node for node in graph}
                if name == "index.html":
                    app = types["SoftwareApplication"]
                    self.assertEqual(app["description"], p.meta["description"])
                    self.assertEqual(app["downloadUrl"], BASE + "/download")
                    self.assertEqual(app["image"], p.meta["og:image"])
                    self.assertIn("WebSite", types)
                    self.assertIn("Organization", types)
                else:
                    page = types["WebPage"]
                    self.assertEqual(page["name"], p.title)
                    self.assertEqual(page["description"], p.meta["description"])
                    self.assertEqual(page["url"], url)
                    crumbs = types["BreadcrumbList"]["itemListElement"]
                    self.assertEqual([c["item"] for c in crumbs], [BASE + "/", url])

    def test_every_footer_carries_the_disclaimer(self):
        from khvcemu.launcher import DISCLAIMER
        for name in list(PAGES) + [NOT_FOUND]:
            with self.subTest(name):
                self.assertIn(DISCLAIMER, squash(parse(name).footer))


class SitemapTests(unittest.TestCase):
    def test_sitemap_lists_exactly_the_canonical_addresses(self):
        text = read("sitemap.xml")
        locs = [html.unescape(x) for x in re.findall(r"<loc>([^<]*)</loc>", text)]
        self.assertEqual(sorted(locs), sorted(PAGES.values()))
        self.assertEqual(len(re.findall(r"<lastmod>\d{4}-\d{2}-\d{2}</lastmod>", text)), len(locs))
        import xml.dom.minidom
        xml.dom.minidom.parseString(text.encode("utf-8"))

    def test_robots_allows_crawling_and_names_the_sitemap(self):
        text = read("robots.txt")
        self.assertIn("Sitemap: " + BASE + "/sitemap.xml", text)
        self.assertNotRegex(text, r"(?m)^Disallow:\s*/\s*$")

    def test_404_page_is_noindex_without_canonical(self):
        p = parse(NOT_FOUND)
        self.assertIn("noindex", p.meta.get("robots") or "")
        self.assertNotIn("canonical", p.links)
        text = read(NOT_FOUND)
        self.assertIn('data-page="notfound"', text)
        for ref in re.findall(r'(?:href|src)="([^"]*)"', text):     # served at any depth: no relative paths
            self.assertTrue(ref.startswith(("/", "https://", "mailto:", "#")), ref)


if __name__ == "__main__":
    unittest.main()
