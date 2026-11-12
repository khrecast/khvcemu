# Plan: Search and sharing upgrades for khrecast.com

Status: ready. Owner, 2026-11-11: D1 = A (www redirect Worker). D2 = A (the agent hand-edits the heads; add tests/test_site.py). D3 = A (Credits stays a section). D4 = B, in the owner's words: "This is the first publicly available kingdom hearts vcast emulator with sound. There are no additional qualifiers or hedges needed": metadata may make that claim, worded that way (first publicly available Kingdom Hearts V CAST emulator with sound), with no hedge; do not add "as far as we know" anywhere.
Item: "Modern SEO and sharing upgrades for the website, the same kind of pass that was done for bsbj.win" (feature request from the caller; no roadmap heading)
Project: khvcemu (this repository)
Project rules read: .claude/skills/khvcemu-workflow/SKILL.md, CLAUDE.local.md, .claude/skills/khvcemu-release/SKILL.md (section C), TODO.md, CHANGELOG.md (Unreleased), README.md (by search); reference only: ../blackjack-drill/web/CLAUDE.md ("Other files in site/", "Pages", "Adding a page", "Search and sharing"). There is no root CLAUDE.md in this project.
Written: 2026-11-10

Note on punctuation: the project's house style forbids em dashes (CLAUDE.local.md), so the list separators in this plan are " - ".

## Goal
After this, a search for the 2005 Verizon V CAST Kingdom Hearts game, its emulator or its lost Wonderland chapter finds one copy of each khrecast.com page, with a title and description written for those searches. A link shared on Discord, Reddit, X or Bluesky shows a 1200x630 picture, a title and a description. Visitors to a mistyped address get a proper 404 page with the site's menu, and the owner has a short list of steps for Search Console and Bing.

## Open decisions
### D1. How should www.khrecast.com and khrecast.com stop serving the same pages?
- A: A small redirect Worker for www, like bsbj.win's `www/` Worker: new `site-deploy/www/worker.js` and `site-deploy/www/wrangler.toml` (route `www.khrecast.com`, custom domain), which 301s to `https://khrecast.com` and keeps path and query; the www route leaves `site-deploy/wrangler.toml`. Consequence: the strongest signal (F6), kept in the repo with a test, but a second Worker to deploy, and a short gap while the custom domain moves between Workers.
- B: A Cloudflare dashboard redirect rule (www to root), set by the owner; no files change except removing nothing. Consequence: no code, but it lives only in the dashboard, and whether a zone redirect rule runs before a Worker bound to that custom domain is unverified (F12); the www route may need to be removed from `site-deploy/wrangler.toml` and the www DNS record kept proxied.
- C: No redirect: both hosts keep serving and every page carries `rel=canonical` to the apex (added in S3 under every option). Consequence: nothing to deploy beyond the site, but a weaker signal than a redirect (F6), and analytics and shared links stay split across two hosts.
Recommendation: A, because a redirect is the strongest canonical signal, it is the pattern already proven on bsbj.win, it is reviewable and testable in the repo, and `_redirects` cannot do host redirects (F9).

### D2. Hand-edited head blocks, or a generator script?
- A: Hand-edit the head of each of the seven pages (six plus the new 404) and write `sitemap.xml` by hand; add `tests/test_site.py`, a checker that CI runs, which fails when a page's canonical, sitemap entry, share image, h1 count, JSON-LD or disclaimer drift. Consequence: no build step, `file:///` previews and the deploy command stay as they are, and the user's own edits to `site/index.html` are never overwritten; the cost is that a title appears in three places per page (title, og:title, JSON-LD), which the checker keeps consistent.
- B: A generator (`site-deploy/site_meta.py`, or `tools/site_meta.py` as the caller suggested) holding a table of pages that rewrites a marked `<!-- meta -->...<!-- /meta -->` block in each page and writes `sitemap.xml`. Consequence: one source for metadata, but one more command to remember before each deploy, a rewritten block can clobber a hand edit the user made inside it, and a script under `tools/` makes the installers stale under the workflow's stale-state rule (skill section 3), so it would have to live in `site-deploy/` instead.
Recommendation: A, because there are only seven small pages, the site has no build step on purpose, the user edits these files by hand, and a CI checker gives the drift protection that bsbj.win's build checks give without adding a build.

### D3. Should Credits become its own page?
- A: Keep Credits as the `#credits` section of the home page (it already lists every credit with the "not affiliated" and removal wording, and the About section already carries the "As far as we know" hedge). Consequence: no new URL, no server change; the credits stay one search result with the home page.
- B: Move the section to a new `site/credits.html`. Consequence: one more indexable page ("Kingdom Hearts V CAST credits"), but the Main Menu, every footer's Credits and "See the full credits" links, `site.js`'s section counters (`sec:credits`), `server/worker.js` `SITE_EVENTS` (a `view:credits` count, its `server/test.js` bound, and a server deploy), and the "Credits" row of the skill's section 4 table all change.
Recommendation: A, because the section already holds everything the caller asked for, and B adds a server deploy and touches all six pages for little search value.

### D4. What may the new metadata say about "first"?
The two project rules disagree. `.claude/skills/khvcemu-workflow/SKILL.md` section 5: "'first playable on PC with full sound' is hedged 'as far as we know'". `CLAUDE.local.md` "After a compaction", item 2: "Hedging ('as far as we know') is not a rule: do not add it, and the user's own headline wording stands." Today the home page's meta description says "playable with full sound ... for the first time ever" with no hedge.
- A: New descriptions, og:descriptions and JSON-LD say what Re:Cast does ("with its music and sound effects") and make no "first" claim; on-page wording is untouched. Consequence: nothing to hedge, no conflict with either rule; the home page's current meta description loses "for the first time ever".
- B: Metadata repeats the on-page headline wording ("for the first time") unhedged. Consequence: follows CLAUDE.local.md; search snippets carry an unhedged claim the skill says to hedge.
- C: Metadata says "as far as we know, the first ...". Consequence: follows the skill; contradicts CLAUDE.local.md's "do not add it", and the hedge eats most of a 155-character description.
Recommendation: A, because it satisfies both rules and the caller's facts rule without changing any wording a visitor sees on the page.

## Decisions made
- Canonical URLs are the extensionless addresses Cloudflare serves with a 200 (`https://khrecast.com/`, `/download`, `/android`, `/leaderboard`, `/journal`, `/wonderland`), because `/download.html` is answered with a 307 to `/download` (F7) - the planner, from F7.
- Internal links keep their `.html` form, so `file:///` previews and headless Edge checks keep working; each costs one 307 hop on the live site - the planner (the option that changes less).
- `downloadUrl` in JSON-LD is `https://khrecast.com/download`, never an installer link, because installer links must never be in a tracked file - CLAUDE.local.md, "Never".
- No FAQPage JSON-LD: FAQ rich results are shown only for well-known government and health sites (F5), and the Help answers are mostly not phrased as questions - the planner.
- No VideoGame entity of its own; the original game appears only as a minimal `about` inside the SoftwareApplication, with facts README states (name, 2005, Verizon V CAST, BREW, Superscape) - the caller's "only facts from README".
- No aggregateRating or review is invented; the SoftwareApplication therefore will not earn a rich result (F4), which is accepted - the planner.
- Share images are rendered by the headless Edge already used for site screenshots, from one HTML template in `site-deploy/og/`, so nothing new is installed and nothing under `tools/` changes - the planner (PIL is not installed: skill section 7).
- The 404 page is not counted by the anonymous counters (no server change): `site.js` skips the hit for `data-page="notfound"` - the planner.
- No Content-Security-Policy in this pass: three pages run inline scripts and the journal can load Turnstile, so a CSP needs its own testing - the planner (listed under Scope, Out).
- The visually hidden `h1.vh` on the home page stays: the logo image right under it says the same words, so it is an honest, accessible heading, not hidden keyword text - the planner.
- `<html lang="en">` is already on all six pages; the 404 page gets it too - the code.
- The checker is a Python test in `tests/`, so CI runs it and the installers do not go stale - the planner (skill sections 3 and 6).

## Scope
In: per-page titles, descriptions, canonical, Open Graph and Twitter tags; one 1200x630 share image per page plus a default; JSON-LD (WebSite, Organization, SoftwareApplication on the home page; BreadcrumbList on the other pages); `robots.txt`; `sitemap.xml`; a `404.html` served with a 404 status; `_headers` for caching and basic security headers; heading, alt-text, image-size and footer-link fixes; a preconnect where a page fetches from scores.khrecast.com on load; the www decision (D1); a CI checker; README, CHANGELOG and TODO entries; the owner's submission steps.
Out: a Content-Security-Policy (TODO item, S12); converting the launcher PNGs to WebP (they are rewritten by `tools/launcher_screenshots.py`); a VideoObject for Pablo Gonzalez's clip (his material, shown with a takedown offer); FAQPage markup; a Credits page unless D3 says B; extensionless internal links; changing any on-page claim or the disclaimer wording.

## Facts
- F1. The fan wiki KHwiki titles the game "Kingdom Hearts (V CAST)" and lists other names: "Kingdom Hearts 3D" (the V CAST store's name), "Kingdom Hearts mobile" and "Disney's Kingdom Hearts 3D Mobile" (Verizon press releases); US release February 1, 2005; developed by Superscape; Square Enix not involved - https://khwiki.com/V_CAST - checked 2026-11-10 - secondary
- F2. Lost Media Wiki's article title: search shows "Kingdom Hearts V Cast (Lost Mobile Game; 2005)", while the site links "Kingdom_Hearts:_V_Cast_(partially_lost_mobile_game;_2005)" - https://lostmediawiki.com/Kingdom_Hearts_V_Cast_(Lost_Mobile_Game;_2005) - checked 2026-11-10 - unverified (both URLs answered 403 to the fetcher)
- F3. English Wikipedia has no article on this game (two searches found none; the caller expected one) - https://en.wikipedia.org - checked 2026-11-10 - unverified
- F4. Google's SoftwareApplication rich result requires `name`, `offers.price` (0 when free) and one of `aggregateRating` or `review`; `applicationCategory` and `operatingSystem` are recommended - https://developers.google.com/search/docs/appearance/structured-data/software-app - checked 2026-11-10 - verified
- F5. Since August 2023 Google shows FAQ rich results only for well-known, authoritative government and health sites - https://developers.google.com/search/blog/2023/08/howto-faq-changes - checked 2026-11-10 - secondary (search summary; page not opened)
- F6. Redirects and rel=canonical are both strong canonical signals; sitemap inclusion is weak; "use redirects to send traffic from the other URLs to your preferred URL" - https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls - checked 2026-11-10 - verified
- F7. Workers static assets, default `html_handling` (auto-trailing-slash): `/file.html` gets a 307 to `/file`; `/file` is served with 200 - https://developers.cloudflare.com/workers/static-assets/routing/advanced/html-handling/ - checked 2026-11-10 - verified
- F8. `not_found_handling = "404-page"` serves the nearest `404.html` with a 404 status - https://developers.cloudflare.com/workers/static-assets/routing/static-site-generation/ - checked 2026-11-10 - verified
- F9. `_redirects` in Workers static assets does not support domain-level redirects; the file is not served as an asset - https://developers.cloudflare.com/workers/static-assets/redirects/ - checked 2026-11-10 - verified
- F10. `_headers` overrides Cloudflare's static-asset headers (up to 100 rules, 2,000 characters a line), does not apply to responses a Worker generates, and the default is `Cache-Control: public, max-age=0, must-revalidate` with an ETag; whether it applies to 404 responses is not stated - https://developers.cloudflare.com/workers/static-assets/headers/ - checked 2026-11-10 - verified
- F11. Share images of at least 1200x630 (1.91:1) display best on high-resolution screens; 600x315 is the minimum for a large preview - https://webarchive.library.unt.edu/web/20150114112048mp_/https://developers.facebook.com/docs/sharing/best-practices - checked 2026-11-10 - secondary (archived 2015 Facebook docs)
- F12. A Cloudflare zone redirect rule for www runs before a Worker bound to www as a custom domain - not researched - unverified (matters only if D1 is B)

## Data and storage
No persisted data changes.

## Steps
### S1. Image sizes and dimensions - size S
Files: site/index.html (the three `#screens` figures: `island_castle.png`, `boot_sequence.png`, `wonderland_reroute.png`); site/wonderland.html (`wonderland_caterpillar.webp`, `wonderland_pond.webp`)
Change: Read each image's pixel size from its file header with the Python standard library (PNG IHDR, WebP VP8/VP8L/VP8X chunk; PIL is not installed) and add the missing `width` and `height` attributes, so the page no longer jumps as pictures load. Add `decoding="async"` to the lazy images. List every file in `site/assets/` over 300 KB in the step's report; do not convert or recompress any (launcher pictures are regenerated by `tools/launcher_screenshots.py`).
Verify: `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units` passes; headless Edge screenshot of index and wonderland at 1280 wide (skill section 7 command) shows the figures unchanged.
Depends on: none

### S2. Share images - size M
Files: site-deploy/og/card.html (new file); site/assets/og/home.png, download.png, android.png, leaderboard.png, journal.png, wonderland.png, default.png (new files)
Change: One 1200x630 HTML card in the site's colors and fonts, taking the page from its hash (`card.html#android`): the hard-pixel logo, the page's short title, one line of subtitle, and one existing picture (home: `island_castle.png`; download: `launcher_play.png`; android: `android_flip.webp`; leaderboard: the logo and crown; journal: the logo and hat; wonderland: `wonderland_caterpillar.webp`, a 2005 screenshot, never Pablo Gonzalez's stills; default: the logo alone). A comment at the top of the file gives the exact headless Edge command (`--window-size=1200,630 --screenshot=...`) used to render each one. Card text follows house style (US English, "V CAST", "Re:Cast", no em dashes) and makes no "first" claim (D4).
Verify: each PNG is exactly 1200x630 (read the IHDR) and under 300 KB; open each one and look at it; no personal path or player data in any picture.
Depends on: none

### S3. Head tags on the six pages - size M
Files: site/index.html, site/download.html, site/android.html, site/leaderboard.html, site/journal.html, site/wonderland.html (the `<head>` of each)
Change: In each head: `<title>` and meta description written for the searches in F1 (the V CAST name, "Kingdom Hearts mobile", 2005, emulator, Android, leaderboard, lost media, Wonderland), titles under 60 characters and descriptions under 155; `<link rel="canonical">` to the page's extensionless apex URL; `og:type` website, `og:site_name` "Kingdom Hearts Re:Cast", `og:title`, `og:description`, `og:url` (= canonical), `og:image` (absolute URL of the S2 image) with `og:image:width`, `og:image:height`, `og:image:alt`, `og:locale` en_US; `twitter:card` summary_large_image. Starting drafts: index "Kingdom Hearts Re:Cast: 2005 V CAST Mobile Game Emulator"; download "Download Kingdom Hearts Re:Cast (Windows, Mac, Linux, Android)"; android "Kingdom Hearts V CAST on Android | Re:Cast"; leaderboard "Kingdom Hearts V CAST Leaderboard | Re:Cast"; journal "Jiminy's Journal: Feedback | Kingdom Hearts Re:Cast"; wonderland "Find Wonderland: Kingdom Hearts V CAST Lost Chapter | Re:Cast". The existing descriptions of download, android, leaderboard, journal and wonderland already fit and stay unless a draft is clearly better; the leaderboard's keeps its "top 100" only while that number is in the skill's section 4 row. The home page's description changes per D4. Re-read each file first: the user edits these by hand.
- D2 = A: write the tags by hand in each file.
- D2 = B: write the tags into a `<!-- meta -->...<!-- /meta -->` block that S11's generator fills; the block's content is the same.
- D4 = A / B / C: the home description reads, respectively, without a "first" claim / with the on-page "for the first time" / with "as far as we know, the first".
Verify: `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units` passes (DisclaimerTests, ControlsTests); headless Edge screenshots of all six pages at 1280 wide look unchanged.
Depends on: S2, D2, D4

### S4. Headings, alt text, footers, preconnect - size M
Files: site/download.html, site/leaderboard.html, site/journal.html (the `h1.page-title`); site/android.html (`h3.big` "Play the game the way it was meant to be played"); site/leaderboard.html (footer); site/leaderboard.html, site/journal.html (head)
Change: Give the three picture-only h1s a text heading in the wonderland pattern: a `<span class="vh">` with a descriptive title ("Download Kingdom Hearts Re:Cast", "Kingdom Hearts V CAST leaderboard", "Jiminy's Journal") and `alt=""` on the decorative KHMenu-font picture inside, so the heading is read once. On android.html, make the heading after the h1 an `h2` if `site.css` styles it by class only (check for `h3.big` selectors first; if the tag is in a selector, add `h2.big` beside it). Bring the leaderboard footer in line with the other pages: the Credits, Source code, Report a problem and Contact links and the Thanks column, copying the disclaimer paragraph byte for byte. Add `<link rel="preconnect" href="https://scores.khrecast.com" crossorigin>` to leaderboard.html and journal.html, which fetch from it on load. Change no visible wording.
Verify: `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units` passes; headless Edge screenshots of download, leaderboard, journal and android at 1280 wide match the before pictures; exactly one `<h1` per page (`grep -c "<h1" site/*.html`).
Depends on: none

### S5. JSON-LD - size M
Files: site/index.html (head); site/download.html, site/android.html, site/leaderboard.html, site/journal.html, site/wonderland.html (head)
Change: One `<script type="application/ld+json">` per page. Home: an `@graph` with WebSite (name, url), Organization (name "Kingdom Hearts Re:Cast", url, logo `https://khrecast.com/assets/recast_icon.png`, email, sameAs the GitHub repo) and the SoftwareApplication below. Each other page: a BreadcrumbList (Home, then the page) and a WebPage with name and description equal to its title and meta description. Facts only from README and the download page; no sizes or file names (they belong to the "Installer names and sizes" row).
```
{"@type":"SoftwareApplication","name":"Kingdom Hearts Re:Cast","alternateName":"khvcemu",
 "applicationCategory":"GameApplication","operatingSystem":"Windows 10, Windows 11, macOS 10.15 or later, Linux, Android 7 or later",
 "offers":{"@type":"Offer","price":"0","priceCurrency":"USD"},"isAccessibleForFree":true,
 "license":"https://www.gnu.org/licenses/gpl-3.0.html","downloadUrl":"https://khrecast.com/download",
 "url":"https://khrecast.com/","image":"https://khrecast.com/assets/og/home.png","screenshot":[...existing screenshot URLs],
 "about":{"@type":"VideoGame","name":"Kingdom Hearts","alternateName":"Kingdom Hearts V CAST",
          "gamePlatform":"Verizon V CAST (Qualcomm BREW)","datePublished":"2005","creator":{"@type":"Organization","name":"Superscape"}}}
```
Descriptions follow D4.
Verify: each block parses (`python -c "import json,re,sys; ..."` over the six files, or S11's checker once written); paste each block into https://validator.schema.org (code snippet) with no errors; `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units` passes.
Depends on: S2, S3, D2, D4

### S6. robots.txt and sitemap.xml - size S
Files: site/robots.txt (new file); site/sitemap.xml (new file)
Change: `robots.txt`: `User-agent: *`, `Allow: /`, and `Sitemap: https://khrecast.com/sitemap.xml` (the leaderboard and journal APIs are on scores.khrecast.com, another host, so nothing here needs disallowing). `sitemap.xml`: the six canonical URLs from S3, each with `lastmod` set to the date its content last changed (today for pages S3 to S5 changed), no `priority` or `changefreq`; never the 404 page.
Verify: `python -c "import xml.dom.minidom,sys; xml.dom.minidom.parse('site/sitemap.xml')"` succeeds; every `<loc>` equals one page's canonical.
Depends on: S3

### S7. The 404 page - size M
Files: site/404.html (new file); site-deploy/wrangler.toml (`[assets]`); site/site.js (the anonymous counters)
Change: A 404 page in the site's layout: the same top note, header and nav as download.html, an h1 ("That page isn't here"), links to the home page, Download, Android and Find Wonderland, and the same footer with the disclaimer copied byte for byte; `<meta name="robots" content="noindex">`, `<html lang="en">`, `data-page="notfound"`, the default share image, no canonical. Every link and asset path is absolute (`/download`, `/assets/...`, `/site.css`, `/site.js`), because the page is served at any depth. In `wrangler.toml` add `not_found_handling = "404-page"` under `[assets]` (F8) and update the header comment. In `site.js`, return from the counters block before the `view:` hit when the page is `notfound`, since the server's `SITE_EVENTS` has no such name.
Verify: `node site-deploy/test.js` passes (Node 22.7+); `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units` passes; headless Edge screenshot of 404.html at 1280 wide; under `cd site-deploy && npx --prefix ../server wrangler dev --config wrangler.toml`, `curl -sI http://localhost:8787/nope` shows `404` and the page body.
Depends on: S2

### S8. Cloudflare _headers - size S
Files: site/_headers (new file)
Change: For `/*`: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `Strict-Transport-Security: max-age=31536000` (no includeSubDomains, no preload). For `/assets/*`: `Cache-Control: public, max-age=86400, stale-while-revalidate=604800` (file names are not fingerprinted and pictures are replaced in place, so never `immutable`). For `/assets/fonts/*`: `Cache-Control: public, max-age=2592000`. For `/links.js`, `/site.js`, `/site.css` and `/SHA256SUMS.txt`: leave Cloudflare's default (F10). A comment line says why each rule exists.
Verify: under `wrangler dev` as in S7, `curl -sI http://localhost:8787/assets/recast_icon.png` and `curl -sI http://localhost:8787/` show the new headers; the leaderboard and journal pages still load their data in headless Edge (screenshot).
Depends on: none

### S9. Credits - size M
Files: D3 = A: site/index.html (`#credits`, read only); D3 = B: site/credits.html (new file), all six pages' Main Menu and footer links, site/site.js (`sectionEls`), server/worker.js (`SITE_EVENTS`), server/test.js, site/sitemap.xml, docs/CREDITS.md
Change:
- D3 = A: no page change; confirm the About highlight's "As far as we know" sentence and the Credits section's "not affiliated" and removal wording are intact, and that S5's Organization carries no person's name.
- D3 = B: move the section to `credits.html` (h1 "Credits", BreadcrumbList, its own share image from S2's template), point every "Credits" link at it, drop `credits` from `sectionEls`, add `view:credits` to `SITE_EVENTS` and `server/test.js`, add it to the sitemap; the server change is live only after a server deploy (Release actions).
Verify: D3 = A: `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units` passes. D3 = B: that, plus `cd server && node test.js` passes, plus headless Edge screenshots of credits.html at 1280 wide.
Depends on: S2, S3, S5, S6, D3

### S10. One host: www - size M
Files: D1 = A: site-deploy/www/worker.js (new file), site-deploy/www/wrangler.toml (new file), site-deploy/www/test.js (new file), site-deploy/wrangler.toml (`routes`); D1 = B or C: site-deploy/wrangler.toml (comment only)
Change:
- D1 = A: a Worker that answers every request with a 301 to the same path and query on the host with a leading `www.` removed (no hardcoded domain, as bsbj.win's `www/worker.js`); its config names Worker `khrecast-site-www`, `workers_dev = false`, route `www.khrecast.com` as a custom domain; a node test checks path and query are kept and the status is 301; the www route leaves the site's `wrangler.toml`, whose comment gives both deploy commands and their order.
- D1 = B: remove the www route from the site's `wrangler.toml` only if the owner's dashboard rule needs it (F12), and document the rule in the comment.
- D1 = C: no change beyond a comment saying canonical tags handle www.
Verify: `node site-deploy/test.js` and, for A, `node site-deploy/www/test.js` pass.
Depends on: D1

### S11. The site checker - size M
Files: tests/test_site.py (new file); D2 = B also site-deploy/site_meta.py (new file)
Change: A `unittest` module (standard library only, Python 3.10-compatible) with a `PAGES` table (file, canonical URL) that checks, for every page in it: exactly one `<h1`; a `<title>` under 60 characters and a description under 160; a canonical equal to its table URL and to `og:url`; `og:image` naming a file in `site/assets/og/` that is 1200x630 (PNG IHDR); each JSON-LD block parses as JSON and names no installer link (no `mega.nz`, no `.exe`, `.zip` or `.run` URL); the disclaimer text from `khvcemu.launcher.DISCLAIMER` is in the footer; `sitemap.xml` lists exactly the table's URLs; `robots.txt` names the sitemap; `404.html` has `noindex` and no canonical. Add `tests.test_site` to the skill's test command only through "Docs to update".
- D2 = A: the checker is the only guard.
- D2 = B: also the generator, which fills each page's meta block and writes `sitemap.xml` from one table; the checker then also asserts the generator's output equals the files (it was run).
Verify: `SDL_AUDIODRIVER=dummy python -m unittest tests.test_units tests.test_site` passes; break one canonical on purpose, see the test fail, put it back.
Depends on: S3, S5, S6, S7, S9, D2

### S12. README, CHANGELOG and TODO - size S
Files: CHANGELOG.md ("Unreleased"); TODO.md; README.md (only if it names the site's addresses)
Change: CHANGELOG: one bullet in the user's terms ("The website is ready for search engines and link previews: page titles and descriptions, share pictures, a sitemap, a 404 page, and www now goes to khrecast.com", adjusted to the decisions). TODO: the owner steps from "Release actions" as unticked items (deploy, the www Worker or dashboard rule, Search Console, Bing, sitemap submission, the share-preview checks, the Wayback save already listed), plus "a Content-Security-Policy for the site" and "check the Lost Media Wiki link (F2)". README: `grep -n "khrecast.com" README.md`; change only lines that a D1 answer makes wrong. No change to the disclaimer anywhere.
Verify: `grep -n "Unreleased" CHANGELOG.md` shows the new bullet beneath it; no em dashes in the added lines (`grep -n "—" CHANGELOG.md TODO.md`).
Depends on: S1, S2, S3, S4, S5, S6, S7, S8, S9, S10, S11

## New tests
- tests/test_site.py - every page's h1 count, title and description lengths, canonical, og:url, share image size, JSON-LD parses and carries no installer link, disclaimer present, sitemap and robots match the page list, 404 is noindex - added in S11
- site-deploy/www/test.js - the www Worker 301s to the apex keeping path and query (D1 = A only) - added in S10

## Checklists triggered
- After EVERY change (tests, README, CHANGELOG, TODO, website in headless Edge, two reviewer passes, say what is undeployed) - .claude/skills/khvcemu-workflow/SKILL.md section 3 - covered in S12 and Manual checks
- Disclaimer wording (launcher DISCLAIMER = the website's notice and footer; DisclaimerTests) - skill section 4 - covered in S4, S7, S11 (copied byte for byte, never edited)
- Credits (docs/CREDITS.md, README Thanks, website Credits section) - skill section 4 - covered in S9
- Top 100 rows per world (`site/leaderboard.html` header text) - skill section 4 - covered in S3 (the description's "top 100" stays tied to that row)
- Installer names and sizes - skill section 4 - covered in S5 (JSON-LD carries none)
- Download links never in a tracked file - CLAUDE.local.md "Never" - covered in S5 and S11
- Stale-state rule (changes under `khvcemu/` or `tools/` make installers stale; `server/` changes are not live until deployed) - skill section 3 - covered in S2, S11 (nothing under `tools/`) and S9 (D3 = B server deploy)
- House style (US English, "V CAST", "Re:Cast", no em dashes) - CLAUDE.local.md item 2 - covered in S2, S3, S5, S12
- Commit and deploy rules - skill section 5, CLAUDE.local.md "Never" - listed under Release actions

## Manual checks
- Headless Edge screenshots of all six pages and 404.html at 1280x900 and at 390 wide (headless Edge cannot go under about 500 px: load each page in a 390 px iframe inside a scratch HTML file and screenshot that), compared with before pictures - after S4, S7, S9
- The six share images opened and looked at for legibility at small size, and for no personal paths - after S2
- JSON-LD of every page through https://validator.schema.org and Google's Rich Results Test in code mode, no errors (a "missing aggregateRating" warning for SoftwareApplication is expected, F4) - after S5
- Run the `khvcemu-style` agent on the new titles, descriptions, card text and 404 copy - after S7
- Run the `khvcemu-reviewer` agent twice on the whole change (skill section 3 item 7) - after S12
- After the owner deploys: `curl -sI https://khrecast.com/nope` is 404; `curl -sI https://www.khrecast.com/download?x=1` is a 301 to `https://khrecast.com/download?x=1` (D1 = A or B); `curl -sI https://khrecast.com/assets/recast_icon.png` shows the `_headers` values; each page's URL in the Facebook Sharing Debugger and opengraph.xyz shows its picture, title and description; the download buttons still work (links.js uploaded) - after the deploy

## Docs to update
- .claude/skills/khvcemu-workflow/SKILL.md - section 3 item 5: when a page's content changes, update its description and og tags, its `sitemap.xml` lastmod, and its share image if its title changes; section 4 table: new rows "Page titles and descriptions (title, og:title, og:description, JSON-LD, share image text)" and "The page list (sitemap.xml, canonical URLs, tests/test_site.py PAGES, server SITE_EVENTS)"; section 6: add `tests.test_site` to the test command; section 7: the share-image render command; section 9 "Live right now" still describes the password gate, which is off - through instruction-architect, then instruction-reviewer
- .claude/skills/khvcemu-release/SKILL.md - section C: the www Worker (D1 = A) or dashboard rule (D1 = B) and the deploy order, `not_found_handling`, and the post-deploy checks above - through instruction-architect, then instruction-reviewer
- CLAUDE.local.md - only if the answer to D4 changes the hedging rule, to remove the contradiction with the skill's section 5 - through instruction-architect, then instruction-reviewer

## Release actions (the user's call)
- Commit: never without asking; the user commits by hand
- Site deploy: `cd site-deploy && npx --prefix ../server wrangler deploy --config wrangler.toml` (keep `site/links.js` in place)
- D1 = A: deploy the www Worker from `site-deploy/www/` right after the site deploy that drops the www route
- D1 = B: create the www-to-root redirect rule in the Cloudflare dashboard
- D3 = B: `cd server && npx wrangler deploy` for the `view:credits` counter
- Google Search Console: add a Domain property for khrecast.com (DNS verification on Cloudflare), submit `https://khrecast.com/sitemap.xml`, request indexing of the home page
- Bing Webmaster Tools: import the site from Search Console, or add it and submit the sitemap
- Re-scrape the share previews (Facebook Sharing Debugger) once deployed; save the site in the Wayback Machine (already in TODO)

## Risks
- The search phrases rest on a fan wiki (F1, secondary) and no Wikipedia article was found (F3) - accepted; the phrases match the site's own wording
- The Lost Media Wiki link on the site may point at an old title (F2) - not investigated; a TODO line in S12
- Internal `.html` links each take a 307 hop on the live site (F7) - accepted; canonical and sitemap point at the final URLs
- Moving the www custom domain between Workers can leave www unanswered for a minute (D1 = A) - deploy the two right after each other
- A zone redirect rule may not run before a Worker bound to www (F12, unverified) - only with D1 = B; test with curl right after
- Whether `_headers` rules reach 404 responses is not documented (F10) - accepted; the 404 page sets noindex in its own head
- Cloudflare's dashboard can prepend its own managed robots.txt or AI-crawler rules - not investigated; the owner checks the live `/robots.txt` after deploy
- HSTS commits the apex to HTTPS for a year - accepted; the site is HTTPS only already
- `recast_icon.png` may be smaller than the logo size search engines prefer - not investigated; S1 reports its size
- Share images reuse game screenshots owned by the rights holders - accepted; the same pictures are already on the pages under the disclaimer
- The user edits site files by hand, sometimes while work is in progress - re-read each file before editing, and grep that edits survived (CLAUDE.local.md)
- New copy may slip into British spelling or em dashes - the `khvcemu-style` pass in Manual checks

## Size
12 steps: 4 S, 8 M, 0 L. Biggest uncertainty: how the www custom domain moves between Workers (D1), which no local check can show.
