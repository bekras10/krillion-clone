// Game state machine: intro -> (preview -> answering -> feedback) x7 -> done, forever.
(function () {
  const C = window.KCore, Art = window.KArt, sfx = (n) => window.KAudio.play(n);
  const { PREVIEW_MS, ANSWER_MS, TIERS } = C;

  // ---- storage ------------------------------------------------------------
  const store = {
    get(k, d) { try { return JSON.parse(localStorage.getItem("krillion-endless:" + k)) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem("krillion-endless:" + k, JSON.stringify(v)); } catch {} },
    del(k) { try { localStorage.removeItem("krillion-endless:" + k); } catch {} },
  };
  const prefs = { lowPower: false, colorblind: false, corrections: true, clearRejected: false, shareLink: false, ...store.get("prefs", {}) };

  // ---- tiny DOM helper ----------------------------------------------------
  function h(tag, props, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (k === "style") n.style.cssText = v;
      else n.setAttribute(k === "cls" ? "class" : k, v === true ? "" : v);
    }
    n.append(...kids.flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false));
    return n;
  }
  const icon = (tier, size) => h("img", { src: Art.url[tier || "miss"], alt: "", width: size, height: size, cls: "ticon" });
  const tierColor = (t) => `var(--tier-${t || "miss"})`;

  // ---- mode & dive loading ------------------------------------------------
  const params = new URLSearchParams(location.search);
  const infinite = params.get("mode") === "infinite";
  const practiceId = params.get("practice");
  const practice = !!(practiceId && C.byId.has(practiceId));
  const dailyDate = params.get("date") || (params.get("mode") === "daily" ? nyToday() : null);
  const daily = !!dailyDate && /^\d{4}-\d{2}-\d{2}$/.test(dailyDate) && dailyDate <= nyToday();
  const pack = params.get("pack");
  const chapter = Number(params.get("chapter"));
  const packed = !practice && !daily && !!(pack && C.packDive(pack, chapter));
  const ROUNDS = practice ? 1 : C.ROUNDS;
  const INFINITE_URL = "?mode=infinite", LOG_URL = location.pathname;
  function nyToday() {
    return new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(new Date());
  }
  const modeKey = () => practice ? "practice:" + practiceId : daily ? "daily:" + dailyDate : packed ? `pack:${pack}:${chapter}` : null;
  const gameKey = (n) => "dive:" + n;
  const bests = () => store.get("done", {});
  const isStarted = (n) => { const g = store.get(gameKey(n), null); return !!g && g.phase !== "intro"; };
  function nextUnstarted() {
    const d = bests();
    let n = 1;
    while (d[n] || (n <= C.LAST_GAME && isStarted(n))) n++;
    return n;
  }

  let game = null;       // {game, ids, roundIndex, phase, previewEndsAt, answerEndsAt, results, draft, correction, rejected}
  let prompts = [];
  let landedCount = 0;   // rounds whose banner has landed, gating the DESCEND button
  let engine = null;

  function save() {
    if (practice || daily || packed) store.set(modeKey(), game);
    else if (infinite) {
      const s = store.get("infinite", { seen: {}, recent: [] });
      // a prompt counts as seen once it has actually been shown
      const shown = game.phase === "intro" ? 0 : Math.min(game.roundIndex + 1, ROUNDS);
      const fresh = game.ids.slice(game.presented, shown);
      for (const id of fresh) s.seen[id] = (s.seen[id] || 0) + 1;
      s.recent = [...s.recent, ...fresh].slice(-ROUNDS);
      game.presented = Math.max(game.presented, shown);
      s.active = game;
      store.set("infinite", s);
    } else store.set(gameKey(game.game), game);
  }
  function update(patch) { Object.assign(game, patch); save(); }

  const blank = (n, ids) => ({ game: n, ids, presented: 0, roundIndex: 0, phase: "intro", previewEndsAt: null, answerEndsAt: null, results: [], draft: "", correction: null, rejected: null });
  const usable = (g) => g && Array.isArray(g.ids) && g.ids.length === ROUNDS && g.ids.every((id) => C.byId.has(id));

  function load(n) {
    landedCount = 0;
    if (practice || daily || packed) {
      const ids = practice ? [practiceId] : (daily ? C.dailyDive(dailyDate) : C.packDive(pack, chapter)).map((q) => q.id);
      const saved = store.get(modeKey(), null);
      game = usable(saved) && saved.ids.join() === ids.join() ? saved : blank(null, ids);
    } else if (infinite) {
      const s = store.get("infinite", { seen: {}, recent: [] });
      game = usable(s.active) ? s.active : blank(null, C.shuffleDive(s.seen, s.recent).map((q) => q.id));
    } else {
      const dive = C.numberedDive(n);
      if (!dive) return location.replace(INFINITE_URL); // every charted dive is done: the ocean continues
      const ids = dive.map((q) => q.id), saved = store.get(gameKey(n), null);
      game = usable(saved) && saved.ids.join() === ids.join() ? saved : blank(n, ids);
      try { history.replaceState(null, "", `?game=${n}`); } catch {}
    }
    prompts = game.ids.map((id) => C.byId.get(id));
    // the clock is wall time, so it kept running while the page was closed
    const now = Date.now();
    if (game.phase === "preview" && now >= game.previewEndsAt) Object.assign(game, { phase: "answering", answerEndsAt: game.previewEndsAt + ANSWER_MS });
    if (game.phase === "answering" && now >= game.answerEndsAt) {
      game.results.push(outcome(null, null));
      Object.assign(game, { phase: "feedback", answerEndsAt: null, draft: "", correction: null, rejected: null });
    }
    save();
    stageScene();
    render();
  }
  function stageScene() {
    const text = prompts[game.roundIndex].text;
    if (game.phase === "intro") return engine.intro();
    if (game.phase === "done") { engine.restore(ROUNDS - 1, "", game.results); return engine.finale(); }
    const feedback = game.phase === "feedback";
    engine.restore(game.roundIndex, text, feedback ? game.results.slice(0, -1) : game.results);
    if (feedback) { engine.showLanded(plungeInfo()); landedCount = game.results.length; }
  }

  // ---- rounds -------------------------------------------------------------
  const total = () => game.results.reduce((s, r) => s + r.score, 0);
  function outcome(typed, hit) {
    const q = prompts[game.roundIndex];
    return { promptId: q.id, promptText: q.text, rawAnswer: typed, answer: hit ? hit.answer : null, tier: hit ? hit.tier : null, score: hit ? hit.score : 0 };
  }
  function plungeInfo() {
    const r = game.results[game.results.length - 1];
    return {
      tier: r.tier, points: r.score, total: total(), text: r.answer || r.rawAnswer || "",
      sub: r.tier ? TIERS[r.tier].blurb : r.rawAnswer ? "never made it onto the reef." : "the clock beat you to it.",
    };
  }
  function startRound(i) {
    update({ roundIndex: i, phase: "preview", previewEndsAt: Date.now() + PREVIEW_MS, answerEndsAt: null });
    engine.descend(i, prompts[i].text);
    render();
  }
  function finishRound(result) {
    update({ phase: "feedback", previewEndsAt: null, answerEndsAt: null, draft: "", correction: null, rejected: null, results: [...game.results, result] });
    engine.setUrgency(0);
    const n = game.results.length, g = game;
    engine.plunge(plungeInfo(), () => { if (game === g) { landedCount = n; render(); } });
    render();
  }
  function submit(typed, final) {
    if (game.phase !== "answering") return;
    if (!typed) { if (final) finishRound(outcome(null, null)); return; }
    engine.submitFx(ui.input.getBoundingClientRect());
    const r = C.judge(prompts[game.roundIndex], typed, !final && prefs.corrections);
    if (r.accepted) return finishRound(outcome(typed, r));
    if (final) return finishRound(outcome(typed, null));
    if (r.correction) {
      ui.input.value = r.correction;
      update({ draft: r.correction, correction: { from: typed, to: r.correction }, rejected: null });
    } else {
      if (prefs.clearRejected) ui.input.value = "";
      update({ draft: ui.input.value, correction: null, rejected: `"${typed}": no echo. try again` });
      engine.rejectFx();
    }
    notices(true);
    ui.input.focus();
  }
  function advance() {
    if (game.phase !== "feedback" || landedCount < game.results.length) return;
    if (game.roundIndex < ROUNDS - 1) { sfx("descend"); return startRound(game.roundIndex + 1); }
    if (!infinite && !practice && !daily && !packed) {
      const d = bests(), prev = d[game.game];
      if (!prev || total() > prev.score) { d[game.game] = { score: total(), results: game.results }; store.set("done", d); } // replays keep your best
    }
    if (daily || packed) {
      const d = store.get("modeBest", {}), key = modeKey(), prev = d[key];
      if (!prev || total() > prev) { d[key] = total(); store.set("modeBest", d); }
    }
    update({ phase: "done" });
    engine.finale();
    render();
  }
  function nextDive() {
    if (!infinite) return load(nextUnstarted());
    const s = store.get("infinite", {});
    delete s.active;
    store.set("infinite", s);
    load();
  }
  function replay() {
    if (daily || packed || practice) { store.del(modeKey()); return load(null); }
    store.del(gameKey(game.game));
    load(game.game);
  }

  // ---- views --------------------------------------------------------------
  const root = document.querySelector(".ds-root"), overlay = document.querySelector(".ds-overlay");
  const ui = {};

  function render() {
    root.dataset.phase = game.phase;
    overlay.replaceChildren();
    const parts = { intro, preview, answering, feedback, done }[game.phase]();
    overlay.append(muteButton(), ...[parts].flat().filter(Boolean));
    if (game.phase === "answering") { notices(false); ui.input.focus({ preventScroll: true }); }
    tick();
  }

  function muteButton() {
    const spk = '<path d="M2 6h3l4-4v12l-4-4H2z"/>';
    const on = '<rect x="11" y="6" width="2" height="4"/><rect x="15" y="3" width="2" height="10"/>';
    const off = '<rect x="11" y="5" width="2" height="2"/><rect x="13" y="7" width="2" height="2"/><rect x="15" y="9" width="2" height="2"/><rect x="15" y="5" width="2" height="2"/><rect x="11" y="9" width="2" height="2"/>';
    const b = h("button", { cls: "ds-mute", type: "button", onmousedown: (e) => e.preventDefault(), onclick: () => { window.KAudio.toggle(); paint(); } });
    const paint = () => {
      const m = window.KAudio.isMuted();
      b.innerHTML = `<svg viewBox="0 0 20 16" shape-rendering="crispEdges" fill="currentColor" aria-hidden="true">${spk}${m ? off : on}</svg>`;
      b.setAttribute("aria-label", m ? "turn sound on" : "turn sound off");
      b.setAttribute("aria-pressed", String(m));
      b.classList.toggle("off", m);
    };
    paint();
    return b;
  }
  function gearButton() {
    const b = h("button", { cls: "ds-mute ds-gear", type: "button", "aria-label": "Open settings", onclick: openSettings });
    b.innerHTML = '<svg viewBox="0 0 16 16" shape-rendering="crispEdges" fill="currentColor" aria-hidden="true"><path d="M7 1h2v2h2V2h2v2h1v2h-1v1h2v2h-2v1h1v2h-1v2h-2v-1H9v2H7v-2H5v1H3v-2H2v-2h1V9H1V7h2V6H2V4h1V2h2v1h2zM6 6v4h4V6z" fill-rule="evenodd"/></svg>';
    return b;
  }

  function intro() {
    return [gearButton(), h("div", { cls: "ds-intro" }, h("div", { cls: "ds-intro-inner" },
      h("button", { cls: "log-launch", type: "button", "aria-haspopup": "dialog", onclick: openMenu }, "menu"),
      !daily && !packed && !practice && h("button", { cls: "log-launch", type: "button", "aria-haspopup": "dialog", onclick: openLog }, "open the dive log ∞"),
      infinite && h("p", { cls: "shuffle-note" }, "Questions can repeat."),
      daily && game.phase === "done" ? h("button", { cls: "ds-begin-btn", onclick: () => { update({ phase: "done" }); render(); } }, "VIEW TODAY'S RESULT")
        : h("button", { cls: "ds-begin-btn", onclick: () => { sfx("begin"); startRound(0); } }, "▼ BEGIN DESCENT ▼"),
      h("div", { cls: "ds-intro-meta" },
        h("span", {}, practice ? "practice" : daily ? `daily ${dailyDate}` : packed ? `${pack} ${chapter}` : infinite ? "7 rounds" : `endless dive #${game.game}`),
        h("a", { href: "?mode=daily" }, "DAILY"))))];
  }
  function preview() {
    ui.count = h("b", {}, "3");
    return h("div", { cls: "ds-preview-pill ds-px" }, "descending · the clock starts in ", ui.count);
  }
  function answering() {
    ui.notice = h("div");
    ui.digits = h("div", { cls: "ds-time-digits" });
    ui.fuse = h("div", { cls: "ds-fuse-fill" });
    ui.go = h("button", { type: "submit", cls: "ds-dive-btn", onmousedown: (e) => e.preventDefault() }, "DIVE");
    ui.input = h("input", {
      cls: "ds-input", placeholder: "type one answer…", autocomplete: "off", autocorrect: "off", autocapitalize: "off", spellcheck: "false",
      enterkeyhint: "send", maxlength: C.MAX_ANSWER_LENGTH, "aria-label": "Your answer",
      oninput() {
        update({ draft: ui.input.value, correction: null, rejected: null });
        notices(false);
        const r = ui.input.getBoundingClientRect();
        engine.typeFx(r.left + 14 + Math.min(11 * ui.input.value.length, r.width - 28), r.top);
      },
    });
    ui.input.value = game.draft || "";
    ui.dock = h("form", { cls: "ds-dock", onsubmit: (e) => { e.preventDefault(); const v = ui.input.value.trim(); if (v) submit(v, false); } },
      h("div", { cls: "ds-dock-inner" },
        h("div", { cls: "ds-sonar-wrap" }, h("div", { cls: "ds-sonar-scope" }, h("div", { cls: "ds-sweep" })), ui.digits),
        h("div", { cls: "ds-input-col" }, ui.input, h("div", { cls: "ds-fuse" }, ui.fuse)),
        ui.go));
    return [ui.notice, ui.dock];
  }
  function notices(shake) {
    ui.go.disabled = !ui.input.value.trim();
    const { correction: c, rejected: r } = game;
    ui.notice.replaceChildren(...[
      c && h("div", { cls: "ds-correction", role: "status" }, h("div", { cls: "ds-preview-pill ds-px ds-correction-panel" },
        h("span", {}, `“${c.from}”`, h("span", { cls: "ds-correction-arrow" }, " → "), h("b", {}, `“${c.to}”`)),
        h("span", { cls: "ds-correction-hint" }, "submit again to confirm · or edit"))),
      r && h("div", { cls: "ds-reject" + (shake ? " ds-reject-shake" : ""), "aria-live": "polite" }, r),
    ].filter(Boolean));
  }
  function feedback() {
    if (landedCount < game.results.length) return null;
    return h("div", { cls: "ds-next-wrap" }, h("button", { cls: "ds-next-btn", onclick: advance }, game.roundIndex >= ROUNDS - 1 ? "SURFACE ▲" : "DESCEND ▼"));
  }

  function gauge(results) {
    return h("div", {},
      h("p", { cls: "fathom mb3" }, h("span", {}, "dive log"), h("span", { cls: "fathom-depth" }, "deeper = rarer")),
      h("div", { cls: "gauge" },
        [0, 25, 50, 75, 100].map((p) => [
          h("div", { cls: "gauge-line", style: `top:${p}%;opacity:${p ? 0.5 : 1}` }),
          h("span", { cls: "gauge-tick", style: `top:${p}%` }, p ? `-${p}` : "0m")]),
        h("div", { cls: "gauge-cols" }, results.map((r, i) => {
          const d = r.tier ? TIERS[r.tier].depth * 100 : 3;
          return h("div", { cls: "gauge-col" },
            h("div", { cls: "gauge-stem", style: `height:calc(${d}% - 8px);background:linear-gradient(180deg,transparent,${tierColor(r.tier)})` }),
            h("div", { cls: "gauge-dot", style: `top:${d}%;animation-delay:${i * 90}ms`, title: `Round ${i + 1}: ${r.answer || "miss"}, ${r.score} pts` }, icon(r.tier, 19)),
            h("span", { cls: "gauge-n" }, String(i + 1)));
        }))));
  }
  function catchRow(r, i) {
    const sheet = h("ul", { cls: "sheet", hidden: true }), sign = h("span", { cls: "row-sign" }, "+");
    const btn = h("button", { type: "button", cls: "row", "aria-expanded": "false", onclick() {
      const open = sheet.hidden;
      overlay.querySelectorAll(".sheet").forEach((s) => (s.hidden = true));
      overlay.querySelectorAll(".row").forEach((b) => { b.setAttribute("aria-expanded", "false"); b.lastChild.textContent = "+"; });
      if (!open) return;
      if (!sheet.childNodes.length) sheet.append(...C.answerSheet(C.byId.get(r.promptId)).map((a) => {
        const you = a.answer === r.answer;
        return h("li", { cls: you ? "you" : "" }, icon(a.tier, 14), h("span", { cls: "sheet-a" }, a.answer, you && h("i", {}, "you")), h("span", { cls: "sheet-s", style: `color:${tierColor(a.tier)}` }, `+${a.score}`));
      }));
      sheet.hidden = false;
      btn.setAttribute("aria-expanded", "true");
      sign.textContent = "−";
    } },
      h("span", { cls: "row-n" }, String(i + 1)), icon(r.tier, 19),
      h("div", { cls: "row-main" }, h("p", { cls: "row-q" }, r.promptText), h("p", { cls: "row-a" }, r.answer || (r.rawAnswer ? `"${r.rawAnswer}"` : "—"))),
      h("span", { cls: "row-s", style: `color:${tierColor(r.tier)}` }, String(r.score)), sign);
    const again = !practice && h("a", { cls: "row-again", href: `?practice=${encodeURIComponent(r.promptId)}` }, "play this one again");
    return h("li", { cls: "hair" }, btn, again, sheet);
  }
  function done() {
    const results = game.results, score = total(), last = infinite ? null : nextUnstarted();
    const text = () => C.shareText(infinite ? null : game.game, results) + (prefs.shareLink && location.protocol.startsWith("http") ? `\n\n${location.origin}${location.pathname}${infinite ? INFINITE_URL : `?game=${game.game}`}` : "");
    const copy = h("button", { cls: "btn-pink", async onclick() {
      try { await copyText(text()); copy.textContent = "Copied ✓"; setTimeout(() => (copy.textContent = "Copy result"), 2000); } catch {}
    } }, "Copy result");
    return [gearButton(), h("div", { cls: "ds-done" }, h("div", { cls: "ds-done-inner" },
      h("div", {},
        h("div", { cls: "done-head" }, h("span", { cls: "ds-done-krill" }, "KRILLION"), h("span", { cls: "done-label" }, practice ? "Practice" : daily ? `Daily ${dailyDate}` : packed ? `${pack} ${chapter}` : infinite ? "∞ Shuffle" : `∞ Dive #${game.game} complete`)),
        h("div", { cls: "done-score" }, h("b", {}, String(score)), h("span", {}, `/${C.MAX_SCORE}`), h("span", { cls: "cy" }, `-${(score * 10).toLocaleString("en-US")}m`))),
      gauge(results),
      h("section", {}, h("p", { cls: "fathom" }, h("span", {}, "the bearing")),
        h("ul", {}, C.BANDS.map((b) => h("li", { cls: "hair band" + (C.bandFor(score) === b ? " on" : "") }, icon(b.tier, 17), h("span", { cls: "band-r", style: `color:${tierColor(b.tier)}` }, b.range), h("span", { cls: "band-v" }, b.verdict))))),
      h("div", { cls: "btns" }, copy, navigator.share && h("button", { cls: "btn-dark", "aria-label": "Share via apps", onclick: () => navigator.share({ text: text() }).catch(() => {}) }, "Share…")),
      h("section", {}, h("p", { cls: "fathom" }, h("span", {}, "the catch"), h("span", { cls: "fathom-depth" }, "tap a round for every answer")), h("ul", {}, results.map(catchRow))),
      h("div", { cls: "stack" },
        practice ? h("a", { cls: "btn-pink", href: LOG_URL }, "BACK")
          : daily ? h("a", { cls: "btn-pink", href: "?mode=archive" }, "ARCHIVE")
          : packed ? h("a", { cls: "btn-pink", href: `?pack=${encodeURIComponent(pack)}` }, "PACK")
          : infinite ? h("button", { cls: "btn-pink", onclick: nextDive }, "NEXT DIVE ∞")
          : last > C.LAST_GAME ? h("a", { cls: "btn-pink", href: INFINITE_URL }, "PLAY INFINITE ∞")
          : h("button", { cls: "btn-pink", onclick: nextDive }, "NEXT DIVE ∞ ↓"),
        !infinite && !daily && !practice && h("button", { cls: "btn-dark", onclick: replay }, "PLAY THIS ONE AGAIN ↻"))))];
  }
  async function copyText(s) {
    try { await navigator.clipboard.writeText(s); } catch {
      const t = h("textarea", { style: "position:fixed;opacity:0" });
      t.value = s;
      document.body.append(t);
      t.select();
      const ok = document.execCommand("copy");
      t.remove();
      if (!ok) throw new Error("copy failed");
    }
  }

  // ---- dialogs ------------------------------------------------------------
  function dialog(label, ...kids) {
    const d = h("dialog", { cls: "modal", "aria-label": label, onclick: (e) => e.target === d && d.close(), onclose: () => d.remove() }, h("div", { cls: "modal-panel" }, ...kids));
    document.body.append(d);
    d.showModal();
    return d;
  }
  const closer = (label) => h("button", { type: "button", cls: "modal-x", "aria-label": label, onclick: (e) => e.target.closest("dialog").close() }, "×");
  function openMenu() {
    const link = (href, label) => h("a", { cls: "menu-link", href }, label);
    dialog("Menu",
      h("header", { cls: "modal-head" }, h("div", {}, h("p", {}, "KRILLION"), h("h2", {}, "Menu")), closer("Close menu")),
      h("div", { cls: "menu-list" },
        link("?mode=daily", "Daily dive"),
        link(LOG_URL, "Endless dive"),
        link(INFINITE_URL, "Infinite"),
        link("?mode=archive", "Archive"),
        link("?mode=packs", "Packs"),
        h("button", { type: "button", cls: "menu-link", onclick: () => { document.querySelector("dialog[open]")?.close(); openWardrobe(); } }, "Wardrobe"),
        h("button", { type: "button", cls: "menu-link", onclick: () => { document.querySelector("dialog[open]")?.close(); openSettings(); } }, "Settings")));
  }
  function openArchive() {
    const today = nyToday();
    const days = [];
    const start = new Date(today + "T12:00:00");
    for (let i = 0; i < 60; i++) {
      const d = new Date(start);
      d.setDate(start.getDate() - i);
      days.push(new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit" }).format(d));
    }
    const best = store.get("modeBest", {});
    dialog("Archive",
      h("header", { cls: "modal-head" }, h("div", {}, h("p", {}, "DAILY"), h("h2", {}, "Archive")), closer("Close archive")),
      h("div", { cls: "menu-list" }, days.map((day) => {
        const score = best["daily:" + day];
        return h("a", { cls: "menu-link", href: day === today ? "?mode=daily" : `?date=${day}` }, day, score != null ? ` · ${score}` : "");
      })));
  }
  function openPacks() {
    dialog("Packs",
      h("header", { cls: "modal-head" }, h("div", {}, h("p", {}, "PACKS"), h("h2", {}, "Chapters")), closer("Close packs")),
      h("div", { cls: "menu-list" }, C.packNames().map((name) => h("a", { cls: "menu-link", href: `?pack=${encodeURIComponent(name)}` }, `${name} · ${C.packChapters(name)}`))));
  }
  function openPack(name) {
    const n = C.packChapters(name);
    if (!n) return openPacks();
    const best = store.get("modeBest", {});
    dialog("Pack",
      h("header", { cls: "modal-head" }, h("div", {}, h("p", {}, "PACK"), h("h2", {}, name)), closer("Close pack")),
      h("div", { cls: "tiles" }, Array.from({ length: n }, (_, i) => {
        const chapterNo = i + 1, score = best[`pack:${name}:${chapterNo}`];
        return h("a", { cls: "tile", href: `?pack=${encodeURIComponent(name)}&chapter=${chapterNo}` }, h("span", { cls: "tile-n" }, String(chapterNo)), h("span", { cls: "tile-t" }, score != null ? String(score) : "···"));
      })));
  }
  const LOOKS = [
    { id: "classic", label: "Classic", open: () => true },
    { id: "gold", label: "Gold", open: () => Object.values(bests()).some((b) => b.score >= 450) },
    { id: "deep", label: "Deep", open: () => Object.keys(bests()).length >= 3 },
    { id: "reef", label: "Reef", open: () => Object.values(bests()).some((b) => (b.results || []).some((r) => r.tier === "krillion")) },
  ];
  function applyLook() {
    const look = store.get("look", "classic");
    for (const item of LOOKS) document.documentElement.classList.toggle("look-" + item.id, item.id === look && item.open());
  }
  function openWardrobe() {
    const chosen = store.get("look", "classic");
    dialog("Wardrobe",
      h("header", { cls: "modal-head" }, h("div", {}, h("p", {}, "WARDROBE"), h("h2", {}, "Looks")), closer("Close wardrobe")),
      h("div", { cls: "menu-list" }, LOOKS.map((item) => {
        const unlocked = item.open();
        return h("button", { type: "button", cls: "menu-link", disabled: !unlocked, onclick: () => { if (!unlocked) return; store.set("look", item.id); applyLook(); } }, unlocked ? `${item.label}${chosen === item.id ? " · on" : ""}` : `${item.label} · locked`);
      })));
  }
  function openLog() {
    const best = bests();
    const tiles = Array.from({ length: C.LAST_GAME }, (_, i) => {
      const n = i + 1, g = store.get(gameKey(n), null), live = g && g.phase !== "intro" && g.phase !== "done", now = !infinite && game.game === n;
      return h("button", { type: "button", cls: `tile${best[n] ? " fin" : ""}${now ? " now" : ""}`, "aria-label": `endless dive ${n}`, onclick() {
        d.close();
        if (infinite) location.href = `?game=${n}`;
        else if (!now) load(n);
      } }, h("span", { cls: "tile-n" }, String(n)), h("span", { cls: "tile-t" }, live ? "RESUME" : best[n] ? String(best[n].score) : now ? "NOW" : "···"));
    });
    tiles.push(h("a", { cls: "tile" + (infinite ? " now" : ""), href: INFINITE_URL, "aria-label": "Play Infinite" }, h("span", { cls: "tile-n" }, "∞"), h("span", { cls: "tile-t" }, "INFINITE")));
    const d = dialog("Dive log",
      h("header", { cls: "modal-head" }, h("div", {}, h("p", {}, "DIVE LOG"), h("h2", {}, "Unlimited")), closer("Close game history")),
      h("p", { cls: "fathom modal-rule" }, h("span", {}, `${Object.keys(best).length}/${C.LAST_GAME} charted`), h("span", { cls: "fathom-depth" }, "replays keep your best")),
      h("div", { cls: "tiles" }, tiles));
  }
  function applyPrefs() {
    document.documentElement.classList.toggle("colorblind", prefs.colorblind);
    root.toggleAttribute("data-low-power", prefs.lowPower);
  }
  function openSettings() {
    const row = (key, label, text) => {
      const b = h("button", { type: "button", role: "switch", cls: "switch", "aria-label": label, onclick() { prefs[key] = !prefs[key]; store.set("prefs", prefs); applyPrefs(); if (key === "lowPower") engine.setLowPower(prefs.lowPower); paint(); } }, h("span"));
      const paint = () => { b.setAttribute("aria-checked", String(prefs[key])); b.firstChild.textContent = prefs[key] ? "ON" : "OFF"; };
      paint();
      return h("div", { cls: "pref" }, h("div", {}, h("p", { cls: "pref-l" }, label), h("p", { cls: "pref-t" }, text)), b);
    };
    dialog("Settings", h("div", { cls: "modal-head end" }, closer("Close settings")),
      row("lowPower", "Low-power mode", "Lighter graphics and fewer background animations."),
      row("colorblind", "Colorblind mode", "Brighter text and more separated tier colors."),
      row("corrections", "Answer corrections", "Preview corrected answers before scoring. Off accepts them immediately."),
      row("clearRejected", "Clear rejected entries", "Empty the answer box after a failed attempt."),
      row("shareLink", "Share link", "Add a link under shared results."));
  }

  // ---- clock --------------------------------------------------------------
  function tick() {
    if (!game) return;
    const now = Date.now();
    if (game.phase === "preview") {
      if (now >= game.previewEndsAt) {
        update({ phase: "answering", answerEndsAt: game.previewEndsAt + ANSWER_MS });
        return render();
      }
      ui.count.textContent = Math.max(0, Math.ceil((game.previewEndsAt - now) / 1000));
    } else if (game.phase === "answering") {
      const left = Math.max(0, game.answerEndsAt - now), hot = left <= 3050;
      ui.digits.textContent = Math.ceil(left / 1000);
      ui.fuse.style.transform = `scaleX(${left / ANSWER_MS})`;
      ui.dock.classList.toggle("hot", hot);
      ui.digits.classList.toggle("hot", hot);
      engine.setUrgency(1 - left / ANSWER_MS);
      if (left <= 0) submit(ui.input.value.trim(), true); // whatever is in the box counts
    }
  }
  setInterval(tick, 100);

  addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.repeat || e.isComposing || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (/^(INPUT|TEXTAREA|SELECT|BUTTON|A)$/.test(e.target.tagName) || document.querySelector("dialog[open]")) return;
    if (game && game.phase === "feedback" && landedCount >= game.results.length) { e.preventDefault(); advance(); }
  });

  // ---- boot ---------------------------------------------------------------
  applyPrefs();
  applyLook();
  engine = window.KEngine.createEngine(document.querySelector(".ds-scene"), {
    tagline: practice ? "PRACTICE" : daily ? "THE DAILY DIVE" : packed ? pack.toUpperCase() : infinite ? "ENDLESS" : "THE ENDLESS DIVE",
    subline: daily ? "7 prompts · same for everyone today" : infinite ? "" : "dive after dive · rarer answers sink deeper",
    lowPower: prefs.lowPower,
    rounds: ROUNDS,
  });
  const asked = Number(params.get("game"));
  if (params.get("mode") === "archive" || params.get("mode") === "packs" || (pack && !params.get("chapter"))) {
    engine.intro();
    document.querySelector(".ds-overlay").append(h("div", { cls: "ds-intro" }, h("div", { cls: "ds-intro-inner" },
      h("button", { cls: "log-launch", type: "button", onclick: openMenu }, "menu"),
      h("a", { cls: "ds-begin-btn", href: LOG_URL }, "ENDLESS DIVE"))));
    if (params.get("mode") === "archive") openArchive();
    else if (params.get("mode") === "packs") openPacks();
    else openPack(pack);
  }
  else load(infinite || daily || packed || practice ? null : Number.isInteger(asked) && asked >= 1 && asked <= C.LAST_GAME ? asked : nextUnstarted());
})();
