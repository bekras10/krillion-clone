// Rules: tiers, bands, answer judging, dive selection, share text. No DOM.
(function (root) {
  const { BANK } = root.KBank || require("./questions.js");

  const ROUNDS = 7;
  const PREVIEW_MS = 3000;
  const ANSWER_MS = 25000;
  const MAX_SCORE = 700;
  const MAX_ANSWER_LENGTH = 256;

  const TIERS = {
    plankton: { name: "Plankton", score: 10, emoji: "🫧", depth: 0.08, hex: "#8fa3c4", blurb: "The answer everyone blurts out." },
    tooclever: { name: "Too Clever", score: 15, emoji: "🤡", depth: 0.18, hex: "#ff9f43", blurb: "A famously “obscure” pick. Everyone reaches for it." },
    schooler: { name: "Schooler", score: 30, emoji: "🐟", depth: 0.36, hex: "#4de3ff", blurb: "Solid — swims with the school." },
    rare: { name: "Rare", score: 60, emoji: "🦑", depth: 0.6, hex: "#ff5252", blurb: "Genuinely uncommon. Nice pull." },
    deepcut: { name: "Deep Cut", score: 85, emoji: "🏮", depth: 0.82, hex: "#9d7bff", blurb: "True obscurity. Few go this deep." },
    krillion: { name: "One in a Krillion", score: 100, emoji: "🌟", depth: 0.97, hex: "#ffd166", blurb: "The designated gem. Trench floor." },
  };
  const TIER_IDS = Object.keys(TIERS);

  const BANDS = [
    { min: 0, tier: "plankton", range: "0–150", verdict: "Plankton. Plenty of ocean left down there." },
    { min: 151, tier: "schooler", range: "151–250", verdict: "Schooler. Swimming with the school." },
    { min: 251, tier: "rare", range: "251–350", verdict: "Rare. Below the thermocline. Nice." },
    { min: 351, tier: "deepcut", range: "351–449", verdict: "Deep cut. Seriously deep dive." },
    { min: 450, tier: "krillion", range: "450+", verdict: "One in a krillion. Trench dweller. Absurd." },
  ];
  const bandFor = (score) => [...BANDS].reverse().find((b) => score >= b.min);

  // ---- judging ------------------------------------------------------------
  function normalize(s) {
    return s
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/&/g, " and ")
      .replace(/\+/g, " plus ")
      .replace(/#/g, " sharp ")
      .replace(/['’‘`.]/g, "")
      .replace(/[^a-z0-9]+/g, " ")
      .trim()
      .replace(/^(the|a|an) (?=.)/, "");
  }
  const squash = (s) => normalize(s).replace(/ /g, "");
  const singular = (s) => (s.length > 4 && /[^s]s$/.test(s) ? s.slice(0, -1) : s);

  // Optimal string alignment distance, abandoned once it must exceed max.
  function distance(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return max + 1;
    let prev2 = [];
    let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      let best = i;
      for (let j = 1; j <= b.length; j++) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        let v = Math.min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + cost);
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, prev2[j - 2] + 1);
        row.push(v);
        if (v < best) best = v;
      }
      if (best > max) return max + 1;
      prev2 = prev;
      prev = row;
    }
    return prev[b.length];
  }

  const indexes = new Map();
  function indexFor(prompt) {
    let ix = indexes.get(prompt.id);
    if (!ix) {
      ix = { exact: new Map(), keys: [] };
      const add = (k, a) => k && !ix.exact.has(k) && ix.exact.set(k, a);
      for (const a of prompt.answers) for (const n of a.aliases) add(squash(n), a);
      for (const a of prompt.answers) for (const n of a.aliases) add(singular(squash(n)), a);
      ix.keys = [...ix.exact.entries()];
      indexes.set(prompt.id, ix);
    }
    return ix;
  }

  // -> {accepted, answer, tier, score} | {accepted:false, correction} | {accepted:false}
  function judge(prompt, typed, previewCorrection) {
    const key = squash(typed || "");
    if (!key) return { accepted: false };
    const ix = indexFor(prompt);
    const land = (a) => ({ accepted: true, answer: a.answer, tier: a.tier, score: TIERS[a.tier].score });
    const hit = ix.exact.get(key) || ix.exact.get(singular(key));
    if (hit) return land(hit);

    const max = key.length >= 8 ? 2 : key.length >= 4 ? 1 : 0;
    if (!max) return { accepted: false };
    let best = max + 1;
    let found = new Set();
    for (const [k, a] of ix.keys) {
      if (k.length < 4) continue;
      const d = distance(key, k, Math.min(max, best));
      if (d < best) { best = d; found = new Set([a]); }
      else if (d === best && d <= max) found.add(a);
    }
    if (best > max || found.size !== 1) return { accepted: false }; // ambiguous typos are not guessed at
    const a = [...found][0];
    return previewCorrection ? { accepted: false, correction: a.answer } : land(a);
  }

  function answerSheet(prompt) {
    return prompt.answers
      .map((a) => ({ answer: a.answer, tier: a.tier, score: TIERS[a.tier].score }))
      .sort((x, y) => y.score - x.score || x.answer.localeCompare(y.answer));
  }

  // ---- dive selection -----------------------------------------------------
  function mulberry(seed) {
    return () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function shuffled(list, rnd) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }
  const byId = new Map(BANK.map((q) => [q.id, q]));
  const CHART = shuffled(BANK, mulberry(20261222));
  const LAST_GAME = Math.floor(BANK.length / ROUNDS);
  const numberedDive = (n) =>
    Number.isInteger(n) && n >= 1 && n <= LAST_GAME ? CHART.slice((n - 1) * ROUNDS, n * ROUNDS) : null;

  // Infinite: least-seen prompts first, never repeating the previous dive's seven.
  function shuffleDive(seen, recent, rnd = Math.random) {
    const block = new Set(recent);
    return shuffled(BANK.filter((q) => !block.has(q.id)), rnd)
      .sort((a, b) => (seen[a.id] || 0) - (seen[b.id] || 0))
      .slice(0, ROUNDS);
  }

  function hashDate(text) {
    let h = 2166136261;
    for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
    return h >>> 0;
  }
  function dailyDive(date) {
    return shuffled(BANK, mulberry(hashDate("daily:" + date))).slice(0, ROUNDS);
  }
  function packNames() {
    const counts = {};
    for (const q of BANK) counts[q.pack] = (counts[q.pack] || 0) + 1;
    return Object.keys(counts).filter((name) => counts[name] >= ROUNDS).sort();
  }
  function packChapters(pack) {
    return Math.floor(BANK.filter((q) => q.pack === pack).length / ROUNDS);
  }
  function packDive(pack, chapter) {
    const list = BANK.filter((q) => q.pack === pack);
    const n = packChapters(pack);
    if (!Number.isInteger(chapter) || chapter < 1 || chapter > n) return null;
    return shuffled(list, mulberry(hashDate("pack:" + pack))).slice((chapter - 1) * ROUNDS, chapter * ROUNDS);
  }

  // ---- share text ---------------------------------------------------------
  function shareText(game, results) {
    const score = results.reduce((s, r) => s + r.score, 0);
    const row = results.map((r) => (r.tier ? TIERS[r.tier].emoji : "⬛")).join("");
    return `Krillion ${game === null ? "Shuffle ∞" : `∞ #${game}`} 🦐\n${score}\n\n${row}`;
  }

  root.KCore = {
    ROUNDS, PREVIEW_MS, ANSWER_MS, MAX_SCORE, MAX_ANSWER_LENGTH, TIERS, TIER_IDS, BANDS, LAST_GAME, BANK, byId,
    bandFor, normalize, squash, judge, answerSheet, numberedDive, shuffleDive, dailyDive, packNames, packChapters, packDive, shareText, mulberry,
  };
  if (typeof module !== "undefined") module.exports = root.KCore;
})(typeof window !== "undefined" ? window : globalThis);
