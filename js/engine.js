// The ocean. Depth is in metres; 1 m = 2 px. `cam` is the depth at the vertical centre of the screen.
(function () {
  const { TIERS, TIER_IDS, ROUNDS } = window.KCore;
  const Art = window.KArt;
  const sfx = (n) => window.KAudio.play(n);

  const STOPS = [[0, "#1d5580"], [150, "#123a5e"], [350, "#0b1526"], [800, "#081020"], [1400, "#050a14"], [2600, "#03070f"], [5200, "#02050b"]]
    .map(([d, c]) => [d, [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16))]);
  const AMBIENT = [
    [60, "light begins to fade", "L"], [200, "most sunlight stops here", "R"], [332, "deepest scuba dive ever — 332m", "R"],
    [385, "sperm whales hunt below here", "L"], [535, "emperor penguins dive this deep", "R"], [660, "pressure: 67x the surface", "L"],
    [800, "siphonophore drift zone", "R"], [1040, "THE MIDNIGHT ZONE", "L", 1], [1240, "anglerfish territory", "R"],
    [1550, "sperm whales duel giant squid here", "L"], [1850, "giant squid territory", "R"], [2150, "colossal squid eyes: football-sized", "L"],
    [2500, "the water is 2°C and utterly black", "R"], [3000, "THE ABYSSAL ZONE", "L", 1], [3800, "the Titanic rests here — 3,800m", "R"],
    [4400, "cusk eels patrol the plain", "L"], [4900, "the abyssal plain stretches out", "R"], [5500, "deeper than most submarines survive", "L"],
    [6000, "THE HADAL ZONE", "R", 1], [6500, "named for Hades. fitting.", "L"], [7000, "the trench floor — a perfect dive ends here", "R", 1],
  ];
  const REST = -45; // camera depth at the surface
  const easeIO = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
  const easeOut = (t) => 1 - (1 - t) ** 3;
  const easeSine = (t) => -(Math.cos(Math.PI * t) - 1) / 2;
  const FALL = {
    plankton: [3400, easeSine], tooclever: [3000, easeIO], schooler: [3000, easeIO],
    rare: [3400, easeIO], deepcut: [4300, easeIO], krillion: [4600, easeIO],
  };
  const lerp = (a, b, t) => a + (b - a) * t;
  const rand = (a, b) => a + Math.random() * (b - a);
  const el = (cls, tag = "div") => Object.assign(document.createElement(tag), { className: cls });

  function waterRGB(d) {
    if (d <= 0) return STOPS[0][1];
    for (let i = 0; i < STOPS.length - 1; i++) {
      const [a, ca] = STOPS[i], [b, cb] = STOPS[i + 1];
      if (d <= b) return ca.map((v, n) => Math.round(lerp(v, cb[n], (d - a) / (b - a))));
    }
    return STOPS[STOPS.length - 1][1];
  }
  const water = (d, a = 1) => `rgba(${waterRGB(d).join()},${a})`;

  function createEngine(host, { tagline, subline, lowPower, rounds = ROUNDS }) {
    host.innerHTML = `
      <div class="ds-stage">
        <canvas class="ds-sea"></canvas>
        <div class="ds-world">
          <div class="ds-surface"><div class="ds-title"></div><div class="ds-tagline"></div><div class="ds-subline"></div></div>
          <img class="ds-floor" alt="">
        </div>
        <canvas class="ds-fore"></canvas>
        <div class="ds-dim"></div><div class="ds-vignette"></div><div class="ds-edge"></div><div class="ds-flash"></div>
        <div class="ds-hud">
          <div class="ds-pod ds-px"><div class="label">DEPTH</div><div class="ds-depth-num">0m</div></div>
          <div class="ds-hud-mid"><div class="ds-dots">${"<i></i>".repeat(rounds)}</div><div class="ds-prompt-count">SURFACE</div></div>
          <div class="ds-pod ds-px ds-score-pod"><div class="label">SCORE</div><div class="ds-score-num">0</div></div>
        </div>
        <div class="ds-mascot" title="a friend"><span class="ds-mascot-sprite"><img alt="krill"></span><span class="ds-blub">blub!</span></div>
        <div class="ds-crt"></div>
      </div>`;
    const $ = (s) => host.querySelector(s);
    const stage = $(".ds-stage"), world = $(".ds-world"), dim = $(".ds-dim"), edge = $(".ds-edge"), flashEl = $(".ds-flash"), crt = $(".ds-crt");
    const mascot = $(".ds-mascot"), krill = mascot.querySelector("img");
    const depthEl = $(".ds-depth-num"), scoreEl = $(".ds-score-num"), dots = [...$(".ds-dots").children], countEl = $(".ds-prompt-count"), vignette = $(".ds-vignette");
    const sea = $(".ds-sea"), fore = $(".ds-fore"), G = sea.getContext("2d"), F = fore.getContext("2d");
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");

    krill.src = Art.url.krillion;
    [..."KRILLION"].forEach((ch, i) => {
      const s = el("", "span");
      s.textContent = ch;
      s.style.animationDelay = i * 0.18 + "s";
      $(".ds-title").append(s);
    });
    $(".ds-tagline").textContent = tagline;
    $(".ds-subline").textContent = subline;
    $(".ds-surface").style.top = "-336px";
    $(".ds-floor").src = Art.floor.toDataURL();
    $(".ds-floor").style.top = "14020px";
    for (const [d, text, side, major] of AMBIENT) {
      const a = el(`ds-amb ${side}${major ? " major" : ""}`);
      const dash = Object.assign(el("dash", "span"), { textContent: "──" });
      side === "L" ? a.append(dash, " " + text) : a.append(text + " ", dash);
      a.style.top = 2 * d - 9 + "px";
      world.append(a);
    }

    // ---- state ----
    let W = 0, H = 0, dead = false, dirty = true;
    let phase = "intro";
    let done = 0;          // rounds finished
    let shownDepth = 0;    // HUD depth
    let shownScore = 0;
    let youDepth = 0;      // depth after the last landed answer
    let roundDepth = 0;    // depth this round started from
    let target = REST, base = REST, cam = REST, lastCam = REST;
    let card = null, tierlines = null, cardTop = 210;
    let sinking = false, sinkD = 0, sinkX = 0, sinkTier = null;
    let swarm = null, swarmMode = null, swarmOut = 0, swarmAt = null;
    let circleAt = null, perch = null, gold = false;
    let lastTick = -1;
    const tweens = [], timers = new Set();
    const bubbles = [], sparks = [], ink = [], snow = [], drift = [];
    const wander = Array.from({ length: 4 }, () => ({ x: rand(0, innerWidth), off: rand(-180, 180), v: rand(14, 34) * (Math.random() < 0.5 ? -1 : 1), s: rand(7, 14), ph: rand(0, 9) }));
    const M = { x: -120, y: 300, rot: 0, bubbleAt: 0, sparkAt: 0 };

    const cx = () => W / 2 - (W < 700 ? 24 : 0);
    const sy = (d) => (d - cam) * 2 + H / 2;
    const toDepth = (y) => cam + (y - H / 2) / 2;
    const cardOffset = () => (H / 2 - cardTop) / 2;
    const later = (fn, ms) => { const t = setTimeout(() => { timers.delete(t); if (!dead) fn(); }, ms); timers.add(t); };
    const tween = (ms, ease, step, end) => tweens.push({ t0: performance.now(), ms, ease, step, end });
    const retrigger = (node, cls) => { node.classList.remove(cls); void node.offsetWidth; node.classList.add(cls); };
    const snapCam = (d) => { target = base = cam = lastCam = d; };
    const fadeOut = (n, ms = 600) => { n.style.transition = `opacity ${ms}ms`; n.style.opacity = "0"; setTimeout(() => n.remove(), ms + 50); };

    // ---- layout ----
    function measure() {
      dirty = false;
      W = host.clientWidth || innerWidth;
      H = host.clientHeight || innerHeight;
      const ratio = Math.min(devicePixelRatio || 1, lowPower ? 1 : 2, Math.sqrt((lowPower ? 1.5e6 : 8.3e6) / Math.max(1, W * H)));
      for (const [c, g] of [[sea, G], [fore, F]]) {
        c.width = Math.floor(W * ratio);
        c.height = Math.floor(H * ratio);
        c.style.width = W + "px";
        c.style.height = H + "px";
        g.setTransform(ratio, 0, 0, ratio, 0, 0);
        g.imageSmoothingEnabled = false;
      }
      const k = (reduced.matches ? 0 : lowPower ? 0.4 : 1) * Math.min((W * H) / 304500, 2.4);
      const fill = (list, n, lo, span, r0, r1, a0, a1) => {
        list.length = Math.min(list.length, n);
        while (list.length < n) list.push({ x: rand(0, W), y: rand(0, H), par: rand(lo, lo + span), r: rand(r0, r1), a: rand(a0, a1), ph: rand(0, 9) });
      };
      fill(snow, Math.round(70 * k), 0.35, 0.5, 0.6, 2, 0.12, 0.37);
      fill(drift, Math.round(26 * k), 1.15, 0.45, 1, 2.8, 0.18, 0.48);
    }
    function fitCard() {
      if (!card) return;
      const dock = document.querySelector(".ds-dock");
      cardTop = Math.max(8, Math.min(W < 700 ? 175 : 210, ((dock ? dock.offsetTop : H) - card.offsetHeight) / 2));
    }

    // ---- HUD ----
    function hud() {
      dots.forEach((n, i) => (n.className = i < done ? "done" : i === done && phase !== "intro" ? "cur" : ""));
      countEl.textContent = phase === "intro" ? "SURFACE" : done >= rounds ? "DIVE COMPLETE" : `PROMPT ${done + 1} OF ${rounds}`;
    }
    function rollScore(to, slam) {
      const from = shownScore, t0 = performance.now(), ms = slam ? 1100 : 700;
      shownScore = to;
      const step = (t) => {
        if (dead || shownScore !== to) return;
        const k = Math.min((t - t0) / ms, 1), e = 1 - (1 - k) ** 4;
        scoreEl.textContent = Math.round(from + (to - from) * (slam && e < 0.9 ? e * 1.06 : e));
        if (k < 1) return requestAnimationFrame(step);
        scoreEl.textContent = to;
        if (slam) { scoreEl.classList.add("slam"); setTimeout(() => scoreEl.classList.remove("slam"), 520); }
      };
      requestAnimationFrame(step);
    }

    // ---- effects ----
    const shake = () => retrigger(stage, "ds-shake");
    const zap = () => retrigger(crt, "zap");
    function flash(color, times, ms) {
      flashEl.style.transition = "none";
      flashEl.style.background = color;
      flashEl.style.opacity = ".42";
      requestAnimationFrame(() => requestAnimationFrame(() => {
        flashEl.style.transition = `opacity ${ms}ms ease-out`;
        flashEl.style.opacity = "0";
      }));
      if (times > 1) later(() => flash(color, times - 1, ms), ms * 2.1);
    }
    function spotlight(x, y, r = 66) {
      dim.style.background = `radial-gradient(circle at ${x}px ${y}px, transparent ${r}px, rgba(2,4,10,.72) ${r + 90}px, rgba(2,4,10,.96) ${r + 260}px)`;
    }
    function bubble(x, y, r, col = "200,235,255", slow) {
      if (bubbles.length < 90) bubbles.push({ x: x + rand(-3, 3), d: toDepth(y), r, v: slow ? rand(5, 11) : rand(14, 32), ph: rand(0, 9), life: 4, col });
    }
    const murk = (x, y) => bubble(x, y, rand(1.2, 3), "143,163,196", true);
    function burst(x, y, color, n, k) {
      for (let i = 0; i < n && sparks.length < 260; i++) {
        const a = rand(0, Math.PI * 2), v = rand(30, 160) * k;
        sparks.push({ x, d: toDepth(y), vx: Math.cos(a) * v, vd: (Math.sin(a) * v) / 2, r: rand(1.5, 4), life: rand(0.6, 1.4), t: 0, color });
      }
    }
    function squirt(x, y, n) {
      for (let i = 0; i < n && ink.length < 30; i++) {
        const a = rand(0, Math.PI * 2), v = rand(6, 60);
        ink.push({ x, d: toDepth(y), vx: Math.cos(a) * v, vd: (Math.sin(a) * v) / 2, r: rand(12, 44), life: rand(1.2, 2.2), t: 0 });
      }
    }
    function schoolRush(ms) {
      for (let i = 0; i < (W < 700 ? 8 : 11); i++) {
        const f = Object.assign(el("ds-swarm-fish", "img"), { src: Art.url.schooler, alt: "" });
        stage.append(f);
        const ltr = i % 2 === 0, x0 = ltr ? -70 : W + 70, x1 = ltr ? W + 70 : -70, s = ltr ? 1 : -1, y = 0.42 * H + rand(-130, 130);
        const delay = 110 * i, duration = rand(1300, 2000);
        f.animate([
          { transform: `translate(${x0}px,${y}px) scaleX(${s})` },
          { transform: `translate(${W / 2}px,${0.42 * H + rand(-30, 30)}px) scaleX(${s}) rotate(${rand(-14, 14)}deg)`, offset: 0.5 },
          { transform: `translate(${x1}px,${y + rand(-60, 60)}px) scaleX(${s})` },
        ], { duration, delay, easing: "cubic-bezier(.45,.05,.55,.95)", fill: "both" });
        setTimeout(() => f.remove(), Math.min(delay + duration + 100, ms + 1400));
      }
    }

    // ---- mascot ----
    let moodTimer = null;
    function mood(cls, ms) {
      krill.classList.remove("celebrate", "faint", "sad", "roll");
      void krill.offsetWidth;
      if (cls) krill.classList.add(cls);
      clearTimeout(moodTimer);
      if (cls && ms) moodTimer = setTimeout(() => krill.classList.remove(cls), ms);
    }
    function gild(quiet) {
      gold = true;
      krill.src = Art.url.gold;
      mascot.classList.add("gold");
      if (quiet) return;
      retrigger(mascot, "gilding");
      later(() => mascot.classList.remove("gilding"), 1200);
      burst(M.x, M.y, "#ffd166", 16, 0.7);
      for (let i = 0; i < 12; i++) burst(M.x + rand(-18, 18), M.y + rand(-18, 18), ["#ffd166", "#ffe9a8", "#ff5d8f", "#4de3ff"][i % 4], 1, 0.3);
    }
    function ungild() { gold = false; krill.src = Art.url.krillion; mascot.classList.remove("gold", "gilding"); }
    function unperch() { perch = null; mascot.classList.remove("perched"); }
    mascot.addEventListener("pointerdown", (e) => { if (document.activeElement?.matches(".ds-input")) e.preventDefault(); });
    mascot.addEventListener("mousedown", (e) => { if (document.activeElement?.matches(".ds-input")) e.preventDefault(); });
    mascot.addEventListener("click", () => {
      sfx("blub");
      mood("roll", 900);
      retrigger($(".ds-blub"), "show");
      for (let i = 0; i < 6; i++) bubble(M.x + rand(-16, 26), M.y - 16, rand(1, 4));
      burst(M.x, M.y, gold ? "#ffd166" : "#ff5d8f", 10, 0.5);
    });
    let trailAt = 0;
    const trail = (e) => {
      const now = performance.now();
      if (reduced.matches || cam <= 550 || now - trailAt < 50 || sparks.length > 250) return;
      trailAt = now;
      sparks.push({ x: e.clientX + rand(-6, 6), d: toDepth(e.clientY) + rand(-4, 4), vx: rand(-14, 14), vd: rand(-5, 5), r: 1.6, life: 0.9, t: 0, color: "#4de3ff" });
    };
    host.addEventListener("pointermove", trail);

    // ---- world furniture ----
    function dropTierlines(now) {
      tierlines?.forEach((t) => (now ? t.node.remove() : fadeOut(t.node)));
      tierlines = null;
    }
    function layTierlines() {
      dropTierlines(true);
      tierlines = TIER_IDS.map((id, i) => {
        const d = roundDepth + TIERS[id].score * 10, node = el("ds-tierline");
        node.style.top = 2 * d + "px";
        node.style.setProperty("--tc", `var(--tier-${id})`);
        node.innerHTML = `<div class="tag"><img src="${Art.url[id]}" alt="">${TIERS[id].name.toUpperCase()} · ${TIERS[id].score}</div>`;
        node.style.opacity = "0";
        world.append(node);
        requestAnimationFrame(() => { node.style.transition = `opacity .55s ease-out ${i * 90}ms`; node.style.opacity = "1"; });
        return { d, node, id, passed: false };
      });
    }
    function placeCard(round, text, delay = 0) {
      card?.remove();
      card = el("ds-card ds-px");
      card.style.top = 2 * roundDepth + "px";
      if (delay) card.style.animationDelay = delay + "s";
      card.innerHTML = `<div class="rnd">PROMPT ${round + 1} OF ${rounds}</div><div class="prompt"></div><div class="hint">▼ rarer answers sink deeper ▼</div>`;
      card.querySelector(".prompt").textContent = text;
      world.append(card);
      fitCard();
    }
    function banner(o, d) {
      tierlines?.forEach((t) => { if (t.id === o.tier) { t.node.style.transition = "opacity .5s"; t.node.style.opacity = "0"; } });
      const n = el("ds-landed" + (o.tier ? "" : " miss"));
      n.style.top = 2 * d + "px";
      n.style.setProperty("--tc", o.tier ? `var(--tier-${o.tier})` : "var(--tier-miss)");
      n.innerHTML = `${o.tier ? `<img class="icon" src="${Art.url[o.tier]}" alt="">` : ""}<div class="tname">${o.tier ? TIERS[o.tier].name.toUpperCase() : "NOTHING LANDED"}</div><div class="tans"></div><div class="tpts"><b>+${o.points} PTS</b>${o.points ? ` · sink ${(o.points * 10).toLocaleString("en-US")}m` : ""}</div><div class="tsub"></div>`;
      n.querySelector(".tans").textContent = o.text ? `“${o.text}”` : "—";
      n.querySelector(".tsub").textContent = o.sub;
      world.append(n);
      return n;
    }
    function clearWorld() {
      world.querySelectorAll(".ds-landed,.ds-card,.ds-tierline,.ds-chip").forEach((n) => n.remove());
      card = tierlines = swarm = swarmMode = swarmAt = circleAt = null;
      swarmOut = 0;
      sinking = false;
      world.classList.remove("ds-reveal");
      dim.classList.remove("on");
      tweens.length = 0;
      unperch();
    }

    // ---- drawing: sea ----
    function tile(img, d0, d1, alpha) {
      const y0 = sy(d0), y1 = sy(d1);
      if (y1 < -60 || y0 > H + 60) return;
      const h = (W * img.height) / img.width;
      G.save();
      G.globalAlpha = alpha;
      G.beginPath();
      G.rect(0, y0, W, y1 - y0);
      G.clip();
      for (let y = y0 + Math.floor(Math.max(0, -y0) / h) * h; y < Math.min(y1, H); y += h) G.drawImage(img, 0, y, W, h + 1);
      G.restore();
      const fade = (y, d, up) => {
        const g = G.createLinearGradient(0, y, 0, y + 150);
        g.addColorStop(up ? 0 : 1, water(d, 0));
        g.addColorStop(up ? 1 : 0, water(d, alpha));
        G.fillStyle = g;
        G.fillRect(0, y, W, 150);
      };
      if (y0 > -150 && y0 < H) fade(y0, d0, false);
      if (y1 > 0 && y1 < H + 150) fade(y1 - 150, d1, true);
    }
    function fishShape(x, y, s, dir) {
      G.beginPath();
      G.ellipse(x, y, s, 0.45 * s, 0, 0, 7);
      G.moveTo(x - dir * s, y);
      G.lineTo(x - dir * s * 1.7, y - 0.5 * s);
      G.lineTo(x - dir * s * 1.7, y + 0.5 * s);
      G.closePath();
      G.fill();
    }
    const inView = (d, m) => sy(d) > -m && sy(d) < H + m;
    function life(t, dt) {
      const ink2 = "rgba(4,9,18,0.85)";
      G.fillStyle = ink2;
      if (inView(85, 80)) for (let i = 0; i < 9; i++) fishShape(((26 * t + 46 * i + i * i * 7) % (W + 360)) - 180, sy(85) + 12 * Math.sin(2 * t + i) + (i % 3) * 14, 8, 1);
      if (inView(800, 120)) for (let i = 0; i < 22; i++) {
        G.fillStyle = `rgba(77,227,255,${Math.max(0.06, 0.25 + 0.2 * Math.sin(3 * t + i))})`;
        G.beginPath();
        G.arc(0.12 * W + 0.034 * W * i, sy(800) + 22 * Math.sin(0.7 * t + 0.55 * i), 2.2, 0, 7);
        G.fill();
      }
      if (inView(980, 80)) for (let i = 0; i < 6; i++) {
        const x = ((14 * t + 110 * i) % (W + 200)) - 100, y = sy(980) + 20 * Math.sin(t + 2 * i) + 8 * i;
        G.fillStyle = ink2;
        fishShape(x, y, 5, -1);
        G.fillStyle = `rgba(232,241,255,${0.25 + 0.25 * Math.sin(5 * t + i)})`;
        G.fillRect(x - 1, y - 1, 2, 2);
      }
      if (inView(3800, 160)) { // a broken liner
        G.save();
        G.translate(W / 2, sy(3800));
        G.rotate(0.06);
        G.fillStyle = "rgba(4,9,18,0.9)";
        G.fillRect(-110, -8, 140, 22);
        G.beginPath(); G.moveTo(-110, -8); G.lineTo(-132, 14); G.lineTo(-110, 14); G.fill();
        for (let i = 0; i < 3; i++) G.fillRect(-92 + 34 * i, -22, 8, 14);
        G.fillRect(58, -4, 60, 18);
        G.restore();
      }
      if (inView(4400, 80)) for (let i = 0; i < 8; i++) {
        G.fillStyle = `rgba(255,93,143,${Math.max(0, 0.15 + 0.2 * Math.sin(4 * t + 3 * i))})`;
        G.fillRect((0.13 * i + 0.05) * W + 14 * Math.sin(0.8 * t + 2 * i), sy(4400) + 18 * Math.sin(1.3 * t + i) + (i % 3) * 10, 2, 2);
      }
      G.fillStyle = "rgba(4,9,18,0.7)";
      for (const f of wander) {
        f.x += f.v * dt;
        if (f.v > 0 ? f.x > W + 60 : f.x < -60) { f.x = f.v > 0 ? -60 : W + 60; f.off = rand(-200, 200); }
        if (cam + f.off > 20) fishShape(f.x, sy(cam + f.off) + 10 * Math.sin(t + f.ph), f.s, Math.sign(f.v));
      }
    }
    const wave = (x, t, y) => y + 3 * Math.sin(0.02 * x + 1.6 * t) + 2.4 * Math.sin(0.011 * x - t);
    function drawSea(t, dt) {
      const g = G.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, water(cam - H / 4));
      g.addColorStop(0.5, water(cam));
      g.addColorStop(1, water(cam + H / 4));
      G.fillStyle = g;
      G.fillRect(0, 0, W, H);
      tile(Art.top, 40, 470, 0.45);
      tile(Art.mid, 480, 2620, 0.5);
      tile(Art.trench, 2950, 7060, 0.55);
      const y = sy(0);
      if (y > -40) {
        const h = (W * Art.sky.height) / Art.sky.width, top = y + 6 - h;
        if (top > 0) { G.fillStyle = Art.skyTop; G.fillRect(0, 0, W, top + 1); }
        G.drawImage(Art.sky, 0, top, W, h);
        G.beginPath();
        G.moveTo(0, y + 30);
        for (let x = 0; x <= W + 8; x += 8) G.lineTo(x, wave(x, t, y));
        G.lineTo(W + 8, y + 30);
        G.fillStyle = water(0);
        G.fill();
        G.beginPath();
        for (let x = 0; x <= W + 8; x += 8) G.lineTo(x, wave(x, t, y));
        G.strokeStyle = "rgba(232,241,255,.6)";
        G.lineWidth = 2;
        G.stroke();
      }
      drawSpecks(G, snow, "200,220,255", 7.2, 9, 0.6, t, dt);
      life(reduced.matches ? 0 : t, dt);
    }
    function drawSpecks(ctx, list, rgb, rise, sway, freq, t, dt) {
      const moved = (cam - lastCam) * 2;
      for (const p of list) {
        p.y -= moved * p.par - rise * dt;
        p.x += sway * Math.sin(freq * t + p.ph) * dt;
        if (p.y > H + 12) p.y -= H + 24; else if (p.y < -12) p.y += H + 24;
        if (p.x > W + 12) p.x = -12; else if (p.x < -12) p.x = W + 12;
        ctx.fillStyle = `rgba(${rgb},${p.a})`;
        ctx.fillRect(p.x, p.y, p.r, p.r);
      }
    }

    // ---- drawing: foreground ----
    function drawFore(t, dt) {
      F.clearRect(0, 0, W, H);
      drawSpecks(F, drift, "220,235,255", 12, 13.2, 0.5, t, dt);
      if (sinking) {
        const x = cx() + sinkX, y = sy(sinkD), g = F.createRadialGradient(x, y - 32, 6, x, y - 32, 80);
        g.addColorStop(0, "rgba(77,227,255,.14)");
        g.addColorStop(1, "rgba(77,227,255,0)");
        F.fillStyle = g;
        F.fillRect(x - 80, y - 112, 160, 160);
        if (sinkTier === "schooler")
          [[-64, -26], [-88, 10], [64, -18], [88, 18], [-40, 34], [44, 38]].forEach(([dx, dy], i) => {
            F.save();
            F.translate(x + dx, y + dy + 6 * Math.sin(4 * t + i));
            F.scale(dx > 0 ? -1 : 1, 1);
            F.drawImage(Art.sprites.schooler, -16, -16, 32, 32);
            F.restore();
          });
      }
      if (swarm) {
        const x = swarmMode === "follow" && sinking ? cx() + sinkX : swarmAt ? swarmAt.x : cx();
        const y = swarmMode === "follow" && sinking ? sy(sinkD) : swarmAt ? sy(swarmAt.d) : H / 2;
        const k = (swarmMode === "hold" ? 0.62 : 1) * (1 + 7 * swarmOut);
        F.globalAlpha = Math.max(0, 0.92 - 1.15 * swarmOut);
        for (const s of swarm) {
          const a = s.ang + t * s.w, dir = -Math.sin(a) * s.w > 0 ? -1 : 1; // sprite faces left
          F.save();
          F.translate(x + Math.cos(a) * s.rad * k * 1.12, y + Math.sin(a) * s.rad * k * 0.62 + 4 * Math.sin(2.2 * t + s.ph));
          F.scale(dir, 1);
          F.drawImage(Art.sprites.krillion, -s.s / 2, -s.s / 2, s.s, s.s);
          F.restore();
        }
        F.globalAlpha = 1;
      }
      F.lineWidth = 1.2;
      for (let i = bubbles.length - 1; i >= 0; i--) {
        const b = bubbles[i];
        b.d -= b.v * dt;
        b.life -= dt;
        const y = sy(b.d);
        if (b.life <= 0 || y < -30 || y > H + 60) { bubbles.splice(i, 1); continue; }
        F.strokeStyle = `rgba(${b.col},${Math.min(0.7, 0.5 * b.life)})`;
        F.beginPath();
        F.arc(b.x + 3 * Math.sin(3 * t + b.ph), y, b.r, 0, 7);
        F.stroke();
      }
      for (let i = ink.length - 1; i >= 0; i--) {
        const p = ink[i];
        p.t += dt;
        const k = p.t / p.life;
        if (k >= 1) { ink.splice(i, 1); continue; }
        p.vx *= 1 - 1.6 * dt; p.vd *= 1 - 1.6 * dt;
        p.x += p.vx * dt; p.d += p.vd * dt;
        const y = sy(p.d), r = p.r * (0.4 + k), g = F.createRadialGradient(p.x, y, 0, p.x, y, r);
        g.addColorStop(0, "rgba(60,4,14,.95)");
        g.addColorStop(1, "rgba(20,0,6,0)");
        F.globalAlpha = 0.55 * (1 - k);
        F.fillStyle = g;
        F.fillRect(p.x - r, y - r, 2 * r, 2 * r);
      }
      for (let i = sparks.length - 1; i >= 0; i--) {
        const p = sparks[i];
        p.t += dt;
        if (p.t > p.life) { sparks.splice(i, 1); continue; }
        p.x += p.vx * dt; p.d += p.vd * dt;
        p.vx *= 1 - 2.4 * dt; p.vd = p.vd * (1 - 2.4 * dt) - 8 * dt;
        F.globalAlpha = 1 - p.t / p.life;
        F.fillStyle = p.color;
        F.fillRect(p.x - p.r / 2, sy(p.d) - p.r / 2, p.r, p.r);
      }
      F.globalAlpha = 1;
      ruler();
    }
    function ruler() {
      const x = W - 14, top = Math.max(0, sy(0)), you = sy(youDepth);
      const seg = (x0, y0, x1, y1) => { F.beginPath(); F.moveTo(x0, y0); F.lineTo(x1, y1); F.stroke(); };
      F.strokeStyle = "rgba(125,147,184,.55)";
      F.lineWidth = 2;
      F.font = "13px VT323, monospace";
      F.textAlign = "right";
      if (top < H) seg(x, top, x, H);
      for (let d = Math.max(0, 10 * Math.floor((cam - H / 4) / 10)); d <= cam + H / 4; d += 10) {
        const y = sy(d), len = d % 100 === 0 ? 16 : d % 50 === 0 ? 10 : 5;
        seg(x - len, y, x, y);
        if (d % 100 === 0 && !(done > 0 && Math.abs(y - you) < 14)) {
          F.fillStyle = "rgba(125,147,184,.95)";
          F.fillText(d === 0 ? "0m" : `-${d.toLocaleString("en-US")}m`, x - len - 5, y + 4);
        }
      }
      if (done > 0 && you > -20 && you < H + 20) {
        F.fillStyle = "#ff5d8f";
        F.beginPath(); F.moveTo(x + 4, you); F.lineTo(x + 12, you - 5); F.lineTo(x + 12, you + 5); F.fill();
        F.strokeStyle = "rgba(255,93,143,.85)";
        seg(x - 20, you, x + 4, you);
        F.font = "12px VT323, monospace";
        F.fillText("YOU", x - 24, you + 4);
      }
    }
    function drawMascot(t, dt) {
      if (perch && !perch.isConnected) unperch();
      let to;
      if (circleAt) to = [circleAt.x + 44 * Math.cos(1.5 * t) * (1 + 3.5 * swarmOut), sy(circleAt.d) + 24 * Math.sin(1.5 * t) * (1 + 3.5 * swarmOut), 18 * Math.sin(1.5 * t)];
      else if (perch) {
        const r = perch.getBoundingClientRect();
        to = [r.left + r.width / 2, r.top + r.height / 2, 0];
        mascot.classList.add("perched");
      } else to = {
        intro: [0.72 * W, sy(0) + 105, 0],
        plunge: [Math.min(cx() + 95, W - 44), sy(sinkD) - 14, 24],
        landed: [0.16 * W, 0.28 * H, -8],
        round: [48, H - 168, 0],
        finale: [0.82 * W, 0.16 * H, -6],
      }[phase] || [0.72 * W, 0.4 * H, 6];
      const k = 1 - Math.exp((circleAt ? -4.6 : perch ? -3.4 : -2.6) * dt);
      M.x += (to[0] - M.x) * k; M.y += (to[1] - M.y) * k; M.rot += (to[2] - M.rot) * k;
      const bob = reduced.matches ? 0 : Math.sin(1.7 * t) * (perch ? 3 : 6), half = mascot.offsetWidth / 2;
      mascot.style.transform = `translate3d(${M.x - half}px,${M.y - half + bob}px,0) rotate(${M.rot + Math.sin(1.1 * t) * (perch ? 1.5 : 4)}deg)`;
      if (reduced.matches) return;
      if (t > M.bubbleAt) { M.bubbleAt = t + rand(2.2, 3.2); bubble(M.x + 20, M.y + bob - 8, rand(1.5, 3.5)); }
      if (gold && t - M.sparkAt > 0.55 && sparks.length < 200) {
        M.sparkAt = t;
        sparks.push({ x: M.x + rand(-10, 10), d: toDepth(M.y + bob + rand(-4, 12)), vx: rand(-10, 10), vd: rand(-7, 3), r: rand(1.2, 2.8), life: rand(0.6, 1.1), t: 0, color: Math.random() < 0.5 ? "#ffd166" : "#ffe9a8" });
      }
    }

    // ---- loop ----
    let prev = null, raf = 0;
    function frame(now) {
      if (dead) return;
      raf = requestAnimationFrame(frame);
      const busy = tweens.length || phase === "plunge" || Math.abs(target - base) > 0.1;
      if (prev !== null && now - prev < (busy && !lowPower ? 0 : 1000 / 31)) return; // idle water runs at 30fps
      const dt = prev === null ? 0 : Math.min(0.1, (now - prev) / 1000), t = now / 1000;
      prev = now;
      if (dirty) measure();
      const before = cardOffset();
      if (card && (phase === "round" || phase === "descend")) fitCard();
      const moved = cardOffset() - before;
      if (moved) { base += moved; cam += moved; if (phase === "round") target += moved; }
      for (let i = tweens.length - 1; i >= 0; i--) {
        const w = tweens[i];
        if (!w) continue;
        const k = (now - w.t0) / w.ms;
        if (k >= 1) { tweens.splice(i, 1); w.step(w.ease(1)); w.end?.(); }
        else w.step(w.ease(Math.max(0, k)));
      }
      base += (target - base) * (1 - Math.exp(-6 * dt));
      lastCam = cam;
      cam = base + (reduced.matches ? 0 : 2.2 * Math.sin(0.45 * t));
      world.style.transform = `translate3d(0,${H / 2 - 2 * cam}px,0)`;
      const label = Math.round(shownDepth).toLocaleString("en-US") + "m";
      if (depthEl.textContent !== label) depthEl.textContent = label;
      vignette.style.opacity = Math.min(0.72, 0.25 + Math.max(0, cam) / 2400).toFixed(3);
      drawSea(t, dt);
      drawFore(t, dt);
      drawMascot(t, dt);
    }
    const onResize = () => (dirty = true);
    addEventListener("resize", onResize);
    const onShow = () => (prev = null);
    document.addEventListener("visibilitychange", onShow);
    measure();
    hud();
    raf = requestAnimationFrame(frame);

    // ---- the plunge ----
    function plunge(o, onLanded) {
      if (o.tier) layTierlines();
      phase = "plunge";
      sinkTier = o.tier;
      world.classList.add("ds-reveal");
      if (card) {
        const c = card;
        card = null;
        burst(cx(), sy(roundDepth + 60), "#4de3ff", 12, 0.6);
        c.classList.add("gone");
        setTimeout(() => c.remove(), 650);
      }
      if (!o.tier) return missed(o, onLanded);

      const from = roundDepth + 90, to = roundDepth + TIERS[o.tier].score * 10, hudFrom = shownDepth, [ms, ease] = FALL[o.tier];
      const chip = el("ds-chip ds-px");
      chip.style.setProperty("--cc", `var(--tier-${o.tier})`);
      chip.textContent = `“${o.text.toUpperCase()}”`;
      world.append(chip);
      sinkD = from;
      sinkX = 0;
      sinking = true;
      sfx("sink");
      if (o.tier === "plankton") mood("sad", ms + 800);
      else if (o.tier === "tooclever") { flash("rgba(255,159,67,.7)", 3, 130); shake(); mood("faint", 2400); schoolRush(ms); }
      else if (o.tier === "rare") { flash("rgba(255,82,82,.4)", 1, 220); squirt(cx(), sy(from), 10); }
      else if (o.tier === "deepcut") { spotlight(cx(), sy(from)); dim.classList.add("on"); }
      else if (o.tier === "krillion") {
        flash("rgba(255,209,102,.45)", 1, 180);
        chip.classList.add("gold");
        swarmMode = "follow";
        swarmOut = 0;
        swarm = Array.from({ length: W < 700 ? 14 : 20 }, () => ({ ang: rand(0, 6.28), rad: rand(30, 78), w: rand(0.7, 2.2) * (Math.random() < 0.5 ? -1 : 1), ph: rand(0, 9), s: rand(15, 28) }));
      }
      tween(ms, ease, (k) => {
        sinkD = lerp(from, to, k);
        let rot;
        if (o.tier === "plankton") { sinkX = 36 * Math.sin(7 * k) * (1 - 0.25 * k); rot = 0.55 * sinkX; }
        else if (o.tier === "tooclever") { sinkX = 7 * Math.sin(42 * k) + rand(-2, 2); rot = rand(-3, 3); }
        else if (o.tier === "krillion") { sinkX = 26 * Math.sin(24 * k) * (1 - k); rot = 0.5 * sinkX; }
        else { sinkX = 14 * Math.sin(16 * k) * (1 - k); rot = 0.4 * sinkX; }
        chip.style.transform = `translate3d(calc(-50% + ${sinkX}px),${2 * sinkD}px,0) rotate(${rot}deg)`;
        target = sinkD + 30;
        if (o.tier !== "krillion") shownDepth = lerp(hudFrom, to, k); // a krillion keeps its depth secret until it lands
        const x = cx() + sinkX, y = sy(sinkD), p = Math.random();
        if (o.tier === "plankton") p < 0.25 && murk(x + rand(-30, 30), y);
        else if (o.tier === "rare") p < 0.09 && squirt(x + rand(-20, 20), y - 10, 3);
        else if (o.tier === "krillion") p < 0.5 && bubble(x + rand(-30, 30), y, rand(1.5, 3.5));
        else if (o.tier === "deepcut") { spotlight(x, y); p < 0.3 && bubble(x + rand(-20, 20), y, rand(1, 3)); }
        else p < 0.6 && bubble(x + rand(-34, 34), y + rand(-8, 4), rand(1.5, 4));
        tierlines?.forEach((l) => {
          if (l.passed || sinkD <= l.d - 4) return;
          l.passed = true;
          l.node.classList.add("passed");
          sfx("tierline");
          if (l.id !== o.tier) burst(cx(), sy(l.d), TIERS[l.id].hex, 7, 0.5);
        });
      }, () => {
        sinking = false;
        chip.remove();
        landed(o, to, onLanded);
      });
    }
    function missed(o, onLanded) {
      const d = roundDepth + 40;
      sinkD = d;
      shake(); zap(); sfx("miss");
      flash("rgba(61,79,110,.5)", 1, 200);
      mood("sad", 2600);
      later(() => {
        banner(o, d);
        youDepth = shownDepth = roundDepth;
        done++;
        target = d + 30;
        rollScore(o.total, false);
        phase = "landed";
        hud();
        later(() => world.classList.remove("ds-reveal"), 900);
        onLanded();
      }, 900);
    }
    function landed(o, d, onLanded) {
      phase = "landed";
      sfx(o.tier === "krillion" ? "krillion" : o.tier === "plankton" || o.tier === "tooclever" ? "land_small" : "land_big");
      const n = banner(o, d), x = cx(), y = sy(d), hex = TIERS[o.tier].hex;
      youDepth = d;
      done++;
      target = d + 30;
      if (o.tier !== "krillion") { shownDepth = d; rollScore(o.total, false); }
      if (o.tier === "plankton") burst(x, y, hex, 8, 0.4);
      else if (o.tier === "tooclever") { flash("rgba(255,159,67,.6)", 2, 130); shake(); burst(x, y, hex, 18, 0.7); }
      else if (o.tier === "schooler") burst(x, y, hex, 22, 0.8);
      else if (o.tier === "rare") { squirt(x, y, 22); burst(x, y, hex, 26, 0.9); shake(); flash("rgba(255,82,82,.45)", 1, 240); }
      else if (o.tier === "deepcut") { spotlight(x, y, 200); burst(x, y, hex, 18, 0.7); later(() => dim.classList.remove("on"), 2300); }
      else {
        swarmMode = "hold";
        swarmAt = circleAt = { x, d };
        n.classList.add("perched");
        flash("rgba(255,209,102,.35)", 1, 220);
        mood("celebrate", 1250);
        later(() => {
          gild();
          tween(1500, easeOut, (k) => (swarmOut = k), () => { swarm = swarmMode = null; swarmOut = 0; });
          rollScore(o.total, true);
          later(() => { // depth gauge cranks down in eight clicks
            const a = shownDepth;
            for (let i = 1; i <= 8; i++) later(() => { shownDepth = i === 8 ? d : Math.round(a + (d - a) * (1 - (1 - i / 8) ** 2)); retrigger(depthEl, "crank"); }, i * 110);
          }, 350);
          later(() => { circleAt = null; if (phase === "landed") perch = n.querySelector(".icon"); }, 900);
        }, 1000);
      }
      hud();
      dropTierlines();
      world.classList.remove("ds-reveal");
      onLanded();
    }

    return {
      intro() {
        clearWorld();
        ungild();
        youDepth = done = shownDepth = shownScore = roundDepth = 0;
        scoreEl.textContent = "0";
        phase = "intro";
        target = REST;
        hud();
      },
      descend(round, text, ms = 2400) {
        dropTierlines();
        world.classList.remove("ds-reveal");
        dim.classList.remove("on");
        unperch();
        circleAt = null;
        shownDepth = youDepth;
        world.querySelectorAll(".ds-landed").forEach((n) => fadeOut(n));
        roundDepth = youDepth;
        placeCard(round, text, 0.45);
        phase = "descend";
        zap();
        hud();
        const from = target;
        tween(ms, easeIO, (k) => (target = lerp(from, roundDepth + cardOffset(), k)), () => { phase = "round"; hud(); });
      },
      // rebuild the scene part-way through a dive (page reload)
      restore(round, text, results) {
        clearWorld();
        done = results.length;
        results.some((r) => r.tier === "krillion") ? gild(true) : ungild();
        shownScore = results.reduce((s, r) => s + r.score, 0);
        youDepth = shownDepth = roundDepth = shownScore * 10;
        scoreEl.textContent = shownScore;
        phase = "round";
        if (text) placeCard(round, text);
        snapCam(roundDepth + cardOffset());
        hud();
      },
      plunge,
      showLanded(o) {
        card?.remove();
        card = null;
        const d = roundDepth + (o.tier ? o.points * 10 : 40), n = banner(o, d);
        if (o.tier === "krillion") { gild(true); n.classList.add("perched"); perch = n.querySelector(".icon"); }
        youDepth = shownDepth = o.tier ? d : roundDepth;
        done++;
        shownScore = o.total;
        scoreEl.textContent = o.total;
        snapCam(d + 30);
        phase = "landed";
        hud();
      },
      finale() {
        clearWorld();
        phase = "finale";
        const from = target;
        tween(Math.min(9000, Math.max(2500, 3 * from)), easeOut, (k) => (target = lerp(from, REST, k)));
        sfx("surface");
        hud();
      },
      setUrgency(u) {
        edge.classList.toggle("danger", u > 0.8);
        const n = u > 0.8 && u < 1 ? Math.ceil((1 - u) * 15) : -1;
        if (n !== lastTick && n !== -1) sfx("tick");
        lastTick = n;
      },
      typeFx(x, y) {
        bubble(x, y + rand(4, 12), rand(1, 3));
        if (Math.random() < 0.3) bubble(x + rand(-8, 8), y + rand(2, 10), rand(1, 2.6));
      },
      submitFx(r) {
        zap();
        sfx("submit");
        for (let i = 0; i < 12; i++) bubble(r.left + rand(0, r.width), r.top + rand(0, r.height), rand(2, 5));
        edge.classList.remove("danger");
      },
      rejectFx() {
        zap();
        sfx("reject");
        murk(cx() + rand(-40, 40), H - 120);
        murk(cx() + rand(-40, 40), H - 130);
      },
      setLowPower(v) { lowPower = v; snow.length = drift.length = 0; dirty = true; },
      destroy() {
        dead = true;
        cancelAnimationFrame(raf);
        timers.forEach(clearTimeout);
        removeEventListener("resize", onResize);
        document.removeEventListener("visibilitychange", onShow);
        host.removeEventListener("pointermove", trail);
        host.innerHTML = "";
      },
    };
  }
  window.KEngine = { createEngine };
})();
