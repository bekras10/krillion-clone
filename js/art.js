// Original pixel art, drawn procedurally at low resolution and scaled up hard-edged.
(function () {
  const rnd = window.KCore.mulberry(4242);
  const R = (a, b) => a + rnd() * (b - a);

  function px(w, h, draw) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const g = c.getContext("2d");
    const p = {
      g, w, h,
      dot(x, y, col, s = 1) { g.fillStyle = col; g.fillRect(Math.round(x), Math.round(y), s, s); },
      rect(x, y, rw, rh, col) { g.fillStyle = col; g.fillRect(Math.round(x), Math.round(y), Math.round(rw), Math.round(rh)); },
      ell(cx, cy, rx, ry, col) {
        g.fillStyle = col;
        for (let y = Math.ceil(cy - ry); y <= cy + ry; y++) {
          const half = rx * Math.sqrt(Math.max(0, 1 - ((y - cy) / ry) ** 2));
          const x0 = Math.round(cx - half);
          g.fillRect(x0, y, Math.max(1, Math.round(cx + half) - x0), 1);
        }
      },
      line(x0, y0, x1, y1, col, s = 1) {
        const n = Math.max(1, Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))));
        for (let i = 0; i <= n; i++) p.dot(x0 + ((x1 - x0) * i) / n, y0 + ((y1 - y0) * i) / n, col, s);
      },
      // stacked flat bands between colour stops, so gradients stay chunky
      bands(stops, step) {
        for (let y = 0; y < h; y += step) {
          const t = y / h;
          let i = 0;
          while (i < stops.length - 2 && t > stops[i + 1][0]) i++;
          const [a, ca] = stops[i], [b, cb] = stops[i + 1];
          const k = Math.min(1, Math.max(0, (t - a) / (b - a)));
          p.rect(0, y, w, step, `rgb(${ca.map((v, n) => Math.round(v + (cb[n] - v) * k)).join()})`);
        }
      },
    };
    draw(p);
    return c;
  }

  // ---- sprites (32x32 or 48x48 grids) -------------------------------------
  function krill(c) {
    return px(48, 48, (p) => {
      // antennae
      p.line(13, 15, 16, 7, c.dark); p.line(16, 7, 24, 3, c.dark); p.line(24, 3, 31, 3, c.dark);
      p.line(15, 16, 20, 10, c.dark); p.line(20, 10, 28, 8, c.dark); p.line(28, 8, 35, 9, c.dark);
      // legs
      for (let i = 0; i < 5; i++) p.line(19 + i * 2.4, 25 + i * 0.8, 15 + i * 2.6, 30 + i * 0.7, c.dark);
      // curled body, tail first so the head overlaps it
      const seg = 13;
      for (let i = seg; i >= 0; i--) {
        const a = ((-118 + i * 19.5) * Math.PI) / 180;
        const r = 7.2 - i * 0.32;
        const x = 24 + 11 * Math.cos(a), y = 27 + 11.5 * Math.sin(a);
        p.ell(x, y, r, r * 0.92, i % 2 ? c.mid : c.main);
        p.ell(x - 1, y - 1.6, r * 0.5, r * 0.35, c.light);
      }
      // tail fan
      p.ell(13, 37, 4, 2, c.main); p.ell(14, 41, 4, 2, c.mid); p.ell(18, 43, 2, 3, c.main);
      // head
      p.ell(17, 18, 7, 5.4, c.main); p.ell(15, 16, 4, 2, c.light);
      p.line(7, 19, 12, 18, c.main, 2);
      p.ell(14, 18.5, 2.3, 2.3, "#ffffff"); p.dot(13, 18, "#0b1526", 2);
    });
  }
  const PINK = { main: "#ff3f68", mid: "#e02b55", dark: "#b3163f", light: "#ff8aa3" };
  const GOLD = { main: "#ffd166", mid: "#eeb23c", dark: "#b27a17", light: "#fff0bd" };

  const fish = (main, dark, light, stripes) =>
    px(32, 32, (p) => {
      for (let i = 0; i < 7; i++) p.rect(2 + i, 16 - (7 - i), 1, 2 * (7 - i), dark);
      p.ell(18, 16, 11, 6.5, main);
      p.ell(18, 13.5, 8, 2.4, light);
      p.ell(17, 22, 3.5, 2, dark); p.ell(16, 9.5, 5, 2, dark);
      if (stripes) for (const x of [12, 19]) p.rect(x, 11 + (x === 12 ? 1 : 0), 3, x === 12 ? 9 : 11, "#fff6e8");
      p.rect(24, 13, 3, 3, "#fff"); p.rect(25, 14, 2, 2, "#0b1526");
    });

  const SPRITES = {
    krillion: krill(PINK),
    gold: krill(GOLD),
    schooler: fish("#4de3ff", "#1d93bd", "#c4f6ff"),
    tooclever: fish("#ff9f43", "#c46a16", "#ffcf94", true),
    plankton: px(32, 32, (p) => {
      for (const [x, y, r] of [[11, 11, 5], [21, 17, 6], [11, 23, 4]]) {
        p.ell(x, y, r, r, "#5d739c"); p.ell(x, y, r - 1.6, r - 1.6, "#8fa3c4"); p.dot(x - 2, y - 2, "#e8f1ff", 2);
      }
      p.line(16, 12, 24, 7, "#8fa3c4"); p.line(24, 21, 29, 25, "#8fa3c4"); p.line(8, 25, 3, 29, "#8fa3c4");
    }),
    rare: px(32, 32, (p) => {
      for (let i = 0; i < 6; i++) {
        const x = 10 + i * 2.3;
        p.line(x, 19, x + Math.sin(i * 2) * 2 + (i - 2.5), 29, i % 2 ? "#c62f3b" : "#ff5252", 2);
      }
      p.ell(16, 10, 6, 8.5, "#ff5252"); p.ell(14, 7, 2.2, 4, "#ff9a9a");
      p.ell(8.5, 7, 3.5, 2.5, "#c62f3b"); p.ell(23.5, 7, 3.5, 2.5, "#c62f3b");
      p.ell(16, 18, 6, 3.5, "#ff5252");
      for (const x of [12, 18]) { p.rect(x, 16, 3, 3, "#fff"); p.rect(x + 1, 17, 2, 2, "#0b1526"); }
    }),
    deepcut: px(32, 32, (p) => {
      p.line(18, 10, 21, 4, "#6d4fd0"); p.line(21, 4, 27, 5, "#6d4fd0");
      p.ell(27, 7, 3.4, 3.4, "rgba(255,240,170,.45)"); p.ell(27, 7, 1.8, 1.8, "#fff3b0");
      for (let i = 0; i < 6; i++) p.rect(1 + i, 17 - (6 - i), 1, 2 * (6 - i), "#6d4fd0");
      p.ell(16, 18, 10.5, 8.5, "#9d7bff"); p.ell(14, 13.5, 6, 2.6, "#c9b6ff");
      p.rect(17, 20, 10, 4, "#1a1038");
      for (let i = 0; i < 4; i++) { p.rect(18 + i * 2.4, 20, 1, 2, "#fff"); p.rect(19 + i * 2.2, 22, 1, 2, "#fff"); }
      p.rect(19, 14, 4, 4, "#fff"); p.rect(21, 15, 2, 2, "#0b1526");
      p.ell(13, 21, 3, 2, "#6d4fd0");
    }),
    miss: px(32, 32, (p) => {
      p.line(9, 9, 21, 21, "#5d739c", 3); p.line(21, 9, 9, 21, "#5d739c", 3);
    }),
  };

  // ---- backdrops ----------------------------------------------------------
  const sky = px(344, 174, (p) => {
    p.bands([[0, [129, 203, 232]], [0.16, [129, 203, 232]], [0.17, [160, 215, 238]], [0.55, [200, 231, 245]], [1, [238, 248, 254]]], 3);
    p.ell(290, 50, 31, 31, "rgba(255,226,140,.22)"); p.ell(290, 50, 25, 25, "rgba(255,226,140,.28)");
    p.ell(290, 50, 17, 17, "#ffdf94"); p.ell(290, 50, 15, 15, "#ffe9b0");
    const cloud = (x, y, s) => {
      const puffs = [[0, 0, 13, 7], [14, -7, 13, 11], [29, -3, 12, 9], [44, 2, 13, 5], [-12, 3, 10, 4]];
      for (const [dx, dy, rx, ry] of puffs) p.ell(x + dx * s, y + (dy + 3) * s, rx * s, ry * s, "#dfeaf4");
      for (const [dx, dy, rx, ry] of puffs) p.ell(x + dx * s, y + dy * s, rx * s, ry * s, "#ffffff");
    };
    cloud(62, 60, 1.05); cloud(204, 56, 0.72); cloud(150, 94, 0.88); cloud(2, 92, 0.75); cloud(322, 92, 0.85);
    // trawler
    const N = "#13263a";
    for (let i = 0; i < 7; i++) p.rect(86 + i * 0.7, 166 + i, 31 - i * 1.2, 1, N);
    p.rect(85, 165, 5, 3, N); p.rect(113, 164, 7, 2, N);
    p.rect(97, 160, 13, 6, N); p.rect(96, 159, 15, 1, N); p.rect(100, 161, 2, 3, "#7fa6bd"); p.rect(105, 161, 2, 3, "#7fa6bd");
    p.rect(101, 147, 1, 13, N); p.rect(95, 148, 6, 4, "#ff6b8f"); p.rect(94, 149, 1, 2, "#ff6b8f");
  });

  const kelp = (p, x, y0, y1, col, s) => {
    for (let y = y0; y < y1; y++) {
      const cx = x + Math.sin(y * 0.05 + x) * 3;
      p.rect(cx, y, 2, 1, col);
      if (y % 7 === 0) {
        p.line(cx, y, cx - s, y - s * 0.8, col, 2);
        p.line(cx + 1, y + 3, cx + s, y + 3 - s * 0.8, col, 2);
      }
    }
  };
  const wall = (p, side, top, width, col) => {
    let w = 0;
    for (let y = top; y < p.h; y += 3) {
      w += (width * ((y - top) / (p.h - top)) ** 0.6 - w) * 0.35 + R(-2.5, 2.5);
      const cw = Math.max(0, w);
      p.rect(side < 0 ? 0 : p.w - cw, y, cw, 3, col);
    }
  };
  const specks = (p, n, col) => { for (let i = 0; i < n; i++) p.dot(R(20, p.w - 20), R(20, p.h - 40), col); };
  const mound = (p, base, amp, col) => {
    for (let x = 0; x < p.w; x++) {
      const y = p.h - base - amp * Math.abs(x / p.w - 0.5) * 2 - 2 * Math.sin(x * 0.2);
      p.rect(x, y, 1, p.h - y, col);
    }
  };

  const top = px(192, 344, (p) => {
    p.bands([[0, [16, 58, 94]], [0.12, [40, 120, 178]], [0.45, [26, 84, 130]], [1, [12, 32, 56]]], 4);
    for (const [x, dx, w] of [[62, -46, 12], [80, -34, 7], [126, 24, 9], [138, 40, 6]])
      for (let y = 18; y < 170; y++) p.rect(x + (dx * y) / 150, y, w + y * 0.05, 1, `rgba(150,215,240,${(0.2 * (1 - y / 170) * Math.min(1, (y - 18) / 24)).toFixed(3)})`);
    kelp(p, 36, 120, 330, "#0f3350", 8); kelp(p, 178, 90, 330, "#0f3350", 8);
    wall(p, -1, 180, 40, "#0b2036"); wall(p, 1, 150, 36, "#0b2036");
    kelp(p, 13, 78, 330, "#061525", 9); kelp(p, 146, 182, 330, "#061525", 8); kelp(p, 172, 205, 330, "#061525", 9);
    mound(p, 34, 22, "#061221"); specks(p, 18, "rgba(160,220,245,.22)");
  });
  const spire = (p, x, topY, w, col) => {
    for (let y = topY; y < p.h; y++) {
      const half = Math.min(w, 3 + (y - topY) * 0.09 + Math.sin(y * 0.3) * 1.2);
      p.rect(x - half, y, half * 2, 1, col);
    }
  };
  const deep = (a, b, c, vine) =>
    px(192, 344, (p) => {
      p.bands([[0, a], [0.35, a], [0.6, b], [1, a]], 4);
      for (let y = 100; y < 320; y += 2) for (let x = (y / 2) % 2; x < p.w; x += 2) if (rnd() < 0.18) p.dot(x, y, c);
      spire(p, 34, 166, 15, `rgb(${a.map((v) => Math.round(v * 1.35 + 3)).join()})`);
      spire(p, 153, 176, 14, `rgb(${a.map((v) => Math.round(v * 1.35 + 3)).join()})`);
      wall(p, -1, 215, 34, "#03090f"); wall(p, 1, 185, 40, "#03090f");
      spire(p, 50, 276, 12, "#03090f"); spire(p, 141, 274, 12, "#03090f");
      for (const [x, y0, y1] of [[8, 150, 230], [17, 165, 240], [176, 92, 190], [186, 84, 190], [30, 246, 300], [156, 258, 310]])
        for (let y = y0; y < y1; y++) p.rect(x + Math.sin(y * 0.14 + x) * 3, y, 2, 1, vine);
      specks(p, 8, "rgba(150,190,220,.16)");
    });
  const mid = deep([5, 14, 26], [14, 36, 66], "rgba(30,64,104,.5)", "#040c16");
  const trench = deep([3, 7, 14], [20, 16, 46], "rgba(66,48,120,.45)", "#05060f");

  const coral = (p, x, y, len, ang, col, depth) => {
    const x1 = x + Math.cos(ang) * len, y1 = y + Math.sin(ang) * len;
    p.line(x, y, x1, y1, col, depth > 1 ? 2 : 1);
    if (depth > 0) for (const d of [-0.5, 0.45]) coral(p, x1, y1, len * 0.7, ang + d + R(-0.15, 0.15), col, depth - 1);
  };
  const floor = px(300, 200, (p) => {
    p.bands([[0, [0, 58, 112]], [0.35, [0, 28, 70]], [0.75, [0, 10, 38]], [1, [0, 4, 20]]], 4);
    for (const [x, y] of [[50, 142], [130, 156], [205, 150], [250, 148]]) coral(p, x, y, 13, -1.57, "#0b2a66", 3);
    for (let i = 0; i < 620; i++) {
      const x = R(0, 300);
      const edge = 182 - 62 * (Math.abs(x - 150) / 150) ** 1.6;
      const y = R(edge, 200);
      p.rect(x, y, R(3, 8), R(2, 4), ["#04123a", "#07205a", "#0a2f74", "#030b26"][(rnd() * 4) | 0]);
    }
    for (const [x, y] of [[16, 130], [34, 158], [46, 178], [234, 178], [246, 186], [284, 150], [294, 128]]) coral(p, x, y, 9, -1.57, "#1b7f9e", 3);
  });

  const url = Object.fromEntries(Object.entries(SPRITES).map(([k, c]) => [k, c.toDataURL()]));
  window.KArt = { sprites: SPRITES, url, sky, top, mid, trench, floor, skyTop: "rgb(129,203,232)" };
})();
