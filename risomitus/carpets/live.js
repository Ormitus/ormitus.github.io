// Haim Carpets, live: everything after the layout happens here, on the page, so every slider but the layout's answers at once.
// The engine (Python, the Blender add-on's core.py) lays the carpet out and sends it as plain geometry: groups of closed outlines,
// level by level, the paper of each level and every ink at every strength. From that this file:
//   readKnots  the ink every knot carries, sampled at the middle of every knot (the read Blender does with a render)
//   tie        the knots tied as the add-on ties them: the same knot_inks, knot_warp, knot_face, the same random draws
//   drawFlat   the flat print on a canvas, every ink on Multiply
//   drawKnots  the knotted carpet on a canvas
//   flatSvg / knotSvg   the exports, written as the Illustrator engine writes them

// ---------------------------------------------------------------- colour: an ink at strength a on white, mixed in linear light
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const enc = (c) => { c = Math.min(1, Math.max(0, c)); return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055; };
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
const toHex = (v) => "#" + v.map((c) => Math.round(Math.min(1, Math.max(0, c)) * 255).toString(16).padStart(2, "0")).join("").toUpperCase();
const TINTS = new Map();
export function tint(inkHex, a) {
  const key = inkHex + a; let t = TINTS.get(key);
  if (t === undefined) { t = toHex(rgb(inkHex).map((c) => enc(1 - a * (1 - lin(c))))); if (TINTS.size > 20000) TINTS.clear(); TINTS.set(key, t); }
  return t;
}

// ---------------------------------------------------------------- the geometry: units (a level's paper, or one ink of a level), and their outlines
// group = [level, key, strength, widen, first loop, loop count, gradient spec or null]
export function prepare(G) {
  const { groups } = G.meta, units = []; let cur = null;
  groups.forEach((g, gi) => {
    if (!cur || cur.lv !== g[0] || cur.key !== g[1]) { cur = { lv: g[0], key: g[1], groups: [] }; units.push(cur); }
    cur.groups.push(gi);
  });
  G.units = units; G.paths = new Array(groups.length); G.bbox = new Array(groups.length);
  return G;
}
function bboxOf(G, gi) {
  if (G.bbox[gi]) return G.bbox[gi];
  const [, , , widen, first, cnt] = G.meta.groups[gi], { P, L } = G; let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let l = first; l < first + cnt; l++) {
    const s = L[2 * l], n = L[2 * l + 1];
    for (let q = s; q < s + n; q++) { const x = P[2 * q], y = P[2 * q + 1]; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  }
  return (G.bbox[gi] = [x0 - widen, y0 - widen, x1 + widen, y1 + widen]);
}
function pathOf(G, gi) {
  if (G.paths[gi]) return G.paths[gi];
  const [, , , , first, cnt] = G.meta.groups[gi], { P, L } = G, p = new Path2D();
  for (let l = first; l < first + cnt; l++) {
    const s = L[2 * l], n = L[2 * l + 1]; p.moveTo(P[2 * s], P[2 * s + 1]);
    for (let q = s + 1; q < s + n; q++) p.lineTo(P[2 * q], P[2 * q + 1]);
    p.closePath();
  }
  return (G.paths[gi] = p);
}
// a gradient's strength at a point: down the shape (tone bands) or out from its middle (the light in a medallion)
function gradAt(sp, x, y) {
  let t;
  if (sp.t === "lin") { const dx = sp.x2 - sp.x1, dy = sp.y2 - sp.y1, l2 = dx * dx + dy * dy; t = l2 > 0 ? ((x - sp.x1) * dx + (y - sp.y1) * dy) / l2 : 0; }
  else t = sp.r > 0 ? Math.hypot(x - sp.cx, y - sp.cy) / sp.r : 0;
  t = Math.min(1, Math.max(0, t)) * (sp.stops.length - 1); const i = Math.min(sp.stops.length - 2, Math.floor(t)), f = t - i;
  return sp.stops[i] * (1 - f) + sp.stops[i + 1] * f;
}

// ---------------------------------------------------------------- reading the knots
// every unit in order, as the plates are drawn: a level's paper makes every ink white again under it; an ink multiplies the light
// that passes (1 - strength) where it lies; within one ink of one level the last shape over a knot is the one that counts.
// a knot is inside a shape when its middle is (nonzero winding, the oriented outlines' holes), or within a stroke's half width
export function readKnots(G, nx) {
  const { width: W, height: H, inks } = G.meta, ny = Math.round(nx * H / W), kx = W / nx, ky = H / ny, n = nx * ny, NI = inks.length;
  const T = new Float32Array(NI * n).fill(1), stamp = new Int32Array(n), amt = new Float32Array(n), touched = new Int32Array(n);
  const { P, L } = G; let unitId = 0;
  const rowCount = new Int32Array(ny + 1);
  for (const u of G.units) {
    unitId++; let nt = 0; const inkIx = u.key === "paper" ? -1 : inks.indexOf(u.key);
    const mark = (c, a) => { if (stamp[c] !== unitId) { stamp[c] = unitId; touched[nt++] = c; } amt[c] = a; };
    for (const gi of u.groups) {
      const [, , strength, widen, first, cnt, spec] = G.meta.groups[gi];
      const value = (i, j) => (spec ? Math.min(1, Math.max(0, gradAt(spec, (i + 0.5) * kx, (j + 0.5) * ky))) : strength);
      // the fill: every edge's crossings with the rows of knot middles, sorted, swept with their winding
      rowCount.fill(0); let total = 0;
      for (let l = first; l < first + cnt; l++) {
        const s = L[2 * l], m = L[2 * l + 1];
        for (let q = 0; q < m; q++) {
          const a = s + q, b = s + ((q + 1) % m), ya = P[2 * a + 1], yb = P[2 * b + 1];
          if (ya === yb) continue;
          const lo = Math.max(0, Math.ceil(Math.min(ya, yb) / ky - 0.5)), hi = Math.min(ny - 1, Math.ceil(Math.max(ya, yb) / ky - 0.5) - 1);
          for (let j = lo; j <= hi; j++) rowCount[j + 1]++;
          if (hi >= lo) total += hi - lo + 1;
        }
      }
      if (total) {
        for (let j = 0; j < ny; j++) rowCount[j + 1] += rowCount[j];
        const keys = new Float64Array(total), fillAt = rowCount.slice(0, ny);
        for (let l = first; l < first + cnt; l++) {
          const s = L[2 * l], m = L[2 * l + 1];
          for (let q = 0; q < m; q++) {
            const a = s + q, b = s + ((q + 1) % m), xa = P[2 * a], ya = P[2 * a + 1], xb = P[2 * b], yb = P[2 * b + 1];
            if (ya === yb) continue;
            const lo = Math.max(0, Math.ceil(Math.min(ya, yb) / ky - 0.5)), hi = Math.min(ny - 1, Math.ceil(Math.max(ya, yb) / ky - 0.5) - 1), up = yb > ya ? 1 : 0;
            for (let j = lo; j <= hi; j++) {
              const y = (j + 0.5) * ky, x = xa + (xb - xa) * (y - ya) / (yb - ya);
              keys[fillAt[j]++] = Math.round((x + 4096) * 1024) * 2 + up;          // the crossing and its direction in one sortable number
            }
          }
        }
        for (let j = 0; j < ny; j++) {
          const k0 = rowCount[j], k1 = rowCount[j + 1]; if (k1 - k0 < 2) continue;
          const row = keys.subarray(k0, k1); row.sort(); let wind = 0;
          for (let k = 0; k < row.length - 1; k++) {
            wind += row[k] % 2 ? 1 : -1;
            if (wind === 0) continue;
            const xa = Math.floor(row[k] / 2) / 1024 - 4096, xb = Math.floor(row[k + 1] / 2) / 1024 - 4096;
            const i0 = Math.max(0, Math.ceil(xa / kx - 0.5)), i1 = Math.min(nx - 1, Math.ceil(xb / kx - 0.5) - 1);
            for (let i = i0; i <= i1; i++) mark(j * nx + i, value(i, j));
          }
        }
      }
      // the stroke (letters are widened by it): every edge as a capsule of radius widen, cut by every row of knot middles
      if (widen > 0.01) {
        const r = widen, r2 = r * r;
        for (let l = first; l < first + cnt; l++) {
          const s = L[2 * l], m = L[2 * l + 1];
          for (let q = 0; q < m; q++) {
            const a = s + q, b = s + ((q + 1) % m), ax = P[2 * a], ay = P[2 * a + 1], bx = P[2 * b], by = P[2 * b + 1];
            const dx = bx - ax, dy = by - ay, d2 = dx * dx + dy * dy, len = Math.sqrt(d2);
            const lo = Math.max(0, Math.ceil((Math.min(ay, by) - r) / ky - 0.5)), hi = Math.min(ny - 1, Math.ceil((Math.max(ay, by) + r) / ky - 0.5) - 1);
            for (let j = lo; j <= hi; j++) {
              const y = (j + 0.5) * ky; let x0 = Infinity, x1 = -Infinity, h = r2 - (y - ay) * (y - ay);
              if (h >= 0) { const w = Math.sqrt(h); x0 = ax - w; x1 = ax + w; }          // the two round ends
              h = r2 - (y - by) * (y - by);
              if (h >= 0) { const w = Math.sqrt(h); x0 = Math.min(x0, bx - w); x1 = Math.max(x1, bx + w); }
              if (len > 1e-9) {
                // the band between them: -r <= n.(p - a) <= r and 0 <= d.(p - a) <= |d|^2, each linear in x along the row
                let lo_ = -Infinity, hi_ = Infinity; const nxv = -dy / len, nyv = dx / len;
                for (let pass = 0; pass < 2; pass++) {
                  const cA = pass ? dx : nxv, c0 = pass ? dy * (y - ay) - dx * ax : nyv * (y - ay) - nxv * ax, mn = pass ? 0 : -r, mx = pass ? d2 : r;
                  if (Math.abs(cA) < 1e-12) { if (c0 < mn || c0 > mx) { lo_ = Infinity; hi_ = -Infinity; } continue; }
                  let u = (mn - c0) / cA, v = (mx - c0) / cA; if (u > v) { const t = u; u = v; v = t; }
                  if (u > lo_) lo_ = u; if (v < hi_) hi_ = v;
                }
                if (lo_ <= hi_) { x0 = Math.min(x0, lo_); x1 = Math.max(x1, hi_); }
              }
              if (x0 > x1) continue;
              const i0 = Math.max(0, Math.ceil(x0 / kx - 0.5)), i1 = Math.min(nx - 1, Math.floor(x1 / kx - 0.5));
              for (let i = i0; i <= i1; i++) mark(j * nx + i, value(i, j));
            }
          }
        }
      }
    }
    if (inkIx < 0) { for (let t = 0; t < nt; t++) { const c = touched[t]; for (let k = 0; k < NI; k++) T[k * n + c] = 1; } }
    else { const base = inkIx * n; for (let t = 0; t < nt; t++) { const c = touched[t]; T[base + c] *= 1 - amt[c]; } }
  }
  for (let q = 0; q < T.length; q++) T[q] = 1 - T[q];
  return T;          // now D: the strength of every ink at every knot, ink by ink, row by row
}

// ---------------------------------------------------------------- tying the knots, as the Blender add-on ties them
// D from readKnots; R the random fields from the engine (tie_inputs); f the carpet feel {hand, knot_gap, knot_shape, pile, wear, fade}
export function tie(G, D, R, f) {
  const { width: W, height: H, inks, thread, box: [X0, X1, Y0, Y1], fringe: FR } = G.meta, { nx, ny, ph, rr, fade_a } = R.meta;
  const kx = W / nx, ky = H / ny, n = nx * ny, NI = inks.length, F = R.F, rk = F.subarray(0, n), fA = F.subarray(n, 2 * n), fB = F.subarray(2 * n, 3 * n);
  const hand = f.hand, PILE = f.pile, WEAR = f.wear, FADE = f.fade, g = f.knot_gap, TH = Object.fromEntries(thread);
  // knot_inks: only inside the carpet; bare places a faint tint; wear; fade
  const Dk = new Float64Array(NI * n), inside = new Uint8Array(n);
  for (let j = 0; j < ny; j++) { const cy = (j + 0.5) * ky, inY = cy >= Y0 && cy <= Y1; for (let i = 0; i < nx; i++) { const cx = (i + 0.5) * kx; inside[j * nx + i] = inY && cx >= X0 && cx <= X1 ? 1 : 0; } }
  for (let k = 0; k < NI; k++) for (let c = 0; c < n; c++) Dk[k * n + c] = inside[c] ? D[k * n + c] : 0;
  const iy = inks.indexOf("yellow"), ip = inks.indexOf("pink");
  for (let c = 0; c < n; c++) {
    if (!inside[c]) continue; let s = 0; for (let k = 0; k < NI; k++) s += Dk[k * n + c];
    if (s < 0.05) { Dk[iy * n + c] = 0.085; Dk[ip * n + c] = 0.03; }
  }
  let worn = null;
  if (WEAR > 0) {
    worn = new Float64Array(n); const th = 1.18 - 0.75 * WEAR;
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const c = j * nx + i, mid = 1 - Math.min(1, Math.max(0, Math.hypot((i / nx - 0.5) * 1.6, (j / ny - 0.5) * 1.2)));
      const fv = fA[c] + mid * 0.45 + fB[c]; worn[c] = Math.min(1, Math.max(0, (fv - th) / 0.22)) * inside[c];
    }
    for (let k = 0; k < NI; k++) { const tv = TH[inks[k]] || 0; for (let c = 0; c < n; c++) { const m = worn[c]; Dk[k * n + c] = Dk[k * n + c] * (1 - 0.5 * m) + 0.4 * m * tv; } }
  }
  if (FADE > 0) {
    const ca = Math.cos(fade_a), sa = Math.sin(fade_a), RATE = { pink: 0.6, yellow: 0.45, aqua: 0.5, blue: 0.3 };
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const c = j * nx + i, gg = Math.min(1, Math.max(0, 0.5 + ((i / nx - 0.5) * ca + (j / ny - 0.5) * sa))), fv = FADE * (0.35 + 0.65 * gg);
      for (let k = 0; k < NI; k++) Dk[k * n + c] *= 1 - (RATE[inks[k]] || 0) * fv;
    }
  }
  // knot_warp: the sides and ends are not ruled
  const A = 5 * hand, TAU = 2 * Math.PI;
  const wx = (x, y) => x + A * (0.6 * Math.sin(TAU * y / H * 1.3 + ph[0]) + 0.4 * Math.sin(TAU * y / H * 3.1 + ph[1]));
  const wy = (x, y) => y + 0.7 * A * (0.6 * Math.sin(TAU * x / W * 1.1 + ph[2]) + 0.4 * Math.sin(TAU * x / W * 2.7 + ph[3]));
  // knot_face: the corners of a knot in its cell (0..1), every shape covering 1 - gap^2 of it
  let ux, uy;
  if (f.knot_shape === "square") { const i = (1 - Math.sqrt(1 - g * g)) / 2; ux = [i, 1 - i, 1 - i, i]; uy = [i, i, 1 - i, 1 - i]; }
  else if (f.knot_shape === "round") {
    const r = Math.sqrt((1 - g * g) / (2 * Math.SQRT2)); ux = []; uy = [];
    for (let k = 0; k < 8; k++) { const a = -Math.PI / 2 + k * (2 * Math.PI / 8) + Math.PI / 8; ux.push(0.5 + r * Math.cos(a)); uy.push(0.5 + r * Math.sin(a)); }
  } else { ux = [g, 1 - g, 1, 1, 0, 0]; uy = [0, 0, g, 1, 1, g]; }
  const K = ux.length, pileK = 1 - 0.275 * PILE, tk = 0.03 + 0.09 * hand, tr = 0.05 * hand;
  // every knot's strength, 1..40; then the knots of one ink and one strength together, in the add-on's order
  const q = new Uint8Array(NI * n); let count = 0; const sizes = [];
  for (let k = 0; k < NI; k++) {
    const hist = new Int32Array(41);
    for (let j = 0; j < ny; j++) {
      const toneR = 1 - tr * rr[j];
      for (let i = 0; i < nx; i++) {
        const c = j * nx + i, v = Dk[k * n + c]; if (!(v > 0.025)) continue;
        const sv = v * (1 - tk * rk[c]) * toneR * pileK, b = Math.min(40, Math.max(1, Math.round(sv * 40)));
        q[k * n + c] = b; hist[b]++;
      }
    }
    sizes.push(hist);
  }
  const index = []; let total = 0;
  sizes.forEach((hist, k) => { for (let b = 1; b <= 40; b++) if (hist[b]) { index.push([inks[k], b, total, hist[b], K]); total += hist[b] * K * 2; count += hist[b]; } });
  let frPts = 0; const threads = [];
  if (FR >= 4) {
    const step = kx * 1.5, start = X0 + kx, stop = X1 - kx * 0.5, m = Math.max(0, Math.ceil((stop - start) / step)); let r = 0;
    for (const [edge, sgn] of [[Y0, -1], [Y1, 1]]) for (let t = 0; t < m; t++) { threads.push([start + t * step, edge, sgn, R.meta.fringe[r], R.meta.fringe[r + 1]]); r += 2; }
    frPts = threads.length * 12;
  }
  const data = new Float32Array(total + frPts * 2), cursor = new Int32Array(NI * 41);
  for (const [ink, b, off] of index) cursor[inks.indexOf(ink) * 41 + b] = off;
  // the sway moves x by a function of y and y by a function of x: on the grid of knot corners, a table of each (the same
  // numbers the functions give); a worn knot, shrunk off the grid, is warped point by point
  const addX = new Float64Array(ny * K), addY = new Float64Array(nx * K);
  for (let j = 0; j < ny; j++) for (let p = 0; p < K; p++) { const y = j * ky + uy[p] * ky; addX[j * K + p] = wx(0, y); }
  for (let i = 0; i < nx; i++) for (let p = 0; p < K; p++) { const x = i * kx + ux[p] * kx; addY[i * K + p] = wy(x, 0); }
  for (let k = 0; k < NI; k++) {
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const c = j * nx + i, b = q[k * n + c]; if (!b) continue;
      let o = cursor[k * 41 + b]; const x0 = i * kx, y0 = j * ky;
      if (worn && worn[c] > 0) {
        const cx = x0 + kx / 2, cy = y0 + ky / 2, sh = 1 - 0.3 * worn[c];
        for (let p = 0; p < K; p++) { const x = cx + (x0 + ux[p] * kx - cx) * sh, y = cy + (y0 + uy[p] * ky - cy) * sh; data[o++] = wx(x, y); data[o++] = wy(x, y); }
      } else for (let p = 0; p < K; p++) { data[o++] = x0 + ux[p] * kx + addX[j * K + p]; data[o++] = y0 + uy[p] * ky + addY[i * K + p]; }
      cursor[k * 41 + b] = o;
    }
  }
  // the fringe: one thread for every knot and a half, swaying more with a looser hand
  const fringe = []; let o = total;
  for (const [x, edge, sgn, u1, u2] of threads) {
    const Lf = FR * u1, sway = u2 * (2 + 7 * hand), w = 0.55, pts = [];
    for (let s = 0; s < 6; s++) { const t = s / 5, xx = x + sway * t * t; pts.push([wx(xx, edge), wy(xx, edge) + sgn * Lf * t]); }
    fringe.push([o, 12]);
    for (const [a, b] of pts) { data[o++] = a - w; data[o++] = b; }
    for (let s = 5; s >= 0; s--) { data[o++] = pts[s][0] + w; data[o++] = pts[s][1]; }
  }
  const rows = []; for (let j = 0; j < ny; j++) if (Y0 - ky <= j * ky && j * ky <= Y1) rows.push([j * ky, ky]);
  return { meta: { index, fringe, rows, box: [X0, X1], count }, data, pile: PILE, thread, width: W, height: H, nx, ny };
}

// ---------------------------------------------------------------- drawing
let layer = null;
export function drawFlat(ctx, scale, G, inks, paper) {
  const { width: W, height: H, groups } = G.meta, cw = ctx.canvas.width, ch = ctx.canvas.height;
  if (!layer) layer = document.createElement("canvas");
  if (layer.width !== cw || layer.height !== ch) { layer.width = cw; layer.height = ch; }
  const lc = layer.getContext("2d");
  ctx.setTransform(scale, 0, 0, scale, 0, 0); ctx.globalCompositeOperation = "source-over"; ctx.fillStyle = paper; ctx.fillRect(-40, -40, W + 80, H + 80);
  const paint = (c, gi, style) => {
    const widen = groups[gi][3];
    c.fillStyle = style; c.fill(pathOf(G, gi), "nonzero");
    if (widen > 0.01) { c.strokeStyle = style; c.lineWidth = 2 * widen; c.lineJoin = "round"; c.stroke(pathOf(G, gi)); }
  };
  for (const u of G.units) {
    if (u.key === "paper") { for (const gi of u.groups) paint(ctx, gi, paper); continue; }
    // one ink of one level: its shapes drawn over each other on a layer, the layer laid on the sheet with Multiply
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const gi of u.groups) { const b = bboxOf(G, gi); x0 = Math.min(x0, b[0]); y0 = Math.min(y0, b[1]); x1 = Math.max(x1, b[2]); y1 = Math.max(y1, b[3]); }
    const px0 = Math.max(0, Math.floor(x0 * scale) - 2), py0 = Math.max(0, Math.floor(y0 * scale) - 2), px1 = Math.min(cw, Math.ceil(x1 * scale) + 2), py1 = Math.min(ch, Math.ceil(y1 * scale) + 2);
    if (px1 <= px0 || py1 <= py0) continue;
    lc.setTransform(1, 0, 0, 1, 0, 0); lc.clearRect(px0, py0, px1 - px0, py1 - py0); lc.setTransform(scale, 0, 0, scale, 0, 0);
    for (const gi of u.groups) {
      const [, key, strength, , , , spec] = groups[gi]; let style;
      if (spec) {
        style = spec.t === "lin" ? lc.createLinearGradient(spec.x1, spec.y1, spec.x2, spec.y2) : lc.createRadialGradient(spec.cx, spec.cy, 0, spec.cx, spec.cy, spec.r);
        const N = spec.stops.length - 1; spec.stops.forEach((s, i) => style.addColorStop(i / N, tint(inks[key], s)));
      } else style = tint(inks[key], strength);
      paint(lc, gi, style);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = "multiply";
    ctx.drawImage(layer, px0, py0, px1 - px0, py1 - py0, px0, py0, px1 - px0, py1 - py0);
    ctx.globalCompositeOperation = "source-over"; ctx.setTransform(scale, 0, 0, scale, 0, 0);
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
}

let CHUNK = 64;
export function setChunk(n) { CHUNK = n; }
export function drawKnots(ctx, scale, K, inks, paper) {
  const { meta, data, width: W, height: H } = K;
  ctx.setTransform(scale, 0, 0, scale, 0, 0); ctx.globalCompositeOperation = "source-over"; ctx.fillStyle = paper; ctx.fillRect(-40, -40, W + 80, H + 80);
  ctx.globalCompositeOperation = "multiply";
  for (const [ink, b, off, n, k] of meta.index) {
    ctx.fillStyle = tint(inks[ink], b / 40); ctx.beginPath();
    for (let q = 0, o = off; q < n; q++, o += k * 2) {
      ctx.moveTo(data[o], data[o + 1]); for (let c = 1; c < k; c++) ctx.lineTo(data[o + 2 * c], data[o + 2 * c + 1]); ctx.closePath();
      if (q % CHUNK === CHUNK - 1) { ctx.fill(); ctx.beginPath(); }          // a path of tens of thousands of knots fills very slowly; a few hundred at a time is many times faster
    }
    ctx.fill();
  }
  if (K.pile > 0) {                                        // the rows of pile: a knot is lighter at its top
    ctx.globalCompositeOperation = "source-over"; const a = K.pile * 0.6, [x0, x1] = meta.box;
    const g = ctx.createLinearGradient(0, 0, 0, 1); g.addColorStop(0, `rgba(255,255,255,${a})`); g.addColorStop(0.55, "rgba(255,255,255,0)"); g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g;
    for (const [y, h] of meta.rows) { ctx.setTransform(scale, 0, 0, scale * h, 0, scale * y); ctx.fillRect(x0 - 6, 0, x1 - x0 + 12, 1); }
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
  }
  ctx.globalCompositeOperation = "multiply";
  for (const [ink, st] of K.thread) {                      // the fringe: undyed wool, in three inks
    ctx.fillStyle = tint(inks[ink], st); ctx.beginPath();
    for (const [off, n] of meta.fringe) { ctx.moveTo(data[off], data[off + 1]); for (let c = 1; c < n; c++) ctx.lineTo(data[off + 2 * c], data[off + 2 * c + 1]); ctx.closePath(); }
    ctx.fill();
  }
  ctx.globalCompositeOperation = "source-over"; ctx.setTransform(1, 0, 0, 1, 0, 0);
}

// ---------------------------------------------------------------- the exports, written as the Illustrator engine writes them
const f1 = (v) => v.toFixed(1), f2 = (v) => v.toFixed(2);
function svgHead(W, H, defs) { return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="${W}px" height="${H.toFixed(0)}px" viewBox="0 0 ${W} ${f2(H)}"><defs>${defs}</defs>`; }
function loopsD(G, gi) {
  const [, , , , first, cnt] = G.meta.groups[gi], { P, L } = G, out = [];
  for (let l = first; l < first + cnt; l++) {
    const s = L[2 * l], n = L[2 * l + 1], pts = new Array(2 * n);
    for (let q = 0; q < 2 * n; q++) pts[q] = f2(P[2 * s + q]);
    out.push("M" + pts.join(" ") + "Z");
  }
  return out.join("");
}
export function flatSvg(G, inks, paper) {
  const { width: W, height: H, groups } = G.meta, defs = [], body = [`<g id="Paper"><rect x="-40" y="-40" width="${W + 80}" height="${H + 80}" fill="${paper}"/></g>`];
  let lvOpen = null, grp = [], gid = 0;
  const flush = () => { if (grp.length) body.push(`<g id="Level_${String(lvOpen).padStart(2, "0")}">` + grp.join("") + "</g>"); grp = []; };
  for (const u of G.units) {
    if (u.lv !== lvOpen) { flush(); lvOpen = u.lv; }
    const lv = String(u.lv).padStart(2, "0"), ps = [];
    for (const gi of u.groups) {
      const [, key, strength, widen, , , spec] = groups[gi]; let fill, id;
      if (key === "paper") { fill = paper; id = `paper_${lv}_${ps.length}`; }
      else if (spec) {
        gid++; const N = spec.stops.length - 1;
        const stops = spec.stops.map((s, i) => `<stop offset="${(i / N).toFixed(4)}" stop-color="${tint(inks[key], s)}" data-a="${s.toFixed(4)}"/>`).join("");
        defs.push(spec.t === "lin"
          ? `<linearGradient id="g${gid}" data-ink="${key}" gradientUnits="userSpaceOnUse" x1="${f2(spec.x1)}" y1="${f2(spec.y1)}" x2="${f2(spec.x2)}" y2="${f2(spec.y2)}">${stops}</linearGradient>`
          : `<radialGradient id="g${gid}" data-ink="${key}" gradientUnits="userSpaceOnUse" cx="${f2(spec.cx)}" cy="${f2(spec.cy)}" r="${f2(spec.r)}">${stops}</radialGradient>`);
        fill = `url(#g${gid})`; id = `${key}_${String(Math.round(strength * 1000)).padStart(4, "0")}_grad${gid}`;
      } else { fill = tint(inks[key], strength); id = `${key}_${String(Math.round(strength * 1000)).padStart(4, "0")}_${ps.length}`; }
      const st = widen > 0.01 ? ` stroke="${fill}" stroke-width="${f2(2 * widen)}" stroke-linejoin="round"` : "";
      ps.push(`<path id="${id}" d="${loopsD(G, gi)}" fill="${fill}" fill-rule="nonzero"${st}/>`);
    }
    grp.push(u.key === "paper" ? `<g id="L${lv}_paper">${ps.join("")}</g>` : `<g id="L${lv}_${u.key}" style="mix-blend-mode:multiply">${ps.join("")}</g>`);
  }
  flush();
  return svgHead(W, H, defs.join("")) + body.join("") + "</svg>\n";
}
export function knotSvg(K, inks, paper) {
  const { meta, data, width: W, height: H } = K, body = [`<g id="Paper"><rect x="-40" y="-40" width="${W + 80}" height="${H + 80}" fill="${paper}"/></g>`];
  const byInk = new Map();
  for (const [ink, b, off, n, k] of meta.index) {
    const ps = byInk.get(ink) || []; const dd = [];
    for (let q = 0, o = off; q < n; q++, o += k * 2) { let s = "M"; for (let c = 0; c < k; c++) s += (c ? " " : "") + f1(data[o + 2 * c]) + " " + f1(data[o + 2 * c + 1]); dd.push(s + "Z"); }
    ps.push(`<path id="${ink}_${String(b * 25).padStart(4, "0")}_k${ps.length}" d="${dd.join("")}" fill="${tint(inks[ink], b / 40)}"/>`); byInk.set(ink, ps);
  }
  for (const [ink, ps] of byInk) body.push(`<g id="Knots_${ink}" style="mix-blend-mode:multiply">${ps.join("")}</g>`);
  if (K.pile > 0) { const [x0, x1] = meta.box; body.push(`<g id="Pile">${meta.rows.map(([y, h]) => `<rect x="${f1(x0 - 6)}" y="${f2(y)}" width="${f1(x1 - x0 + 12)}" height="${f2(h)}" fill="url(#pile)"/>`).join("")}</g>`); }
  if (meta.fringe.length) {
    const dd = meta.fringe.map(([off, n]) => { let s = "M"; for (let c = 0; c < n; c++) s += (c ? " " : "") + f1(data[off + 2 * c]) + " " + f1(data[off + 2 * c + 1]); return s + "Z"; }).join("");
    for (const [ink, st] of K.thread) body.push(`<g id="Fringe_${ink}" style="mix-blend-mode:multiply"><path id="${ink}_${String(Math.round(st * 1000)).padStart(4, "0")}_f" d="${dd}" fill="${tint(inks[ink], st)}"/></g>`);
  }
  const pile = `<linearGradient id="pile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity="${(K.pile * 0.6).toFixed(3)}"/><stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>`;
  return svgHead(W, H, pile) + body.join("") + "</svg>\n";
}
