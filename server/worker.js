// Shared leaderboard for Kingdom Hearts Re:Cast (khvcemu), on Cloudflare Workers + D1.
//
// It answers the two requests the 2005 game makes of its (long dead) ranking
// server, which khvcemu forwards here:
//
//   GET /disney/rank.php?uid=&aid=KH&lid=island&s=1500&t=55&u1=1&u2=
//   GET /disney/rankex.php?uid=&aid=KH&lid=island,agrabah&s=1500,700&t=12&u1=1
//
// and replies in the pipe-delimited format the game's parser expects:
//
//   *r|ok|anon~|island~3        field 0 is a tag, 1 a status, 2 the player id,
//                              then one "<level>~<rank>" entry per level
//
// Nothing here identifies anybody. No player id is issued or stored: the game
// needs field 2 to exist, so every client is told it is "anon" and sends that
// back. A row is (level, score, seconds, the Munny, EXP and level the score was made of, and the
// kind of device and Re:Cast version it came from) and nothing else, so a rank is simply "where
// this score falls among all scores posted for that level".
//
// The only IP-derived values are salted hashes used to rate-limit posts: for scores kept a day
// (an IPv6 sender by its /56 network), for the feedback board (feedback.js) kept an hour, then
// deleted. See server/README.md.

import { handleFeedback } from "./feedback.js";

const WORLDS = ["training", "island", "wonderland", "agrabah", "castle"];
// Score is Munny + 100 x EXP. A full human playthrough in the emulator scored 939 (Island),
// 24,005 (Agrabah) and 51,282 (Castle). The limit is a million on purpose, for now: waves of
// enemies can be farmed for EXP, so honest-looking scores can run far past a normal clear, and
// the first weeks will show where the real top is. Anything above it is rejected, and /top
// ignores it too, so lowering this later also hides old junk (see server/README.md). It stops
// trolling, not careful cheating: scores come from the player's own computer and cannot be
// verified.
export const MAX_SCORE = 1_000_000;
const TOP_N = 100;                                    // rows per world on the public board
const MAX_LEVEL = 99;                                 // the game's own level, read from its Summary screen
const TOP_WORLDS = ["island", "agrabah", "castle"];   // the Obstacle Course has no score, and Wonderland is lost
const MAX_SECONDS = 24 * 60 * 60; // a world taking over a day is not a real run
// The emulator measures how long the world took and sends it as `pt` (seconds); the game's
// own `t` is a running clock and is ignored. A run shorter than the minimum, or without a
// time, is answered normally and not stored, like the other refusals, so the player sees no
// error. Per world: about a quarter of a careful first clear (measured on 2026-10-05: Obstacle
// Course 2:45, Island 26:30, Agrabah 54:00, Castle 42:30), so a fast or practised run still
// counts but a state-skipping or scripted one does not. Wonderland is the Island run sent again.
export const MIN_SECONDS = { training: 60, island: 360, wonderland: 360, agrabah: 600, castle: 480 };
// One score per address every ten minutes. A world takes far longer than that to play, so a
// real player never meets this; it only blunts someone posting scores in a loop. A second
// post inside the window is NOT an error: the game is told the rank the score would have had
// and the score is simply not stored, so nobody can tell it was dropped.
const COOLDOWN = 600;
// Older clients: going back to an earlier save state at a Summary screen makes the emulator post again with the time of the run
// it already posted (the last clear time it measured), so a second score for the same world with
// exactly the same time, to the second, within a week, is that replay and is not stored. Two real
// runs matching to the second inside a week are rare enough to accept losing one.
// Only posts without a Re:Cast version (vr, sent since 0.2.0) can be replays, so only they are checked, and only
// against scores stored without one: no score, planted or by chance, can block a newer client.
export const REPLAY_WINDOW = 7 * 24 * 60 * 60;
// At most this many scores are stored per day, all worlds together: the last resort behind each
// address's daily cap below (a flood needs 50 addresses a day to reach it). Far above what real
// players post; past it a post is answered as usual and not stored.
export const MAX_SCORES_PER_DAY = 1_000;
// At most this many scores from one address (an IPv6 /56) a day; its salted hash is kept a day to count them.
export const MAX_SCORES_PER_ADDRESS_DAY = 20;
// The kind of device a score came from (`pl`) and the Re:Cast version (`vr`), sent by newer
// clients. The board shows the kind of device with each score; the version is kept, not shown.
export const DEVICES = new Set(["windows", "mac", "linux", "android", "other"]);

const OK = (body) => new Response(body, {
  status: 200,
  headers: { "content-type": "text/plain; charset=iso-8859-1", "cache-control": "no-store" },
});

/** The game stores field 2 up to the first "~" and sends it back as uid; it is
 *  the same constant for everyone, because there are no accounts here. */
export function reply(entries) {
  return entries.length ? `*r|ok|anon~|${entries.join("|")}` : "*r|ok|anon~";
}

/** A level name the game could actually have sent. Anything else is junk. */
export function validLevel(lid) {
  return WORLDS.includes(String(lid || "").toLowerCase()) ? String(lid).toLowerCase() : null;
}

export function validScore(s) {
  const n = Number(s);
  return Number.isInteger(n) && n >= 0 && n <= MAX_SCORE ? n : null;
}

/** The measured play time in seconds, or null if it is missing or outside what a real run takes. */
export function validPlayTime(raw, lid) {
  if (raw === null || raw === undefined || raw === "") return null;
  const n = Number(raw);
  return Number.isInteger(n) && n >= (MIN_SECONDS[lid] ?? 0) && n <= MAX_SECONDS ? n : null;
}

/**
 * The Munny, EXP and level behind a score, sent by newer clients as `mn`, `ex` and `lv` (read
 * from the game's Summary screen). The game's score is Munny + 100 x EXP, so numbers that do
 * not add up to the score are not a real run.
 *   null      nothing was sent (an older client): the score is accepted without them
 *   false     they were sent but are wrong: refused like any other bad post
 *   {munny, exp, level}
 */
export function validStats(q, score) {
  const mn = q.get("mn"), ex = q.get("ex"), lv = q.get("lv");
  const sent = (v) => v !== null && v !== undefined && v !== "";
  if (!sent(mn) && !sent(ex)) return null;
  const munny = Number(mn), exp = Number(ex);
  if (!sent(mn) || !sent(ex) || !Number.isInteger(munny) || !Number.isInteger(exp)) return false;
  if (munny < 0 || exp < 0 || munny + 100 * exp !== score) return false;
  let level = null;
  if (sent(lv)) {
    level = Number(lv);
    if (!Number.isInteger(level) || level < 0 || level > MAX_LEVEL) return false;
  }
  return { munny, exp, level };
}

// The columns for those numbers were added later (server/migrate_001_stats.sql), and the device
// columns later still (migrate_003). Until the database has them the worker carries on without, so
// deploying it and migrating the database can be done in either order. Once seen a column is
// remembered for that database (columns never go away); until then it is checked again on each request.
const seenColumns = new WeakMap();
async function hasColumn(db, name) {
  if (seenColumns.get(db)?.has(name)) return true;
  const info = await db.prepare("PRAGMA table_info(scores)").all();
  const names = new Set((info.results || []).map((c) => c.name));
  if (names.size) seenColumns.set(db, names);
  return names.has(name);
}
const hasStatsColumns = (db) => hasColumn(db, "munny");

/** The kind of device and version a score came from, or nulls when not sent or not believable. */
export function validDevice(q) {
  const pl = String(q.get("pl") || "").toLowerCase();
  const vr = String(q.get("vr") || "");
  return { device: DEVICES.has(pl) ? pl : null, version: /^\d{1,3}(\.\d{1,4}){1,3}$/.test(vr) ? vr : null };
}

/** Equal scores are ordered by the faster time. Without a time (the game's Score screen only
 *  knows the score) a tie is not split, so ties share a place, as the local table does. */
async function rankOf(db, lid, score, secs = null) {
  const row = secs === null
    ? await db.prepare("SELECT COUNT(*) AS n FROM scores WHERE lid = ? AND score > ?").bind(lid, score).first()
    : await db.prepare(
        "SELECT COUNT(*) AS n FROM scores WHERE lid = ? AND (score > ? OR (score = ? AND secs IS NOT NULL AND secs < ?))")
        .bind(lid, score, score, secs).first();
  return (row?.n ?? 0) + 1;
}

async function hasScores(db, lid) {
  const row = await db.prepare("SELECT 1 FROM scores WHERE lid = ? LIMIT 1").bind(lid).first();
  return !!row;
}

const PREFIX = 56;

/** The part of an address that counts as one sender. An IPv4 address (or anything that is not a
 *  clear IPv6 address) is returned unchanged. A home is given a /56 and each phone a /64 inside its
 *  carrier's block (RIPE-690), so one IPv6 sender is a /56: the first PREFIX bits, as "xxxx:xxxx:xxxx:xx00::/56".
 *  Exported so feedback.js can use it later (deep review m11). */
export function addressPrefix(ip) {
  if (!ip.includes(":")) return ip;
  let text = ip.split("%")[0];
  let tail = [];
  const dotted = text.match(/^(.*:)(\d{1,3}(?:\.\d{1,3}){3})$/);
  if (dotted) {
    const parts = dotted[2].split(".").map(Number);
    if (parts.some((p) => p > 255)) return ip;
    text = dotted[1] + ((parts[0] << 8) | parts[1]).toString(16) + ":" + ((parts[2] << 8) | parts[3]).toString(16);
    if (/^::ffff:/i.test(dotted[1]) && dotted[1].length === 7) return dotted[2];
  }
  const halves = text.split("::");
  if (halves.length > 2) return ip;
  const head = halves[0] === "" ? [] : halves[0].split(":");
  tail = halves.length === 2 && halves[1] !== "" ? halves[1].split(":") : [];
  let groups;
  if (halves.length === 2) {
    const fill = 8 - head.length - tail.length;
    if (fill < 1) return ip;
    groups = [...head, ...Array(fill).fill("0"), ...tail];
  } else {
    groups = head;
  }
  if (groups.length !== 8 || !groups.every((g) => /^[0-9a-f]{1,4}$/i.test(g))) return ip;
  const out = [];
  for (let i = 0; i < 4; i++) {
    let v = parseInt(groups[i], 16);
    const keep = Math.max(0, Math.min(16, PREFIX - 16 * i));
    v = keep === 16 ? v : (v >> (16 - keep)) << (16 - keep);
    out.push(v.toString(16).padStart(4, "0"));
  }
  return `${out.join(":")}::/${PREFIX}`;
}

/** A salted, truncated hash of the address, so posts can be rate-limited without
 *  keeping anything that identifies a visitor. */
async function ipKey(ip, salt) {
  const data = new TextEncoder().encode(`${salt}:${addressPrefix(ip)}`);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(digest).slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** True if this address already had a score accepted in the last ten minutes, or
 *  MAX_SCORES_PER_ADDRESS_DAY in the last day. Only accepted posts start the clock, so repeating
 *  does not extend the wait. The check and the insert are one statement, so two posts sent at once
 *  cannot both pass. */
async function inCooldown(db, ip, salt, now) {
  const key = await ipKey(ip, salt);
  await db.prepare("DELETE FROM recent WHERE seen <= ?").bind(now - 86400).run();
  const r = await db.prepare("INSERT INTO recent (k, seen) SELECT ?, ? WHERE NOT EXISTS (SELECT 1 FROM recent WHERE k = ? AND seen > ?)"
    + " AND (SELECT COUNT(*) FROM recent WHERE k = ? AND seen > ?) < ?")
    .bind(key, now, key, now - COOLDOWN, key, now - 86400, MAX_SCORES_PER_ADDRESS_DAY).run();
  return !(r?.meta?.changes ?? r?.changes ?? 0);   // nothing inserted: still waiting (and if the database says nothing, assume so)
}

async function handleRank(db, q, ip, salt, now) {
  const outcome = await storeRank(db, q, ip, salt, now);
  await countPost(db, outcome, validDevice(q).device, now);
  const lid = validLevel(q.get("lid"));
  if (outcome === "invalid") return OK("*r|invalidentry");
  // Every refusal is answered like a success: the rank the score would have had, and nothing
  // stored, so nobody can tell what was dropped or why.
  return OK(reply([`${lid}~${await rankOf(db, lid, validScore(q.get("s")), validPlayTime(q.get("pt"), lid))}`]));
}

/** Stores a posted score if it passes every check, and says what happened: "ok", or the reason it
 *  was not stored (one of POST_OUTCOMES). */
async function storeRank(db, q, ip, salt, now) {
  const lid = validLevel(q.get("lid"));
  const score = validScore(q.get("s"));
  if (!lid || score === null) return "invalid";
  const secs = validPlayTime(q.get("pt"), lid);
  const stats = validStats(q, score);

  if (secs === null) return q.get("pt") ? "short" : "notime";   // too short (or over a day) to be a run, or no time sent
  if (stats === false) return "stats";                          // Munny and EXP that do not make the score
  // The same score with the same time is stored once; a different time is a different run.
  const dup = await db.prepare("SELECT 1 FROM scores WHERE lid = ? AND score = ? AND secs = ? LIMIT 1")
    .bind(lid, score, secs).first();
  if (dup) return "dup";
  if (validDevice(q).version === null) {
    // the same world and the same time within a week: an older client replaying a run already posted after going back to an earlier save state
    const replay = await db.prepare("SELECT 1 FROM scores WHERE lid = ? AND secs = ? AND posted > ?"
      + ((await hasColumn(db, "version")) ? " AND version IS NULL" : "") + " LIMIT 1")
      .bind(lid, secs, now - REPLAY_WINDOW).first();
    if (replay) return "replay";
  }
  const today = await db.prepare("SELECT COUNT(*) AS n FROM scores WHERE posted > ?").bind(now - 86400).first();
  if ((today?.n ?? 0) >= MAX_SCORES_PER_DAY) return "daycap";
  if (await inCooldown(db, ip, salt, now)) return "cooldown";   // one score per address per ten minutes, MAX_SCORES_PER_ADDRESS_DAY a day

  const aid = String(q.get("aid") || "KH").slice(0, 8);
  const { device, version } = validDevice(q);
  if (await hasColumn(db, "device")) {
    await db.prepare("INSERT INTO scores (posted, aid, lid, score, secs, munny, exp, level, device, version) "
      + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
      .bind(now, aid, lid, score, secs, stats?.munny ?? null, stats?.exp ?? null, stats?.level ?? null, device, version).run();
  } else if (await hasStatsColumns(db)) {
    await db.prepare("INSERT INTO scores (posted, aid, lid, score, secs, munny, exp, level) VALUES (?, ?, ?, ?, ?, ?, ?, ?)")
      .bind(now, aid, lid, score, secs, stats?.munny ?? null, stats?.exp ?? null, stats?.level ?? null).run();
  } else {
    await db.prepare("INSERT INTO scores (posted, aid, lid, score, secs) VALUES (?, ?, ?, ?, ?)")
      .bind(now, aid, lid, score, secs).run();
  }
  return "ok";
}

// Anonymous counts of the scores the game sends, so a quiet board can be told apart from scores being
// refused: since every refusal looks like a success to the player, nothing else shows it. Per UTC day,
// in the website's site_stats table: one count per outcome (`post:ok`, `post:short`...) and one per kind
// of device the post said it came from (`postdev:android`..., `postdev:none` for older clients). Nothing
// about the post or the poster is kept: not the address, the score or the time. Each name stops at a
// daily ceiling, so a script posting in a loop cannot run up the database's daily write allowance.
export const POST_OUTCOMES = ["ok", "invalid", "notime", "short", "stats", "dup", "replay", "daycap", "cooldown"];
export const POST_COUNT_CEILING = 500;

async function countPost(db, outcome, device, now) {
  try {
    const day = new Date(now * 1000).toISOString().slice(0, 10);
    const r = await db.prepare(COUNT_UP + " WHERE n < ?").bind(day, `post:${outcome}`, POST_COUNT_CEILING).run();
    if (r?.meta?.changes ?? r?.changes ?? 0) {                 // the device tally stops with the outcome's ceiling
      await db.prepare(COUNT_UP + " WHERE n < ?").bind(day, `postdev:${device || "none"}`, POST_COUNT_CEILING).run();
    }
  } catch (err) {
    console.error("post count error:", err && err.message);   // never let counting hurt a score
  }
}

/** "Update" on the HIGH SCORES screen: the game sends its own table as parallel
 *  comma-separated lists and wants a rank for each level that has any scores. */
async function handleRankex(db, q) {
  const levels = String(q.get("lid") || "").split(",");
  const scores = String(q.get("s") || "").split(",");
  const entries = [];
  for (let i = 0; i < levels.length && i < scores.length; i++) {
    const lid = validLevel(levels[i]);
    const score = validScore(scores[i]);
    if (lid && score !== null && await hasScores(db, lid)) {
      entries.push(`${lid}~${await rankOf(db, lid, score)}`);
    }
  }
  return OK(reply(entries));
}

/** The public board: the best scores per world (up to 100, or `?n=`) with their play times, the
 *  Munny, EXP and level they were made of, when they were posted and the kind of device (null for
 *  scores from older clients), and how many were posted. No address, no version, nothing that says
 *  who. Cached for a minute so a busy page costs nothing. */
async function handleTop(db, now, q = new URLSearchParams()) {
  const asked = Number(q.get("n"));
  const limit = Number.isInteger(asked) && asked >= 1 ? Math.min(asked, TOP_N) : TOP_N;
  let columns = "score, secs, posted";
  if (await hasStatsColumns(db)) columns += ", munny, exp, level";
  if (await hasColumn(db, "device")) columns += ", device";
  const worlds = {};
  for (const lid of TOP_WORLDS) {
    const rows = await db.prepare(
      `SELECT ${columns} FROM scores WHERE lid = ? AND score <= ? ORDER BY score DESC, secs IS NULL, secs ASC LIMIT ?`)
      .bind(lid, MAX_SCORE, limit).all();
    const count = await db.prepare("SELECT COUNT(*) AS n FROM scores WHERE lid = ? AND score <= ?")
      .bind(lid, MAX_SCORE).first();
    worlds[lid] = {
      scores: (rows.results || []).map((r) => ({
        score: r.score, secs: r.secs ?? null, munny: r.munny ?? null, exp: r.exp ?? null, level: r.level ?? null,
        posted: r.posted ?? null, device: r.device ?? null,
      })),
      total: count?.n ?? 0,
    };
  }
  return new Response(JSON.stringify({ updated: now, max: MAX_SCORE, minSeconds: MIN_SECONDS, worlds }), {
    status: 200,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "access-control-allow-origin": "*",
      "cache-control": "public, max-age=60",
    },
  });
}

// Anonymous website counters. The pages (site/site.js) ask `GET /hit?e=<name>` when one is opened, when a
// section of the home page is scrolled to, or a button is clicked; the worker adds one to today's
// count for that name. Only the names below count (anything else is ignored), so nobody can fill the
// table (the score counts, post: and postdev:, are written by countPost above, never through /hit). Nothing about the visitor is stored: no address, no cookie, no browser string. A browser that
// sends Do Not Track never asks. Read the totals with tools/site_stats.py (or its dashboard button).
//
// For each opening of the main page the worker also adds one to a few SEPARATE tallies (kept apart and never
// stored per visit, though on a very quiet day, a visit or two, the counts could still be matched up by eye): the hour of day, the country (Cloudflare's coarse location
// of the connection; the address itself is neither read nor kept), the kind of computer the page says it
// is (a short fixed list) and where the visitor came from (a short fixed list of sites, domain only).
// Each name has a daily ceiling. They bound the database writes the counters can cause (about 67,000 a
// day at most, against the free plan's daily allowance, which the scores and their counts, at most about
// 7,500 a day, share), so someone calling the
// address in a loop cannot use them up and stop scores being saved: past a ceiling a call changes nothing.
export const SITE_EVENTS = {
  "view:home": 8000, "view:leaderboard": 1500, "view:download": 1500, "view:journal": 1500, "view:wonderland": 1500, "view:android": 1500,
  "dl:win64": 600, "dl:win32": 600, "dl:macArm": 600, "dl:macIntel": 600, "dl:linux64": 600, "dl:linuxArm": 600,
  "dl:android": 600, "dl:androidX64": 600,
  "dl:sums": 600, "click:repo": 600, "click:issues": 600, "click:soundtrack": 600, "click:email": 600, "click:feedback": 600,
  "sec:about": 1000, "sec:features": 1000, "sec:screens": 1000, "sec:launcher": 1000, "sec:composer": 1000,
  "sec:download": 1000, "sec:help": 1000, "sec:wonderland": 1000, "sec:credits": 1000, "sec:android": 1000, "sec:feedback": 1000,
};
export const SITE_OS = new Set(["windows", "mac", "linux", "android", "ios", "chromeos", "other"]);
export const SITE_REFS = new Set(["direct", "reddit", "google", "bing", "duckduckgo", "youtube", "x", "bluesky", "facebook",
  "discord", "khinsider", "kh13", "khwiki", "lostmedia", "archive", "github", "hackernews", "other"]);
const SITE_HOSTS = new Set(["khrecast.com", "www.khrecast.com"]);
const COUNT_UP = "INSERT INTO site_stats (day, name, n) VALUES (?, ?, 1) ON CONFLICT (day, name) DO UPDATE SET n = n + 1";

export async function handleHit(db, params, request, now) {
  const done = new Response(null, { status: 204, headers: { "cache-control": "no-store" } });
  const name = params.get("e") || "";
  // a count only for the real thing: a GET (not a HEAD probe), a known name, and, when the browser says
  // which page it came from, one of ours
  if (request.method !== "GET" || !Object.hasOwn(SITE_EVENTS, name)) return done;
  const from = request.headers.get("referer");
  if (from) {
    try { if (!SITE_HOSTS.has(new URL(from).hostname)) return done; } catch { return done; }
  }
  try {
    const when = new Date(now * 1000);
    const day = when.toISOString().slice(0, 10);
    const r = await db.prepare(COUNT_UP + " WHERE n < ?").bind(day, name, SITE_EVENTS[name]).run();
    const changed = r?.meta?.changes ?? r?.changes ?? 0;       // 0: at its ceiling for today (and if the database says nothing, assume so: never skip the limit)
    if (name === "view:home" && changed) {
      const extra = [`hour:${String(when.getUTCHours()).padStart(2, "0")}`];
      const country = String(request.cf?.country || "").toUpperCase();
      if (/^[A-Z0-9]{2}$/.test(country)) extra.push(`country:${country}`);
      const os = params.get("o") || "";
      if (SITE_OS.has(os)) extra.push(`os:${os}`);
      const ref = params.get("r") || "";
      if (SITE_REFS.has(ref)) extra.push(`ref:${ref}`);
      for (const n of extra) await db.prepare(COUNT_UP).bind(day, n).run();   // bounded by the main name's ceiling
    }
  } catch (err) {
    console.error("site stats error:", err && err.message);   // e.g. the table is not there yet: never hurt the page
  }
  return done;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const script = url.pathname.split("/").pop().toLowerCase();
    const now = Math.floor(Date.now() / 1000);
    const ip = request.headers.get("cf-connecting-ip") || "0.0.0.0";
    const salt = env.IP_SALT || "khvcemu";
    if (url.pathname.toLowerCase().startsWith("/feedback")) {     // the website's feedback board (feedback.js)
      try {
        const answer = await handleFeedback(request, env, ctx, now, ip, salt);
        if (answer) return answer;
      } catch (err) {
        console.error("feedback error:", err && err.message);
        return new Response("server error", { status: 503 });
      }
    }
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("method not allowed", { status: 405 });
    }
    try {
      if (script === "rank.php") return await handleRank(env.DB, url.searchParams, ip, salt, now);
      if (script === "rankex.php") return await handleRankex(env.DB, url.searchParams);
      if (script === "top") return await handleTop(env.DB, now, url.searchParams);
      if (script === "hit") return await handleHit(env.DB, url.searchParams, request, now);
    } catch (err) {
      console.error("leaderboard error:", err && err.message);   // shows in `wrangler tail`; nothing identifying
      // never hand the game a 500 it cannot parse: khvcemu falls back to its
      // own offline table when the reply is not a usable one
      return new Response("server error", { status: 503 });
    }
    return new Response("khvcemu leaderboard: /disney/rank.php, /disney/rankex.php, /top, /hit and /feedback\n",
                        { status: 404, headers: { "content-type": "text/plain" } });
  },
};
