// node --test test/
const test = require("node:test");
const assert = require("node:assert");
const C = require("../js/core.js");

const q = (start) => {
  const hit = C.BANK.find((p) => p.text.startsWith(start));
  assert.ok(hit, start);
  return hit;
};

test("every prompt is well formed", () => {
  assert.equal(new Set(C.BANK.map((p) => p.id)).size, C.BANK.length);
  assert.equal(C.BANK.length % C.ROUNDS, 0, `bank is ${C.BANK.length}, not a multiple of 7`);
  for (const p of C.BANK) {
    assert.equal(p.answers.filter((a) => a.tier === "krillion").length, 1, `${p.text}: one gem`);
    assert.ok(p.answers.some((a) => a.tier === "plankton"), `${p.text}: no plankton`);
    assert.ok(p.answers.length >= 6, `${p.text}: too few answers`);
    const owner = new Map();
    for (const a of p.answers)
      for (const n of a.aliases) {
        const k = C.squash(n);
        assert.ok(k, `${p.text}: empty key for ${n}`);
        assert.ok(!owner.has(k) || owner.get(k) === a, `${p.text}: "${n}" is listed twice`);
        owner.set(k, a);
      }
  }
});

test("closed sets are complete", () => {
  const sizes = {
    "Name a US state": 50, "Name a country in Africa": 54, "Name a country in South America": 12,
    "Name a chemical element": 118, "Name an NBA team": 30, "Name an NFL team": 32,
    "Name a sign of the western": 12, "Name an animal of the Chinese": 12, "Name one of the original 151": 150, // both Nidoran share a name
    "Name a studio album": 13, "Name a US president": 45, /* 47 terms, two people served twice */ "Name a wonder": 7, "Name a Canadian": 13,
    "Name a letter of the Greek": 24, "Name a word in the NATO": 26, "Name a constellation": 88,
  };
  const wrong = Object.entries(sizes).map(([k, n]) => [k, q(k).answers.length, n]).filter(([, a, b]) => a !== b);
  assert.deepEqual(wrong, []);
});

test("every listed answer and alias lands on its own tier", () => {
  for (const p of C.BANK)
    for (const a of p.answers)
      for (const n of a.aliases) {
        const r = C.judge(p, n, true);
        assert.ok(r.accepted && r.answer === a.answer && r.score === C.TIERS[a.tier].score, `${p.text}: ${n} -> ${JSON.stringify(r)}`);
      }
});

test("typos preview, then land; junk and ambiguity are rejected", () => {
  const s = q("Name a US state");
  assert.deepEqual(C.judge(s, "Delawere", true), { accepted: false, correction: "Delaware" });
  assert.equal(C.judge(s, "Delawere", false).tier, "krillion");
  assert.deepEqual(C.judge(s, "zzzz", true), { accepted: false });
  assert.deepEqual(C.judge(s, "   ", true), { accepted: false });
  assert.equal(C.judge(q("Name a country in Africa"), "niger", true).answer, "Niger");
  assert.equal(C.judge(q("Name a programming"), "C", true).answer, "C");
  assert.equal(C.judge(q("Name a programming"), "c++", true).answer, "C++");
  assert.equal(C.judge(q("Name a programming"), "c#", true).answer, "C#");
  assert.equal(C.judge(q("Name a currency"), "the euros", true).answer, "Euro");
});

test("bands match the published ranges", () => {
  for (const [score, tier] of [[0, "plankton"], [150, "plankton"], [151, "schooler"], [250, "schooler"], [251, "rare"], [350, "rare"], [351, "deepcut"], [449, "deepcut"], [450, "krillion"], [700, "krillion"]])
    assert.equal(C.bandFor(score).tier, tier, score);
});

test("numbered dives partition the bank", () => {
  const ids = [];
  for (let n = 1; n <= C.LAST_GAME; n++) ids.push(...C.numberedDive(n).map((p) => p.id));
  assert.equal(new Set(ids).size, C.BANK.length);
  assert.equal(C.numberedDive(0), null);
  assert.equal(C.numberedDive(C.LAST_GAME + 1), null);
});

test("infinite shuffle never repeats back to back and covers the bank evenly", () => {
  const rnd = C.mulberry(7);
  const seen = {};
  let recent = [];
  for (let i = 0; i < 500; i++) {
    const ids = C.shuffleDive(seen, recent, rnd).map((p) => p.id);
    assert.equal(new Set(ids).size, 7);
    assert.ok(!ids.some((id) => recent.includes(id)));
    ids.forEach((id) => (seen[id] = (seen[id] || 0) + 1));
    recent = ids;
  }
  const counts = C.BANK.map((p) => seen[p.id] || 0);
  assert.ok(Math.max(...counts) - Math.min(...counts) <= 2, `${Math.min(...counts)}..${Math.max(...counts)}`);
});

test("a daily dive is seven prompts and stays put for that date", () => {
  const a = C.dailyDive("2026-12-22").map((p) => p.id);
  const b = C.dailyDive("2026-12-22").map((p) => p.id);
  const c = C.dailyDive("2026-12-23").map((p) => p.id);
  assert.equal(a.length, 7);
  assert.deepEqual(a, b);
  assert.notDeepEqual(a, c);
  assert.equal(new Set(a).size, 7);
});

test("obvious answers stay shallow and the gem stays gettable", () => {
  assert.equal(C.judge(q("Name one of the original 151"), "Pikachu", true).tier, "plankton");
  assert.equal(C.judge(q("Name a programming"), "Python", true).tier, "plankton");
  assert.equal(C.judge(q("Name a Shakespeare"), "Hamlet", true).tier, "plankton");
  assert.equal(C.judge(q("Name a US state"), "Delaware", true).tier, "krillion");
  assert.equal(C.judge(q("Name a country that borders China"), "Hong Kong", true).accepted, false);
});

test("share text", () => {
  const r = [{ score: 100, tier: "krillion" }, { score: 0, tier: null }];
  assert.equal(C.shareText(3, r), "Krillion ∞ #3 🦐\n100\n\n🌟⬛");
  assert.equal(C.shareText(null, r), "Krillion Shuffle ∞ 🦐\n100\n\n🌟⬛");
});
