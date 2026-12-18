"""HAIM CARPETS for Illustrator — the engine. The same core.py as the Blender add-on (one source of the carpets and their
rules), run without Blender. It lays out a carpet and writes it as an SVG made for Illustrator:

  Paper                      the sheet
  Level 00 … Level 2x        one group per level, bottom to top, as the carpet was laid
     paper                   the clean cut of this level (what is under it is covered)
     Pink, Yellow, Aqua, Blue   each ink its own group, to be set to Multiply: the overprint

Letters are their real outlines from the Haim font (a letter with lines round it carries them as a stroke of the same
colour); every other shape is its outline. An ink that changes over a shape (the tone bands of a ground, the light in a
medallion) is a gradient. Every ink fill is the ink at its strength over white, and its name says which ink and how much
(pink_062 = Fluorescent Pink at 62%), so the Illustrator script can turn it into a tint of a spot colour.

  python3 haim_engine.py request.json        request: {"out": "...svg", "carpet": "kashan", "word": "אגאב", ...}
  python3 haim_engine.py --carpet kashan --out x.svg
Writes out.svg and out.json (what was made: size, settings, timings, counts)."""
import sys, os, json, math, time, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.normpath(os.path.join(HERE, "..", "blender", "addon", "haim_carpets", "core.py"))
def load_core():
    spec = importlib.util.spec_from_file_location("haim_core", CORE); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
core = load_core()
INK_NAMES = {"pink": "Fluorescent Pink", "yellow": "Yellow", "aqua": "Aqua", "blue": "Blue"}

def hex_srgb(h): h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
def to_hex(rgb): c = np.clip(np.round(np.asarray(rgb) * 255), 0, 255).astype(int); return "#%02X%02X%02X" % tuple(c)
def _lin(c): c = np.asarray(c, float); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def _enc(c): c = np.clip(np.asarray(c, float), 0, 1); return np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055)
def tint(ink_rgb, a):
    """an ink at strength a on white, mixed in linear light as the Blender render mixes it (a mix in sRGB comes out darker:
    the red field turned brown). Multiply then agrees too: the sRGB curve is close to a power, and powers multiply"""
    return _enc(1.0 - a * (1.0 - _lin(ink_rgb)))

# ---------------------------------------------------------------- outlines
def loops(v, faces):
    """the closed outlines of a piece made of faces: the edges only one face uses, walked round (undirected, so faces drawn
    either way round give the same outline). the counting is done by numpy, face sizes grouped; only the outline is walked"""
    by = {}
    for f in faces: by.setdefault(len(f), []).append(f)
    E_ = []
    for k, fs in by.items():
        a = np.asarray(fs, np.int64); E_.append(np.stack([a.ravel(), np.roll(a, -1, axis=1).ravel()], 1))
    if not E_: return []
    E_ = np.concatenate(E_); E_.sort(axis=1); key = E_[:, 0] * (len(v) + 1) + E_[:, 1]
    uk, idx, cnt = np.unique(key, return_index=True, return_counts=True); bd = E_[idx[cnt == 1]]
    adj = {}
    for a, b in bd.tolist(): adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    out, used = [], set()
    for s0 in adj:
        for s1 in adj[s0]:
            e = (s0, s1) if s0 < s1 else (s1, s0)
            if e in used: continue
            loop = [s0]; prev, cur = s0, s1; used.add(e)
            while cur != s0 and len(loop) < 200000:
                loop.append(cur); nxt = None
                for c in adj[cur]:
                    e2 = (cur, c) if cur < c else (c, cur)
                    if e2 not in used: nxt = c; used.add(e2); break
                if nxt is None: break
                prev, cur = cur, nxt
            if len(loop) >= 3: out.append(loop)
    return out
def _area(p):
    x, y = p[:, 0], p[:, 1]; return 0.5 * float(x[:-1] @ y[1:] - x[1:] @ y[:-1] + x[-1] * y[0] - x[0] * y[-1])
def _inside(pt, p):
    x, y = pt; xs, ys = p[:, 0], p[:, 1]; xs2, ys2 = np.roll(xs, -1), np.roll(ys, -1)
    c = ((ys > y) != (ys2 > y)) & (x < (xs2 - xs) * (y - ys) / np.where(ys2 == ys, 1e-12, ys2 - ys) + xs); return bool(c.sum() % 2)
def oriented(v, polys):
    """closed outlines, each turned so that what is filled goes one way round and every hole the other way. then many pieces
    can share one compound path under the nonzero rule: pieces that overlap add up, holes stay holes"""
    ps = [v[list(poly)] for poly in polys if len(poly) >= 3]; out = []
    areas = [_area(p) for p in ps]
    for i, p in enumerate(ps):
        depth = sum(1 for j, q in enumerate(ps) if j != i and abs(areas[j]) > abs(areas[i]) and _inside(p[0], q)) if len(ps) > 1 else 0
        out.append(p[::-1] if (areas[i] > 0) != (depth % 2 == 0) else p)
    return out
def path_d(v, polys): return "".join("M" + " ".join(map(_F, p.ravel().tolist())) + "Z" for p in oriented(v, polys))
_F = "{:.2f}".format
_DCACHE = {"lv": None}
def piece_d(v, f):
    """a piece's path, once per layout: its paper and its inks, and every plate, share it"""
    if _DCACHE["lv"] is not core.LV: _DCACHE.clear(); _DCACHE["lv"] = core.LV
    k = id(v); hit = _DCACHE.get(k)
    if hit is not None: return hit
    L_, widen = piece_loops(v, f)
    out = ("".join("M" + " ".join(map(_F, p.ravel().tolist())) + "Z" for p in L_), widen); _DCACHE[k] = out; return out
_LCACHE = {"lv": None}
def piece_loops(v, f):
    """a piece's oriented outlines (arrays of points) and how far it is widened, once per layout"""
    if _LCACHE["lv"] is not core.LV: _LCACHE.clear(); _LCACHE["lv"] = core.LV
    k = id(v); hit = _LCACHE.get(k)
    if hit is not None: return hit
    g = core.GLYPH.get(k)
    out = (oriented(v, f), g[1]) if g is not None else (oriented(v, loops(v, f)), 0.0)          # a letter: its own closed paths, and how far it is widened
    _LCACHE[k] = out; return out

# ---------------------------------------------------------------- the knotted look without Blender: reading the inks knot by knot
_LOOPS = {}
def piece_polys(v, f):
    """the closed outlines of a piece (once per piece: its paper and its inks share them) and how far it is widened"""
    k = id(v)
    if k not in _LOOPS:
        g = core.GLYPH.get(k)
        _LOOPS[k] = ([v[list(p)] for p in f if len(p) >= 3], g[1]) if g is not None else ([v[l] for l in loops(v, f)], 0.0)
    return _LOOPS[k]
def _in_polys(px, py, polys, widen=0.0, chunk=4_000_000):
    """even-odd inside test of many points against a piece's outlines; widened pieces also take points within `widen` of an edge"""
    out = np.zeros(len(px), bool)
    if len(px) == 0: return out
    for p in polys:
        x1, y1 = p[:, 0], p[:, 1]; x2, y2 = np.roll(x1, -1), np.roll(y1, -1); m = len(x1); step = max(1, chunk // max(m, 1))
        for s0 in range(0, len(px), step):
            X, Y = px[s0:s0 + step, None], py[s0:s0 + step, None]
            cr = ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / np.where(y2 == y1, 1e-12, y2 - y1) + x1)
            out[s0:s0 + step] ^= (cr.sum(1) % 2).astype(bool)
            if widen > 0:
                dx, dy = x2 - x1, y2 - y1; L2 = np.maximum(dx * dx + dy * dy, 1e-12); t = np.clip(((X - x1) * dx + (Y - y1) * dy) / L2, 0, 1)
                near = ((X - (x1 + t * dx)) ** 2 + (Y - (y1 + t * dy)) ** 2).min(1) <= widen * widen; out[s0:s0 + step] |= near
    return out
def plates_np(nx, ny):
    """what Blender's plates() reads with a render, read with geometry: at the middle of every knot, level by level, paper
    covers what is under it and every ink filters the light by its strength. returns {ink: (ny, nx) array 0..1}"""
    _LOOPS.clear(); kx, ky = core.W / nx, core.H / ny; names = list(core.INK); T = {k: np.ones((ny, nx)) for k in names}
    def cells(v, widen):
        x0, y0 = v.min(0) - widen; x1, y1 = v.max(0) + widen
        i0, i1 = max(0, int(np.ceil(x0 / kx - .5))), min(nx - 1, int(np.floor(x1 / kx - .5))); j0, j1 = max(0, int(np.ceil(y0 / ky - .5))), min(ny - 1, int(np.floor(y1 / ky - .5)))
        if i1 < i0 or j1 < j0: return None
        jj, ii = np.mgrid[j0:j1 + 1, i0:i1 + 1]; return jj.ravel(), ii.ravel(), (ii.ravel() + .5) * kx, (jj.ravel() + .5) * ky
    for lv in sorted(core.LV):
        d = core.LV[lv]
        for key in ["paper"] + names:
            for v, f, a in d.get(key, []):
                if len(v) == 0: continue
                polys, widen = piece_polys(v, f); c = cells(v, widen)
                if c is None: continue
                jj, ii, px, py = c; m = _in_polys(px, py, polys, widen)
                if not m.any(): continue
                jj, ii, px, py = jj[m], ii[m], px[m], py[m]
                if key == "paper":
                    for k in names: T[k][jj, ii] = 1.0
                else:
                    amt = np.clip(a(px, py), 0, 1) if callable(a) else float(np.clip(a, 0, 1)); T[key][jj, ii] *= (1.0 - amt)
    return {k: 1.0 - T[k] for k in names}

# ---------------------------------------------------------------- inks that change over a shape
GRAD = []
TINT = [None]          # plate mode: a function (ink, strength) -> rgb that replaces tint() (the browser reads inks from plates)
def _t(ink_rgb, a, ink=None): return TINT[0](ink, a) if TINT[0] else tint(ink_rgb, a)
def grad_spec(a, v):
    """how an ink's strength changes over a shape, without colour: None and the strength when it is even enough; else a
    linear gradient down the shape (tone bands) or a radial one from its middle (the light in a medallion), whichever fits
    the shape's own values better, with the strengths at its stops"""
    if not callable(a): return None, float(np.clip(a, 0, 1))
    vals = np.clip(a(v[:, 0], v[:, 1]), 0, 1)
    if vals.max() - vals.min() < 0.02: return None, float(vals.mean())
    x0, y0 = v.min(0); x1, y1 = v.max(0); cx, cy = v.mean(0)
    ys = np.linspace(y0, y1, 48); lin_ = np.clip(a(np.full_like(ys, cx), ys), 0, 1)
    r = max(x1 - x0, y1 - y0) / 2; rs = np.linspace(0, r, 24); rad = np.clip(a(cx + rs, np.full_like(rs, cy)), 0, 1)
    e_lin = np.abs(np.interp(v[:, 1], ys, lin_) - vals).mean(); e_rad = np.abs(np.interp(np.hypot(v[:, 0] - cx, v[:, 1] - cy), rs, rad) - vals).mean()
    if e_lin <= e_rad: return dict(t="lin", x1=float(cx), y1=float(y0), x2=float(cx), y2=float(y1), stops=[round(float(x), 4) for x in lin_]), float(vals.mean())
    return dict(t="rad", cx=float(cx), cy=float(cy), r=float(r), stops=[round(float(x), 4) for x in rad]), float(vals.mean())
def ink_fill(ink_rgb, a, v, gid, ink=""):
    """a plain tint, or a gradient when the ink's strength changes over the shape (sampled from the carpet's own rule).
    gradients carry their ink and every stop its strength, so a page can recolour them without laying out again"""
    if not callable(a): return to_hex(_t(ink_rgb, float(np.clip(a, 0, 1)), ink)), float(np.clip(a, 0, 1))
    vals = np.clip(a(v[:, 0], v[:, 1]), 0, 1)
    if vals.max() - vals.min() < 0.02: m = float(vals.mean()); return to_hex(_t(ink_rgb, m, ink)), m
    x0, y0 = v.min(0); x1, y1 = v.max(0); cx, cy = v.mean(0)
    ys = np.linspace(y0, y1, 48); lin_ = np.clip(a(np.full_like(ys, cx), ys), 0, 1)                   # down the shape (the tone bands)
    r = max(x1 - x0, y1 - y0) / 2; rs = np.linspace(0, r, 24); rad = np.clip(a(cx + rs, np.full_like(rs, cy)), 0, 1)   # out from its middle (the light in a medallion)
    e_lin = np.abs(np.interp(v[:, 1], ys, lin_) - vals).mean(); e_rad = np.abs(np.interp(np.hypot(v[:, 0] - cx, v[:, 1] - cy), rs, rad) - vals).mean()
    if e_lin <= e_rad:
        stops = "".join(f'<stop offset="{i / 47:.4f}" stop-color="{to_hex(_t(ink_rgb, s, ink))}" data-a="{s:.4f}"/>' for i, s in enumerate(lin_))
        GRAD.append(f'<linearGradient id="{gid}" data-ink="{ink}" gradientUnits="userSpaceOnUse" x1="{cx:.2f}" y1="{y0:.2f}" x2="{cx:.2f}" y2="{y1:.2f}">{stops}</linearGradient>')
    else:
        stops = "".join(f'<stop offset="{i / 23:.4f}" stop-color="{to_hex(_t(ink_rgb, s, ink))}" data-a="{s:.4f}"/>' for i, s in enumerate(rad))
        GRAD.append(f'<radialGradient id="{gid}" data-ink="{ink}" gradientUnits="userSpaceOnUse" cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}">{stops}</radialGradient>')
    return f"url(#{gid})", float(vals.mean())

# ---------------------------------------------------------------- the SVG
def write_svg(path, inks_hex, paper_hex, only=None):
    """only=<ink> or [inks]: a plate — up to three inks, each in its own channel (red, green, blue) as 1 - strength, not
    colour-managed: multiplied layers give the light that passes, exactly; the paper of every level white. a browser reads
    the ink at every knot from a canvas, as Blender reads its plates (three inks, then the fourth)"""
    if only:
        chans = [only] if isinstance(only, str) else list(only)
        def plate(ink, a):
            c = np.ones(3); c[chans.index(ink)] = 1.0 - a; return c
        TINT[0] = plate; paper_hex = "#FFFFFF"; only = chans
    try: return _write_svg(path, inks_hex, paper_hex, only)
    finally: TINT[0] = None
def _write_svg(path, inks_hex, paper_hex, only):
    W, H = core.W, core.H; ink_rgb = {k: hex_srgb(inks_hex[k]) for k in core.INK}; GRAD.clear(); body = []; counts = {"paths": 0, "pieces": 0, "letters": 0, "gradients": 0}
    body.append(f'<g id="Paper"><rect x="-40" y="-40" width="{W + 80}" height="{H + 80}" fill="{paper_hex}"/></g>')
    names = list(core.INK); gi = 0
    for lv in sorted(core.LV):
        d = core.LV[lv]; grp = [f'<g id="Level_{lv:02d}">']
        if "paper" in d:
            merged = {}
            for v, f, a in d["paper"]:
                if len(v) == 0: continue
                dd, widen = piece_d(v, f)
                if dd: merged.setdefault(round(widen, 1), []).append(dd); counts["pieces"] += 1
            ps = []
            for widen, dds in merged.items():
                st = f' stroke="{paper_hex}" stroke-width="{2 * widen:.2f}" stroke-linejoin="round"' if widen > 0.01 else ""
                ps.append(f'<path id="paper_{lv:02d}_{len(ps)}" d="{"".join(dds)}" fill="{paper_hex}" fill-rule="nonzero"{st}/>')
            if ps: grp.append(f'<g id="L{lv:02d}_paper">' + "".join(ps) + "</g>"); counts["paths"] += len(ps)
        for ink in names:
            if ink not in d or (only and ink not in only): continue
            ps = []; merged = {}
            for v, f, a in d[ink]:
                if len(v) == 0: continue
                dd, widen = piece_d(v, f)
                if not dd: continue
                gi += 1; fill, amt = ink_fill(ink_rgb[ink], a, v, f"g{gi}", ink)
                if amt < 0.004: continue
                counts["pieces"] += 1; counts["letters"] += id(v) in core.GLYPH
                st = f' stroke="{fill}" stroke-width="{2 * widen:.2f}" stroke-linejoin="round"' if widen > 0.01 else ""
                if fill.startswith("url"):                                  # a gradient is its own path, named for the ink and its mean strength
                    counts["gradients"] += 1; ps.append(f'<path id="{ink}_{round(amt * 1000):04d}_grad{gi}" d="{dd}" fill="{fill}" fill-rule="nonzero"{st}/>')
                else: merged.setdefault((round(amt * 1000), round(widen, 1), fill), []).append(dd)
            for (milli, widen, fill), dds in merged.items():                # every piece of one ink at one strength: one compound path
                st = f' stroke="{fill}" stroke-width="{2 * widen:.2f}" stroke-linejoin="round"' if widen > 0.01 else ""
                ps.append(f'<path id="{ink}_{milli:04d}_{len(ps)}" d="{"".join(dds)}" fill="{fill}" fill-rule="nonzero"{st}/>')
            if ps: grp.append(f'<g id="L{lv:02d}_{ink}" style="mix-blend-mode:multiply">' + "".join(ps) + "</g>"); counts["paths"] += len(ps)
        grp.append("</g>")
        if len(grp) > 2: body.append("".join(grp))
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg"{' shape-rendering="crispEdges"' if only else ''} width="{W}px" height="{H:.0f}px" viewBox="0 0 {W} {H:.2f}">'
           f'<defs>{"".join(GRAD)}</defs>' + "".join(body) + "</svg>\n")
    with open(path, "w", encoding="utf-8") as fh: fh.write(svg)
    return counts

def tie_knots(D, nx):
    """tie the knots from the inks read at every knot (D: {ink: (ny, nx)}), as the Blender add-on ties them. returns
    {"knots": {ink: [(strength 1..40, xs (n, k), ys (n, k)), ...]}, "fringe": [(xs, ys), ...], "rows": [(y, h)], "ky", "box"}"""
    W, H = core.W, core.H; ny = round(nx * H / W); kx, ky = W / nx, H / ny; names = list(core.INK)
    cxs = (np.arange(nx) + .5) * kx; cys = (np.arange(ny) + .5) * ky; inside = ((cys >= core.Y0) & (cys <= core.Y1))[:, None] & ((cxs >= core.X0) & (cxs <= core.X1))[None, :]
    D = core.knot_inks({k: np.array(v, float) for k, v in D.items()}, inside); warp, rng = core.knot_warp(); hand = core.HAND
    tone_k = 1.0 - (0.03 + 0.09 * hand) * rng.random((ny, nx)); tone_r = 1.0 - 0.05 * hand * rng.random(ny)[:, None]; out = {}; n = 0
    for ink in names:
        jj, ii = np.nonzero(D[ink] > 0.025)
        if len(ii) == 0: continue
        x0, y0 = ii * kx, jj * ky; sv = D[ink][jj, ii] * tone_k[jj, ii] * tone_r[jj, 0] * (1 - 0.275 * core.PILE)          # the knot's mean ink: Blender lowers it by 1 - pile x clip(1 - t/.55) down the knot
        px, py, fac = core.knot_face(x0.astype(float), y0.astype(float), kx, ky)
        if core.WORN:
            sh = 1 - .3 * core.WORN[0][jj, ii]; cx_, cy_ = x0 + kx / 2, y0 + ky / 2; px = cx_[:, None] + (px - cx_[:, None]) * sh[:, None]; py = cy_[:, None] + (py - cy_[:, None]) * sh[:, None]
        px, py = warp(px, py); q = np.clip(np.round(sv * 40), 1, 40).astype(int); out[ink] = []
        for b in np.unique(q): sel = np.nonzero(q == b)[0]; out[ink].append((int(b), px[sel], py[sel])); n += len(sel)
    fr = []
    if core.FRINGE >= 4:                                                 # the fringe, as to_knots draws it: one thread for every knot and a half
        for edge, sgn in ((core.Y0, -1), (core.Y1, 1)):
            for x in np.arange(core.X0 + kx, core.X1 - kx * .5, kx * 1.5):
                L_ = core.FRINGE * rng.uniform(0.82, 1.04); sway = rng.uniform(-1, 1) * (2.0 + 7.0 * hand); w_ = 0.55; pts = []
                for t in np.linspace(0, 1, 6):
                    xc, yc = warp(np.array(x + sway * t * t), np.array(edge)); pts.append((float(xc), float(yc) + sgn * L_ * t))
                fr.append((np.array([a - w_ for a, b in pts] + [a + w_ for a, b in pts[::-1]]), np.array([b for a, b in pts] + [b for a, b in pts[::-1]])))
    rows = [(j * ky, ky) for j in range(ny) if core.Y0 - ky <= j * ky <= core.Y1]
    return dict(knots=out, fringe=fr, rows=rows, ky=ky, box=(core.X0, core.X1), count=n)
def write_knots_svg(path, inks_hex, paper_hex, nx, D=None):
    """the knotted look as vectors: the carpet read knot by knot (plates_np) and tied as the Blender add-on ties it (the same
    knot_inks, knot_warp, knot_face, the same random draws in the same order), every knot a small shape in the ink it carries.
    every ink at one strength is one compound path; the pile (a knot is lighter at its top) is one strip per row of knots,
    white fading out down the row, over the knots"""
    W, H = core.W, core.H; ny = round(nx * H / W); t0 = time.time()
    if D is None: D = plates_np(nx, ny)
    t_read = time.time() - t0; names = list(core.INK); ink_rgb = {k: hex_srgb(inks_hex[k]) for k in names}; T = tie_knots(D, nx)
    body = [f'<g id="Paper"><rect x="-40" y="-40" width="{W + 80}" height="{H + 80}" fill="{paper_hex}"/></g>']; counts = {"paths": 0, "knots": T["count"], "read_s": round(t_read, 2)}
    for ink in names:
        if ink not in T["knots"]: continue
        ps = []
        for b, X, Y in T["knots"][ink]:
            dd = "".join("M" + " ".join(f"{X[k, c]:.1f} {Y[k, c]:.1f}" for c in range(X.shape[1])) + "Z" for k in range(len(X)))
            ps.append(f'<path id="{ink}_{b * 25:04d}_k{len(ps)}" d="{dd}" fill="{to_hex(tint(ink_rgb[ink], b / 40))}"/>')
        body.append(f'<g id="Knots_{ink}" style="mix-blend-mode:multiply">' + "".join(ps) + "</g>"); counts["paths"] += len(ps)
    if core.PILE > 0:                                                    # the rows of pile: a knot carries less ink at its top
        x0b, x1b = T["box"]; rows = "".join(f'<rect x="{x0b - 6:.1f}" y="{y:.2f}" width="{x1b - x0b + 12:.1f}" height="{h:.2f}" fill="url(#pile)"/>' for y, h in T["rows"])
        body.append(f'<g id="Pile">{rows}</g>'); counts["paths"] += 1
    if T["fringe"]:
        dd = "".join("M" + " ".join(f"{a:.1f} {b:.1f}" for a, b in zip(X, Y)) + "Z" for X, Y in T["fringe"])
        for ink, st in core.THREAD: body.append(f'<g id="Fringe_{ink}" style="mix-blend-mode:multiply"><path id="{ink}_{round(st * 1000):04d}_f" d="{dd}" fill="{to_hex(tint(ink_rgb[ink], st))}"/></g>'); counts["paths"] += 1
    pile = (f'<linearGradient id="pile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity="{core.PILE * 0.6:.3f}"/>'
            f'<stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>')
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{W}px" height="{H:.0f}px" viewBox="0 0 {W} {H:.2f}"><defs>{pile}</defs>' + "".join(body) + "</svg>\n")
    with open(path, "w", encoding="utf-8") as fh: fh.write(svg)
    return counts
def settings_for_core(req):
    """the request (what the Illustrator panel sends) as settings for core.make()"""
    keys = ("border", "guards", "motif", "letters", "repeat", "outline", "lobes", "margin", "fringe", "height", "shaped", "fillup")
    s = dict(name=req.get("carpet", "kashan"), word=str(req.get("word", "אגאב")).strip().upper(), fmt=req.get("fmt", "post"), seed=int(req.get("seed", 0)), way=req.get("way", "classic"),
             dens=float(req.get("dens", 1.0)), abr=float(req.get("abr", 1.0)))
    for k in keys:
        if k in req: s[k] = req[k]
    if req.get("parts"): s["parts"] = req["parts"]
    if req.get("look") == "knotted":                                    # the carpet effect: knots, wool colours, and the feel of the carpet
        s.update(knots=int(req.get("knots", 320)), wool=True)
        for k in ("hand", "knot_shape", "knot_gap", "pile", "wool_depth", "wear", "fade"):
            if k in req: s[k] = req[k]
    return s

def run(req):
    t0 = time.time(); out = req["out"]
    if req.get("dice"):                                             # a throw of the dice: the engine picks, the panel takes what it picked
        rng = np.random.default_rng(int(req.get("dice_seed", time.time_ns() % 2 ** 31)))
        th = core.throw(rng, None if req.get("dice_carpet") else req.get("carpet"), None if req.get("dice_colours") else req.get("way"), bool(req.get("dice_proportions")))
        req = dict(req); req.update({("carpet" if k == "name" else k): v for k, v in th.items()})
    s = settings_for_core(req); err = core.check_word(s["word"])
    if err: raise ValueError(err)
    core.make(**s); t1 = time.time()
    inks = {k: req.get("inks", {}).get(k, core.INK[k]) for k in core.INK}; paper = req.get("paper", core.PAPER)
    counts = write_knots_svg(out, inks, paper, int(core.KNOTS)) if req.get("look") == "knotted" else write_svg(out, inks, paper); t2 = time.time()
    meta = dict(ok=True, svg=out, width=core.W, height=core.H, layout_s=round(t1 - t0, 3), svg_s=round(t2 - t1, 3), counts=counts,
                settings={k: v for k, v in req.items() if k not in ("out",)}, inks=inks, paper=paper, ink_names=INK_NAMES)
    return meta

def catalog(path):
    """what the Illustrator panel offers: carpets, colourways, formats, parts, and the range of every slider"""
    c = dict(carpets=[[k, lab, heb] for k, lab, _d, _f, heb in core.CARPETS], ways=[[w[0], w[1]] for w in core.WAYS], formats=[["post", "Post 4:5"], ["a3", "A3 / A4"], ["story", "Story 9:16"]],
             parts={k: [[v[0], v[1]] for v in vs] for k, vs in core.PART_CHOICES.items()}, part_default=core.PART_DEFAULT,
             limits={k: list(v) for k, v in core.LIMITS.items()}, defaults={k: v for k, v in core.DEFAULTS.items() if isinstance(v, (int, float))}, inks=core.INK, paper=core.PAPER, ink_names=INK_NAMES)
    with open(path, "w", encoding="utf-8") as fh: json.dump(c, fh, ensure_ascii=False, indent=1)
    return c
def main(argv):
    if len(argv) == 3 and argv[1] == "--catalog": catalog(argv[2]); print("catalog", argv[2]); return 0
    if len(argv) == 2 and argv[1].endswith(".json"):
        req = json.load(open(argv[1], encoding="utf-8"))
    else:
        req = {}; it = iter(argv[1:])
        for a in it:
            if a.startswith("--"): v = next(it); req[a[2:]] = json.loads(v) if v[:1] in "{[0123456789-" or v in ("true", "false") else v
    out = req.get("out", os.path.join(HERE, "carpet.svg")); req["out"] = out; meta_path = os.path.splitext(out)[0] + ".json"
    try: meta = run(req)
    except Exception as e:
        import traceback; meta = dict(ok=False, error=str(e), trace=traceback.format_exc())
    with open(meta_path + ".tmp", "w", encoding="utf-8") as fh: json.dump(meta, fh, ensure_ascii=False, indent=1)
    os.replace(meta_path + ".tmp", meta_path)                    # whole or not at all: the Illustrator script waits for this file
    print(json.dumps({k: meta.get(k) for k in ("ok", "svg", "error", "layout_s", "svg_s", "counts")}, ensure_ascii=False))
    return 0 if meta.get("ok") else 1

if __name__ == "__main__": sys.exit(main(sys.argv))
