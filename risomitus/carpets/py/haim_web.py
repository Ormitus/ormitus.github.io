"""The bridge between the page and the carpets' engine, run in the browser by Pyodide. The page asks; this lays out with
the same core.py as the Blender add-on (through the Illustrator engine, haim_engine.py) and answers in strings and bytes.

  layout(req)   -> lay out; the flat print as SVG, or for the knotted look one grey plate per ink (the page reads them)
  tie(D, nx)    -> tie the knots from the inks the page read at every knot; bytes the page draws
  knot_svg(...) -> the knotted carpet as a vector SVG, for export
  flat_svg(...) -> the flat print as SVG with the given inks, for export"""
import json, os, time
import numpy as np
import haim_engine as E
core = E.core
TMP = "/tmp/haim"; os.makedirs(TMP, exist_ok=True)
STATE = {}

def catalog():
    p = os.path.join(TMP, "catalog.json"); E.catalog(p); return open(p, encoding="utf-8").read()

def _read(path): s = open(path, encoding="utf-8").read(); os.remove(path); return s

def layout(req_json):
    req = json.loads(req_json); t0 = time.time()
    if req.get("dice"):
        rng = np.random.default_rng(int(req.get("dice_seed", 1)))
        th = core.throw(rng, None if req.get("dice_carpet") else req.get("carpet"), None if req.get("dice_colours") else req.get("way"), bool(req.get("dice_proportions")))
        req.update({("carpet" if k == "name" else k): v for k, v in th.items()})
    s = E.settings_for_core(req); err = core.check_word(s["word"])
    if err: return json.dumps(dict(ok=False, error=err), ensure_ascii=False)
    try: core.make(**s)
    except Exception as e: return json.dumps(dict(ok=False, error=str(e)), ensure_ascii=False)
    inks = {k: req.get("inks", {}).get(k, core.INK[k]) for k in core.INK}; paper = req.get("paper", core.PAPER); t1 = time.time()
    out = dict(ok=True, width=core.W, height=core.H, look=req.get("look", "print"), settings={k: v for k, v in req.items() if k not in ("inks", "paper")}, layout_s=round(t1 - t0, 3))
    if req.get("look") == "knotted":
        nx = int(core.KNOTS); ny = round(nx * core.H / core.W); out.update(nx=nx, ny=ny)
        names = list(core.INK); out["plate_inks"] = [names[:3], names[3:]]          # three inks in the red, green and blue of one plate, the fourth in the red of another
        out["plates"] = []
        for group in out["plate_inks"]:
            p = os.path.join(TMP, "plate.svg"); E.write_svg(p, inks, paper, only=group); out["plates"].append(_read(p))
        out["thread"] = [[k, v] for k, v in core.THREAD]; out["pile"] = core.PILE
    else:
        p = os.path.join(TMP, "flat.svg"); c = E.write_svg(p, inks, paper); out["svg"] = _read(p); out["counts"] = c
    out["svg_s"] = round(time.time() - t1, 3); STATE["inks"], STATE["paper"] = inks, paper
    return json.dumps(out, ensure_ascii=False)

def _D(buf, nx, ny):
    if hasattr(buf, "to_py"): buf = buf.to_py()                       # a JavaScript Uint8Array arrives as a proxy; to_py() is a memoryview
    a = np.frombuffer(bytes(buf), dtype=np.float32).reshape(len(core.INK), ny, nx); return {k: a[i].astype(float) for i, k in enumerate(core.INK)}

def tie(buf, nx, ny):
    """the knots as one Float32 buffer of corner points and a JSON index: for every ink and strength, where its knots start
    and how many; then the fringe threads and the rows of pile"""
    nx, ny = int(nx), int(ny); t0 = time.time(); T = E.tie_knots(_D(buf, nx, ny), nx); parts, index, off = [], [], 0
    for ink, groups in T["knots"].items():
        for b, X, Y in groups:
            xy = np.stack([X, Y], 2).astype(np.float32).ravel(); parts.append(xy); index.append([ink, b, off, X.shape[0], X.shape[1]]); off += len(xy)
    fr = []
    for X, Y in T["fringe"]: xy = np.stack([X, Y], 1).astype(np.float32).ravel(); parts.append(xy); fr.append([off, len(X)]); off += len(xy)
    data = np.concatenate(parts) if parts else np.zeros(0, np.float32)
    meta = dict(index=index, fringe=fr, rows=[[float(y), float(h)] for y, h in T["rows"]], box=list(map(float, T["box"])), count=int(T["count"]), tie_s=round(time.time() - t0, 3))
    return json.dumps(meta), data.tobytes()

def knot_svg(buf, nx, ny, inks_json, paper):
    p = os.path.join(TMP, "knots.svg"); E.write_knots_svg(p, json.loads(inks_json), paper, int(nx), D=_D(buf, int(nx), int(ny))); return _read(p)

def flat_svg(inks_json, paper):
    p = os.path.join(TMP, "flat_export.svg"); E.write_svg(p, json.loads(inks_json), paper); return _read(p)

# ---------------------------------------------------------------- live: geometry for the page to draw, and the knots' random fields
def _settings(req):
    if req.get("dice"):
        rng = np.random.default_rng(int(req.get("dice_seed", 1)))
        th = core.throw(rng, None if req.get("dice_carpet") else req.get("carpet"), None if req.get("dice_colours") else req.get("way"), bool(req.get("dice_proportions")))
        req.update({("carpet" if k == "name" else k): v for k, v in th.items()})
    return req, E.settings_for_core(req)

def geometry(req_json):
    """lay out, and answer with the carpet as plain geometry: every level's paper and inks, merged by strength into groups
    of closed outlines (oriented: filled one way round, holes the other), a gradient's spec where an ink's strength changes
    over a shape. no colour and no SVG: the page draws it, recolours it, writes the plates and the export itself.
    returns (meta json, points as float32 bytes, loops as int32 bytes [first point, count])"""
    req, s = _settings(json.loads(req_json)); t0 = time.time(); err = core.check_word(s["word"])
    if err: return json.dumps(dict(ok=False, error=err), ensure_ascii=False), b"", b""
    try: core.make(**s)
    except Exception as e: return json.dumps(dict(ok=False, error=str(e)), ensure_ascii=False), b"", b""
    t1 = time.time(); names = list(core.INK); pts, loops, groups = [], [], []; n = [0]; pieces = 0
    def add(L):
        first = len(loops)
        for p in L: pts.append(p.astype(np.float32).ravel()); loops.append((n[0], len(p))); n[0] += len(p)
        return first, len(L)
    for lv in sorted(core.LV):
        d = core.LV[lv]
        for key in ["paper"] + names:
            if key not in d: continue
            merged = {}
            for v, f, a in d[key]:
                if len(v) == 0: continue
                L, widen = E.piece_loops(v, f)
                if not L: continue
                pieces += 1
                spec, amt = (None, 1.0) if key == "paper" else E.grad_spec(a, v)
                if amt < 0.004 and key != "paper": continue
                if spec is not None: first, cnt = add(L); groups.append([lv, key, round(amt, 4), round(widen, 2), first, cnt, spec])
                else: merged.setdefault((round(amt * 1000), round(widen, 1)), []).extend(L)
            for (milli, widen), L in merged.items(): first, cnt = add(L); groups.append([lv, key, milli / 1000, widen, first, cnt, None])
    P = np.concatenate(pts) if pts else np.zeros(0, np.float32); Lp = np.array(loops, np.int32).ravel()
    meta = dict(ok=True, width=core.W, height=core.H, look=req.get("look", "print"), settings={k: v for k, v in req.items() if k not in ("inks", "paper")},
                groups=groups, pieces=pieces, box=[core.X0, core.X1, core.Y0, core.Y1], fringe=core.FRINGE, thread=[[k, v] for k, v in core.THREAD],
                inks=names, seed=int(core.SEED), layout_s=round(t1 - t0, 3), geo_s=round(time.time() - t1, 3))
    return json.dumps(meta, ensure_ascii=False), P.tobytes(), Lp.tobytes()

def tie_inputs(spec_json):
    """the knots' random fields, drawn exactly as the Blender add-on draws them (the same seeds, the same order): the sway's
    phases, every knot's and every row's tone, the fringe's lengths and sways, the noise of wear (its patches and its fray
    apart, so the page adds them in the add-on's order), the direction of fade. stateless: the page sends the carpet's seed,
    size and edges, so a carpet it keeps can have them at any time. the page ties the knots itself from these"""
    sp = json.loads(spec_json); nx = int(sp["nx"]); W, H = sp["width"], sp["height"]; X0, X1 = sp["box"][:2]; FR = sp["fringe"]; seed = int(sp["seed"])
    ny = round(nx * H / W); kx = W / nx
    rng = np.random.default_rng(4242 + seed); ph = rng.uniform(0, 2 * np.pi, 6); rk = rng.random((ny, nx)); rr = rng.random(ny); fr = []
    if FR >= 4:
        for _edge in (0, 1):
            for _x in np.arange(X0 + kx, X1 - kx * .5, kx * 1.5): fr += [float(rng.uniform(0.82, 1.04)), float(rng.uniform(-1, 1))]
    r2 = np.random.default_rng(9100 + seed)
    fA = core._smooth_noise(r2, ny, nx, 7, 5) * .55 + core._smooth_noise(r2, ny, nx, 23, 17) * .25; fB = r2.normal(0, .035, (ny, nx))
    fade_a = float(np.random.default_rng(9200 + seed).uniform(0, 2 * np.pi))
    meta = dict(nx=nx, ny=ny, ph=ph.tolist(), rr=rr.tolist(), fringe=fr, fade_a=fade_a)
    return json.dumps(meta), np.concatenate([rk.ravel(), fA.ravel(), fB.ravel()]).astype(np.float64).tobytes()
