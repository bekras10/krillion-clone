// Synthesised sound effects (Web Audio, no samples).
(function () {
  const KEY = "krillion-muted";
  let ac = null;
  let bus = null;
  let muted = false;
  try { muted = localStorage.getItem(KEY) === "1"; } catch {}

  function unlock() {
    if (document.hidden) return;
    if (!ac) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      try { ac = new AC(); } catch { return; }
      bus = ac.createGain();
      bus.gain.value = muted ? 0 : 0.75;
      bus.connect(ac.destination);
    }
    if (ac.state === "suspended") ac.resume().catch(() => {});
  }
  for (const ev of ["pointerdown", "keydown"]) document.addEventListener(ev, unlock, { capture: true, passive: true });
  document.addEventListener("visibilitychange", () => {
    if (ac) (document.hidden ? ac.suspend() : ac.resume()).catch(() => {});
  });

  function envelope(at, attack, peak, dur) {
    const g = ac.createGain();
    g.gain.setValueAtTime(0, at);
    g.gain.linearRampToValueAtTime(peak, at + attack);
    g.gain.exponentialRampToValueAtTime(1e-4, at + attack + dur);
    g.connect(bus);
    return g;
  }
  function filter(type, freq) {
    const f = ac.createBiquadFilter();
    f.type = type;
    f.frequency.value = freq;
    return f;
  }
  function tone({ type = "sine", f0, f1, dur = 0.2, a = 0.005, peak = 0.3, lp, delay = 0 }) {
    const at = ac.currentTime + delay;
    const o = ac.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(f0, at);
    if (f1) o.frequency.exponentialRampToValueAtTime(f1, at + dur);
    const out = envelope(at, a, peak, dur);
    if (lp) o.connect(filter("lowpass", lp)).connect(out);
    else o.connect(out);
    o.start(at);
    o.stop(at + dur + a + 0.05);
  }
  function noise({ dur = 0.3, lp = 1200, hp, peak = 0.25, a = 0.003, delay = 0, to }) {
    const at = ac.currentTime + delay;
    const n = Math.ceil(ac.sampleRate * (dur + 0.1));
    const buf = ac.createBuffer(1, n, ac.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    const src = ac.createBufferSource();
    src.buffer = buf;
    const low = filter("lowpass", lp);
    low.frequency.setValueAtTime(lp, at);
    if (to) low.frequency.exponentialRampToValueAtTime(to, at + dur);
    let tail = src.connect(low);
    if (hp) tail = tail.connect(filter("highpass", hp));
    tail.connect(envelope(at, a, peak, dur));
    src.start(at);
    src.stop(at + dur + 0.1);
  }

  const plunge = () => {
    noise({ dur: 1.1, lp: 2000, to: 240, peak: 0.15 });
    tone({ f0: 110, f1: 48, dur: 1.2, peak: 0.32 });
    tone({ type: "triangle", f0: 784, dur: 0.5, peak: 0.12, lp: 3000 });
    tone({ type: "triangle", f0: 523, dur: 0.75, peak: 0.12, lp: 3000, delay: 0.22 });
  };
  const SFX = {
    begin: plunge,
    descend: plunge,
    submit: () => tone({ f0: 1150, dur: 0.16, a: 0.003, peak: 0.16 }),
    reject() {
      noise({ dur: 0.22, lp: 420, peak: 0.2 });
      tone({ f0: 150, f1: 62, dur: 0.36, peak: 0.22, lp: 700 });
    },
    tierline: () => tone({ type: "triangle", f0: 780, f1: 1560, dur: 0.07, peak: 0.13, lp: 2500 }),
    sink() {
      tone({ f0: 1150, dur: 0.7, a: 0.01, peak: 0.1 });
      noise({ dur: 1.3, lp: 1400, to: 180, peak: 0.16 });
      tone({ f0: 300, f1: 60, dur: 1.3, peak: 0.1 });
    },
    land_small() {
      tone({ f0: 140, f1: 70, dur: 0.25, peak: 0.28, lp: 600 });
      noise({ dur: 0.14, lp: 500, peak: 0.1 });
    },
    land_big() {
      tone({ f0: 80, f1: 45, dur: 0.6, peak: 0.38 });
      noise({ dur: 0.7, lp: 900, to: 200, peak: 0.18, delay: 0.02 });
      tone({ type: "triangle", f0: 523, dur: 0.4, peak: 0.09, delay: 0.15 });
    },
    krillion() {
      tone({ f0: 60, f1: 40, dur: 1.2, peak: 0.34 });
      [784, 988, 1175, 1568].forEach((f0, i) => tone({ type: "triangle", f0, dur: 0.7, peak: 0.15, lp: 3000, delay: i * 0.13 }));
      noise({ dur: 1.4, lp: 2500, hp: 1200, peak: 0.05, delay: 0.3 });
    },
    miss() {
      tone({ f0: 220, f1: 52, dur: 0.7, peak: 0.24 });
      noise({ dur: 0.5, lp: 400, peak: 0.14, delay: 0.05 });
    },
    tick() {
      tone({ f0: 880, dur: 0.07, peak: 0.16 });
      tone({ f0: 880, dur: 0.05, peak: 0.06, delay: 0.12 });
    },
    surface() {
      noise({ dur: 1.6, lp: 300, to: 3000, peak: 0.16 });
      tone({ f0: 80, f1: 600, dur: 1.5, peak: 0.08 });
    },
    blub() {
      const k = 0.85 + 0.45 * Math.random();
      tone({ f0: 260 * k, f1: 720 * k, dur: 0.13, peak: 0.22, lp: 2200 });
      noise({ dur: 0.05, lp: 1800, hp: 700, peak: 0.05 });
    },
  };

  window.KAudio = {
    play(name) {
      if (muted || document.hidden) return;
      unlock();
      if (!ac) return;
      const fire = () => SFX[name]();
      if (ac.state === "running") fire();
      else {
        const t = performance.now();
        ac.resume().then(() => performance.now() - t < 250 && fire()).catch(() => {});
      }
    },
    isMuted: () => muted,
    toggle() {
      muted = !muted;
      try { localStorage.setItem(KEY, muted ? "1" : "0"); } catch {}
      if (bus) bus.gain.value = muted ? 0 : 0.75;
      if (!muted) unlock();
      return muted;
    },
  };
})();
