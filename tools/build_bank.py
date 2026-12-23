#!/usr/bin/env python3
"""Score answer familiarity and write js/questions.js.

Rarity follows the public description of the original game: how often a name
turns up in English, measured inside each prompt. The gem is a gettable deep
answer, not simply the rarest one. Too Clever is omitted when no answer sits
in that band.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

from wordfreq import zipf_frequency

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / "data" / "existing.txt", ROOT / "data" / "more.txt", ROOT / "data" / "more2.txt"]
OVERRIDES = ROOT / "data" / "overrides.txt"
FAMOUS_PATH = ROOT / "data" / "famous.txt"
CITY_SEEDS_PATH = ROOT / "data" / "city_seeds.json"
ORDER_SEEDS_PATH = ROOT / "data" / "order_seeds.json"
OUT = ROOT / "js" / "questions.js"
PERSON_PROMPT = re.compile(
    r"celebrity|actor|scientist|author|wrestler|composer|rock hall|british actor",
    re.I,
)

PACKS = {
    "geography": re.compile(r"country|capital|state|province|city|river|mountain|island|ocean|sea|desert|continent|currency|lake|waterfall|volcano|prefecture|nationalit", re.I),
    "sports": re.compile(r"\b(nba|nfl|mlb|nhl|mls|olympic|sport|team|football|soccer|tennis|golf|baseball|hockey|martial|wrestl|la liga|serie a)\b", re.I),
    "movies": re.compile(r"film|movie|pixar|marvel|bond|disney|ghibli|harry potter|superhero|oscar|actor|director|tv show|television", re.I),
    "words": re.compile(r"language|letter|alphabet|punctuation|word|nato|greek alphabet|prefix|suffix|zodiac|month|day of the week", re.I),
    "science": re.compile(r"element|planet|moon|bone|organ|dinosaur|chemical|cloud|gemstone|constellation|shark|species|unit of|bird|animal|insect|fish|plant|metal", re.I),
    "food": re.compile(r"cheese|pasta|fruit|vegetable|herb|spice|cocktail|bread|noodle|wine|coffee|tea|dish|sauce|beer|pizza|sandwich|pepper|pastry|seafood", re.I),
}


def squash_key(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.lower()
    s = s.replace("&", " and ").replace("+", " plus ").replace("#", " sharp ")
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


STOP = set("a an the and or of to in on for with from by at as is it be".split())

def familiarity_one(name):
    z = zipf_frequency(name.lower(), "en")
    # Single letters and two-letter tokens are common English words, so they
    # cannot outrank a famous full name.
    if len(name.strip()) <= 2:
        z = min(z, 3.3)
    toks = re.findall(r"[a-z0-9]+", name.lower())
    content = [t for t in toks if t not in STOP and len(t) > 2]
    if len(toks) >= 3 and content:
        rarest = min(zipf_frequency(t, "en") for t in content)
        # An idiom made of common words is not evidence that the title is famous.
        if rarest >= 4.4 and z > 4.6:
            z = min(z, 3.55)
    return z

def load_famous():
    if not FAMOUS_PATH.exists():
        return set()
    out = set()
    for raw in FAMOUS_PATH.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            out.add(squash_key(line))
    return out


FAMOUS = load_famous()


def load_city_seeds():
    if not CITY_SEEDS_PATH.exists():
        return {}
    raw = json.loads(CITY_SEEDS_PATH.read_text())
    return {prompt: [squash_key(n) for n in names] for prompt, names in raw.items()}


CITY_SEEDS = load_city_seeds()


def load_order_seeds():
    if not ORDER_SEEDS_PATH.exists():
        return {}
    raw = json.loads(ORDER_SEEDS_PATH.read_text())
    return {prompt: [squash_key(n) for n in names] for prompt, names in raw.items()}


ORDER_SEEDS = load_order_seeds()


def common_compound(name):
    toks = re.findall(r"[a-z0-9]+", name.lower())
    content = [t for t in toks if t not in STOP and not t.isdigit() and len(t) > 2]
    if len(content) < 2:
        return False
    return min(zipf_frequency(t, "en") for t in content) >= 4.15


def familiarity(names, famous_ok=True):
    # Prefer the specific name. A short alias such as "Lab" or "American" is often
    # a common word in another sense, so it only nudges the score.
    specific = [n for n in names if " " in n or len(n) >= 6] or list(names)
    best = max(familiarity_one(n) for n in specific)
    for n in names:
        if n not in specific:
            best = max(best, familiarity_one(n) - 0.8)
    famous = any(squash_key(n) in FAMOUS for n in names)
    if famous and famous_ok:
        return best + 3.0
    # Wordfreq scores "National City" and "Take 5" above Los Angeles and Snickers.
    # Common-word compounds are ordinary English, not famous answers.
    if any(common_compound(n) for n in specific):
        best = min(best, 3.25)
    if any(re.search(r"\d", n) for n in names):
        best = min(best, 3.05)
    return best


def parse_sources():
    prompts = []
    seen_text = set()
    for path in SOURCES:
        if not path.exists():
            continue
        cur = None
        for raw in path.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("//"):
                continue
            if line.startswith("# "):
                text = line[2:].strip()
                key = text.lower()
                if key in seen_text:
                    cur = None
                    continue
                seen_text.add(key)
                cur = {"text": text, "answers": []}
                prompts.append(cur)
                continue
            if cur is None:
                continue
            # Optional leading tier letter from the old bank is ignored.
            body = line[2:] if re.match(r"^[ptsrdk] ", line) else line
            for part in body.split(","):
                names = [n.strip() for n in part.split("=") if n.strip()]
                if names:
                    cur["answers"].append(names)
    return [p for p in prompts if len(p["answers"]) >= 6]


def dedupe(answers):
    out, owner = [], {}
    for names in answers:
        keys = [squash_key(n) for n in names]
        if not keys or not keys[0]:
            continue
        hit = next((owner[k] for k in keys if k in owner), None)
        if hit is not None:
            for n, k in zip(names, keys):
                if k and k not in owner:
                    hit.append(n)
                    owner[k] = hit
            continue
        kept = []
        for n, k in zip(names, keys):
            if k and k not in owner:
                kept.append(n)
                owner[k] = kept
        if kept:
            out.append(kept)
    return out


def assign(answers, prompt=""):
    seeds = CITY_SEEDS.get(prompt) or []
    seed_rank = {key: i for i, key in enumerate(seeds)}
    order = ORDER_SEEDS.get(prompt) or []
    order_rank = {key: i for i, key in enumerate(order)}
    person = bool(PERSON_PROMPT.search(prompt))
    scored = []
    for names in answers:
        z = familiarity(names, famous_ok=not seeds)
        keys = [squash_key(n) for n in names]
        famous = any(k in FAMOUS for k in keys)
        if person and not famous and any(len(n.split()) >= 2 for n in names):
            z = min(z, 3.05)
        seed_hits = [seed_rank[k] for k in keys if k in seed_rank]
        if seed_hits:
            z += max(2.3, 4.6 - min(seed_hits) * 0.25)
        scored.append({"names": names, "zipf": z})
    if order_rank:
        def order_key(a):
            hits = [order_rank[squash_key(n)] for n in a["names"] if squash_key(n) in order_rank]
            return (min(hits) if hits else 10_000, -a["zipf"], a["names"][0].lower())
        scored.sort(key=order_key)
        span = max(1, len(scored) - 1)
        for i, a in enumerate(scored):
            a["zipf"] = 6.2 - i * (3.6 / span)
    else:
        scored.sort(key=lambda a: (-a["zipf"], a["names"][0].lower()))
    n = len(scored)
    top = scored[0]["zipf"]

    # The obvious answers are the most familiar ones in this prompt, not a global cutoff.
    want = 2 if n < 16 else 3 if n < 40 else 4 if n < 80 else 5
    plankton_n = 1
    for i, a in enumerate(scored[:want]):
        if i == 0 or a["zipf"] >= 3.2:
            plankton_n = i + 1
        else:
            break

    # Too Clever is a judgment about the fake-obscure pick, not the next frequency rank.
    # It is added only by override, and omitted otherwise.
    taken = set(id(a) for a in scored[:plankton_n])
    rest = [a for a in scored if id(a) not in taken]

    # Gem: gettable, and not simply the rarest name on the list.
    if order_rank:
        ordered_rest = sorted(rest, key=order_key)
        gem = ordered_rest[min(len(ordered_rest) - 1, max(0, int(len(ordered_rest) * 0.72)))]
    else:
        band = [a for a in rest if 1.6 <= a["zipf"] <= 2.9]
        if band:
            gem = min(band, key=lambda a: (abs(a["zipf"] - 2.2), -a["zipf"]))
        else:
            ordered = sorted(rest, key=lambda a: a["zipf"])
            cut = max(1, len(ordered) // 10)
            pool = ordered[cut : max(cut + 1, len(ordered) // 3)] or ordered
            gem = pool[len(pool) // 2]

    tiers = {}
    for a in scored[:plankton_n]:
        tiers[id(a)] = "p"
    ranked = [a for a in rest if a is not gem]
    ranked.sort(key=lambda a: -a["zipf"])
    spread_middle(ranked, tiers)
    tiers[id(gem)] = "k"
    # A prompt still needs the gem even if the pool was tiny.
    if "k" not in tiers.values():
        tiers[id(scored[-1])] = "k"
    return scored, tiers


def spread_middle(ranked, tiers):
    # Rank inside the prompt so every list has schooler, rare, and deep-cut
    # answers when it is long enough. Global zipf cutoffs collapse scientific
    # names into one band and everyday words into another.
    n = len(ranked)
    if n <= 0:
        return
    if n == 1:
        tiers[id(ranked[0])] = "s"
        return
    if n == 2:
        tiers[id(ranked[0])] = "s"
        tiers[id(ranked[1])] = "r"
        return
    school_n = max(1, round(n * 0.42))
    deep_n = max(1, round(n * 0.28))
    if school_n + deep_n >= n:
        school_n = max(1, n // 3)
        deep_n = max(1, n // 3)
    rare_n = n - school_n - deep_n
    if rare_n < 1:
        rare_n = 1
        if school_n > 1:
            school_n -= 1
        else:
            deep_n = max(1, deep_n - 1)
    for i, a in enumerate(ranked):
        if i < school_n:
            tiers[id(a)] = "s"
        elif i < school_n + rare_n:
            tiers[id(a)] = "r"
        else:
            tiers[id(a)] = "d"


def respread(scored, tiers):
    locked = {id(a) for a in scored if tiers.get(id(a)) in {"p", "t", "k"}}
    ranked = [a for a in scored if id(a) not in locked]
    ranked.sort(key=lambda a: (-a["zipf"], a["names"][0].lower()))
    spread_middle(ranked, tiers)


def pack_of(text):
    for name, rx in PACKS.items():
        if rx.search(text):
            return name
    return "general"


def load_overrides():
    out, cur = {}, None
    if not OVERRIDES.exists():
        return out
    for raw in OVERRIDES.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("# "):
            cur = line[2:].strip()
            out[cur] = {}
            continue
        if cur and line.startswith("plankton "):
            out[cur]["plankton"] = [s.strip() for s in line[9:].split(",") if s.strip()]
        elif cur and line.startswith("gem "):
            out[cur]["gem"] = line[4:].strip()
        elif cur and line.startswith("clever "):
            out[cur]["clever"] = [s.strip() for s in line[7:].split(",") if s.strip()]
    return out


def apply_overrides(scored, tiers, rule):
    if not rule:
        return
    by_name = {a["names"][0].lower(): a for a in scored}
    if rule.get("plankton"):
        for a in scored:
            if tiers[id(a)] == "p":
                tiers[id(a)] = "s" if a["zipf"] >= 3.2 else "r" if a["zipf"] >= 2.35 else "d"
        for name in rule["plankton"]:
            a = by_name.get(name.lower())
            if a:
                tiers[id(a)] = "p"
    if rule.get("clever"):
        for name in rule["clever"]:
            a = by_name.get(name.lower())
            if a and tiers[id(a)] != "k":
                tiers[id(a)] = "t"
    if rule.get("gem"):
        gem = by_name.get(rule["gem"].lower())
        if gem:
            for a in scored:
                if tiers[id(a)] == "k":
                    tiers[id(a)] = "d" if a["zipf"] < 2.35 else "r" if a["zipf"] < 3.2 else "s"
            tiers[id(gem)] = "k"


def emit(prompts):
    lines = [
        "// Generated by tools/build_bank.py. Tiers come from English familiarity",
        "// (wordfreq), scored inside each prompt. One krillion gem per prompt.",
        "// p plankton  t too clever  s schooler  r rare  d deep cut  k krillion",
        "(function (root) {",
        "  const RAW = `",
    ]
    packs = {}
    overrides = load_overrides()
    for p in prompts:
        answers = dedupe(p["answers"])
        if len(answers) < 6:
            continue
        scored, tiers = assign(answers, p["text"])
        rule = overrides.get(p["text"])
        if rule:
            names = {a["names"][0] for a in scored}
            wanted = list(rule.get("plankton") or []) + list(rule.get("clever") or []) + ([rule["gem"]] if rule.get("gem") else [])
            missing = [n for n in wanted if n not in names]
            if missing:
                raise SystemExit(f"{p['text']}: override names not in the list: {missing}")
        apply_overrides(scored, tiers, rule)
        respread(scored, tiers)
        if "`" in p["text"] or "${" in p["text"]:
            raise SystemExit("prompt cannot go in a template literal: " + p["text"])
        lines.append("# " + p["text"])
        buckets = {k: [] for k in "ptsrdk"}
        for a in scored:
            buckets[tiers[id(a)]].append("=".join(a["names"]))
        for letter in "ptsrdk":
            if buckets[letter]:
                lines.append(letter + " " + ", ".join(buckets[letter]))
        packs[p["text"]] = pack_of(p["text"])
    lines += [
        "`;",
        "",
        '  const TIER_OF = { p: "plankton", t: "tooclever", s: "schooler", r: "rare", d: "deepcut", k: "krillion" };',
        "  const PACK_OF = " + json.dumps(packs, ensure_ascii=True) + ";",
        "",
        "  function parse(raw) {",
        "    const out = [];",
        "    let cur = null;",
        '    for (const line of raw.split("\\n")) {',
        "      const l = line.trim();",
        "      if (!l) continue;",
        '      if (l[0] === "#" && l[1] === " ") {',
        "        const text = l.slice(2).trim();",
        '        cur = { id: text.toLowerCase().replace(/[^a-z0-9]+/g, "-"), text, pack: PACK_OF[text] || "general", answers: [] };',
        "        out.push(cur);",
        "        continue;",
        "      }",
        "      const tier = TIER_OF[l[0]];",
        '      if (!tier || l[1] !== " " || !cur) throw new Error("Bad question line: " + l.slice(0, 60));',
        '      for (const part of l.slice(2).split(",")) {',
        '        const names = part.split("=").map((s) => s.trim()).filter(Boolean);',
        "        if (!names.length) continue;",
        "        cur.answers.push({ answer: names[0], aliases: names, tier });",
        "      }",
        "    }",
        "    return out;",
        "  }",
        "",
        "  root.KBank = { BANK: parse(RAW), parse };",
        '  if (typeof module !== "undefined") module.exports = root.KBank;',
        '})(typeof window !== "undefined" ? window : globalThis);',
        "",
    ]
    # Drop prompts that failed the size check after dedupe: recount from emitted headers.
    return "\n".join(lines)


def main():
    prompts = parse_sources()
    text = emit(prompts)
    OUT.write_text(text)
    kept = sum(1 for line in text.splitlines() if line.startswith("# "))
    print(f"wrote {kept} prompts to {OUT}")
    if kept < 7:
        sys.exit(1)


if __name__ == "__main__":
    main()
