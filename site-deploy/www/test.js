// node site-deploy/www/test.js : the www redirect keeps the path and query and answers 301.
import assert from "node:assert";
import worker from "./worker.js";

let failures = 0;
async function check(name, fn) {
  try { await fn(); console.log("  ok   " + name); } catch (err) { failures++; console.log("  FAIL " + name + "\n       " + err.message); }
}
const go = (url, method = "GET") => worker.fetch(new Request(url, { method }));

console.log("www redirect:");
await check("www goes to the bare domain with a 301, path and query kept", async () => {
  const cases = [
    ["https://www.khrecast.com/", "https://khrecast.com/"],
    ["https://www.khrecast.com/download?x=1", "https://khrecast.com/download?x=1"],
    ["https://www.khrecast.com/journal.html", "https://khrecast.com/journal.html"],
    ["https://www.khrecast.com/assets/og/home.png?a=1&b=two", "https://khrecast.com/assets/og/home.png?a=1&b=two"],
  ];
  for (const [from, to] of cases) {
    const r = await go(from);
    assert.strictEqual(r.status, 301, from);
    assert.strictEqual(r.headers.get("location"), to, from);
  }
});
await check("a HEAD or POST is redirected the same way", async () => {
  for (const m of ["HEAD", "POST"]) {
    const r = await go("https://www.khrecast.com/leaderboard?w=island", m);
    assert.strictEqual(r.status, 301);
    assert.strictEqual(r.headers.get("location"), "https://khrecast.com/leaderboard?w=island");
  }
});
await check("no domain is hardcoded: only a leading www. is dropped", async () => {
  assert.strictEqual((await go("https://www.example.org/a?b=c")).headers.get("location"), "https://example.org/a?b=c");
  assert.strictEqual((await go("https://wwwx.example.org/")).headers.get("location"), "https://wwwx.example.org/");
});

if (failures) { console.log("\n" + failures + " failed"); process.exit(1); }
console.log("\nall www tests passed");
