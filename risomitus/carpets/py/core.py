"""HAIM CARPETS — the engine.
A carpet is built as a carpet is knotted: one thing laid over another. Every level has its own paper and its own
four inks (pink, yellow, aqua, blue — real transparent materials, so one ink over another is an overprint done by the
renderer). A shape is cut clean out of what is under it, and letters are cut clean out of the shape. Carpet colours
(madder red, indigo, gold ...) are mixed from the four inks printing over each other.
The rules that never change: only the letters of the word are used; the word is always whole and in order — rows read
from the right, columns from the top, rings read round from the right; the word as a block of four is a unit.
Design units: 1080 wide, 1350 (4:5) or 1920 (9:16) high, y down. One design unit = UNIT metres in the scene."""
import json, math, os, re
import numpy as np
try: import bpy, bmesh                     # inside Blender; the layout itself also runs without it (the Illustrator version)
except ImportError: bpy = bmesh = None

HERE = os.path.dirname(os.path.abspath(__file__))
PATHS = json.load(open(os.path.join(HERE, "haim_paths.json"), encoding="utf-8"))
CAP = 525.0; PI = math.pi; BL = 14; UNIT = 0.01          # BL: the level the borders are laid on, over the field
LIFT = 50.0                                               # the carpet hangs this many metres up, and its camera sees only a thin slice there, so nothing else in the scene gets into the picture
INK = {"pink": "#FF48B0", "yellow": "#FFE800", "aqua": "#5EC8E5", "blue": "#0078BF"}
PAPER = "#F2EDE1"
# ---- the state of the carpet being made; set by make()
W, H = 1080, 1350; X0, X1, Y0, Y1 = 26, 1054, 68, 1282
WORDL = "אגאב"; N = 4; WMAX = 569.0; WSUM = 2028 / 525; STORY = False; SEED = 0; DENS = 1.0; ABR = 1.0; ROLE = {}; LV = {}; RNG = None
# ---- the proportions (all 1.0 / the values below = the carpets exactly as designed)
BORD = 1.0      # how wide the borders are
GUARDS = 2      # 2 = all the guard stripes, 1 = without the stripes drawn in knots, 0 = the wide border alone
MOT = 1.0       # how large the main motif is (medallion, niche, boteh, gul, wheel)
LET = 1.0       # how large the big letters are
REP = 1.0       # how many times a repeating motif repeats (boteh, guls, lozenges)
OUTL = 1.0      # how thick the lines round letters are (0 = none)
LOBE = 0        # lobes of the main medallion (0 = as designed)
MARGIN = 26.0   # paper left at the sides of the carpet
FRINGE = 49.0   # how long the fringe is (0 = none)
INKLIN = {}; PAPERLIN = None      # the four inks and the paper as linear colours; filled in below and by make()
FIELD = None                      # the box of the field inside the borders, noted when the borders are laid
KNOTS = 0       # 0 = the flat print. above 0 the carpet is knotted: so many knots across the sheet, every edge stepped to them
WOOL = False    # carpet colours as dyed wool (deeper, fewer bright tints) instead of as bright print
HAND = 0.5      # how much the hand shows in a knotted carpet: edges that are not ruled, knots that are not all one tone
KSHAPE = "cut"  # the shape of a knot: cut (its two top corners cut), round, square
KGAP = 0.2      # how much paper shows between knots (0 = none)
PILE = 0.2      # how much less ink a knot carries at its top than at its foot: the rows of pile
WDEPTH = 1.0    # how far the colours go from the bright print (0) to dyed wool (1), in the knotted look
WEAR = 0.0      # worn patches, more in the middle, where the pile is gone and the warp shows
FADE = 0.0      # sun-fading, stronger towards one side

# ---------------------------------------------------------------- the letters
def lin(hexs):
    def f(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexs.lstrip("#"); return (f(h[0:2]), f(h[2:4]), f(h[4:6]), 1.0)
INKLIN = {k: lin(v) for k, v in INK.items()}; PAPERLIN = lin(PAPER)
def latin(ch): return ch.isascii()
def subpaths(ch):
    """the outline of a letter. a Latin letter comes out turned over left to right: the layout is made from the right, as
    Hebrew reads, and for a Latin word make() turns the finished carpet over, so the letters stand right and read from the left"""
    out, cur, x, y = [], [], 0.0, 0.0
    for cmd, body in re.findall(r"([MLHVZ])([^MLHVZ]*)", PATHS[ch]["d"]):
        n = [float(v) for v in body.replace(",", " ").split()]
        if cmd == "M":
            if cur: out.append(cur)
            x, y = n[0], n[1]; cur = [(x, y)]
            for i in range(2, len(n), 2): x, y = n[i], n[i + 1]; cur.append((x, y))
        elif cmd == "L":
            for i in range(0, len(n), 2): x, y = n[i], n[i + 1]; cur.append((x, y))
        elif cmd == "H":
            for v in n: x = v; cur.append((x, y))
        elif cmd == "V":
            for v in n: y = v; cur.append((x, y))
        elif cmd == "Z":
            if cur: out.append(cur); cur = []
    if cur: out.append(cur)
    for p in out:
        if len(p) > 1 and abs(p[0][0] - p[-1][0]) < 1e-6 and abs(p[0][1] - p[-1][1]) < 1e-6: p.pop()
    return [[(-x, y) for x, y in reversed(p)] for p in out] if latin(ch) else out
_tri = {}
def tri(ch, grow=0.0):
    """the letter as a flat filled mesh in its own units (y down, centred); grow widens the outline"""
    key = (ch, round(grow, 2))
    if key in _tri: return _tri[key]
    if bpy is None:                         # without Blender: the outline itself, one face per closed path (the vector exporters draw it as a path; grow becomes a stroke)
        v, f = [], []
        for pts in subpaths(ch): b = len(v); v += pts; f.append(tuple(range(b, b + len(pts))))
        _tri[key] = (np.array(v, np.float64), f); return _tri[key]          # the font's own units, as Blender's triangulation keeps them (y down, centred)
    cu = bpy.data.curves.new("hc_tmp", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.offset = grow / CAP
    for pts in subpaths(ch):
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        for i, (x, y) in enumerate(pts): sp.points[i].co = (x / CAP, -y / CAP, 0, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new("hc_tmp", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    v = np.array([(p.co.x * CAP, -p.co.y * CAP) for p in me.vertices], np.float64)
    f = [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
    _tri[key] = (v, f); return _tri[key]
DESC = "קךןףץ"
def lift(ch):
    """letters keep their true size and their place on the line: ל rises above it, ק ך ן ף ץ hang below it, י sits at the top"""
    h = PATHS[ch]["h"]
    return -(h - CAP) / 2 if ch == "ל" else (h - CAP) / 2 if ch in DESC else -(CAP - h) / 2 if ch == "י" else 0.0
def gw(ch, cap): return PATHS[ch]["w"] / CAP * cap
def glyph(ch, cx, cy, cap, a=1.0, rot=0.0, grow=0.0):
    k = cap / CAP; v, f = tri(ch, grow); c, s = math.cos(rot), math.sin(rot)
    x = v[:, 0] * k; y = (v[:, 1] + lift(ch)) * k
    V = np.stack([cx + x * c - y * s, cy + x * s + y * c], 1); _reg(V, 1, cx, cy, cap, s, -c)          # a letter; its up is (sin, -cos) of its turn
    if bpy is None: GLYPH[id(V)] = (V, grow * k)                                                        # a letter as a path: its outline and how far it is widened (a stroke)
    return (V, f, a)
def rect(x0, y0, x1, y1, a=1.0, n=1):
    xs = np.linspace(x0, x1, n + 1); ys = np.linspace(y0, y1, n + 1); v = np.array([(x, y) for y in ys for x in xs])
    if CTX: _reg(v, 2, CTX[-1][0], CTX[-1][1], CTX[-1][2])
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    return (v, f, a)
def _clip_np(p, x0, y0, x1, y1):
    """clip() without Blender: every face cut against the box (Sutherland-Hodgman; faces are triangles and convex quads),
    fanned into triangles, and points that fall together joined, so the piece keeps one outline"""
    V = np.asarray(p[0], float); P, F = [], []
    for face in p[1]:
        poly = [tuple(V[i]) for i in face]
        for k, c in ((0, x0), (0, x1), (1, y0), (1, y1)):
            keep = (lambda q, k=k, c=c: q[k] >= c) if c in (x0, y0) else (lambda q, k=k, c=c: q[k] <= c)
            out = []
            for i in range(len(poly)):
                a, b = poly[i - 1], poly[i]
                if keep(b):
                    if not keep(a): t = (c - a[k]) / (b[k] - a[k]); out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
                    out.append(b)
                elif keep(a): t = (c - a[k]) / (b[k] - a[k]); out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            poly = out
            if not poly: break
        if len(poly) >= 3: b = len(P); P += poly; F += [(b, b + i, b + i + 1) for i in range(1, len(poly) - 1)]
    if not P: return (np.zeros((0, 2)), [], p[2])
    P = np.array(P); key = np.round(P / 1e-4).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); F = [tuple(int(inv[i]) for i in f) for f in F]; F = [f for f in F if len(set(f)) == 3]
    return (P[first], F, p[2])
def clip(p, x0, y0, x1, y1):
    """keep the part of a piece inside a box: cut clean, as with a blade"""
    if bmesh is None: return _clip_np(p, x0, y0, x1, y1)
    bm = bmesh.new(); vs = [bm.verts.new((x, y, 0)) for x, y in p[0]]
    for face in p[1]:
        try: bm.faces.new([vs[i] for i in face])
        except ValueError: pass
    for co, no in (((x0, 0, 0), (1, 0, 0)), ((x1, 0, 0), (-1, 0, 0)), ((0, y0, 0), (0, 1, 0)), ((0, y1, 0), (0, -1, 0))):
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, dist=1e-5, plane_co=co, plane_no=no, clear_inner=True)
    bm.verts.index_update()
    v = np.array([(q.co.x, q.co.y) for q in bm.verts]).reshape(-1, 2); f = [tuple(q.index for q in fc.verts) for fc in bm.faces]
    bm.free(); return (v, f, p[2])          # a piece cut by the border stays where it is (it is not registered as an element)

# ---------------------------------------------------------------- elements: what moves together
FILLUP = 1.0; NAME = [""]
FILLS = {"gabbeh": (46, 22, None), "herati": (40, 13, None), "qashqai": (34, 14, None), "aubusson": (40, 18, None), "ardabil": (40, 14, None), "minakhani": (34, 14, None), "harshang": (46, 14, None), "holbein": (34, 14, None),
         "lotto": (30, 13, None), "compartment": (34, 14, None), "vase": (30, 13, None), "chelaberd": (58, 18, None), "ningxia": (40, 18, None), "bidmajnun": (36, 15, None), "hamsa": (38, 14, None), "pomegranate": (34, 14, None),
         "birdushak": (40, 14, None), "spiral": (44, 18, None), "grammar": (46, 14, None), "kazak": (34, 16, None)}          # which carpets are filled: the largest flower, the smallest, the colours (None = by the ground)
GLYPH = {}        # without Blender: id(points) -> (points, widen): the pieces that are letters, drawn as outlines
REG = {}          # id(points of a piece) -> (points, kind, cx, cy, gx, gy, in_group, ux, uy, size, gsize, round, gdir); kind 1 = letter, 2 = motif
GRP = []          # the groups being drawn: (cx, cy, size, dir); letters and motifs drawn inside turn about the group's centre
CTX = []          # a motif drawn of plain boxes (a stamp, a stepped lozenge): (cx, cy, size)
def _reg(v, kind, cx, cy, size, ux=0.0, uy=-1.0, rnd=True):
    g = GRP[-1] if GRP else None
    if g is not None and g[0] is None: g = None                                    # a group that must not turn (a medallion cut by a corner)
    if g is None: gx, gy, ing, gs, gd = cx, cy, 1.0 if kind == 2 else 0.0, size, 1.0
    else: gx, gy, ing, gs, gd = g[0], g[1], 1.0, g[2], g[3]
    REG[id(v)] = (v, kind, float(cx), float(cy), float(gx), float(gy), ing, float(ux), float(uy), float(size), float(gs), bool(rnd), float(gd))
    return v
def _carry(old, new, cx=None, cy=None, ang=0.0):
    """a piece moved or bent stays the element it was (turned about a point: its centre turns with it)"""
    m = REG.get(id(old))
    if m is None: return new
    ex, ey = m[2], m[3]
    if cx is not None:
        c, s_ = math.cos(ang), math.sin(ang); dx, dy = ex - cx, ey - cy; ex, ey = cx + dx * c - dy * s_, cy + dx * s_ + dy * c
    REG[id(new)] = (new,) + m[1:2] + (ex, ey) + m[4:]; return new
def _group(ix=0, iy=1, isz=None, sign=1.0, quad_kw=None):
    """everything a function draws turns about the centre given by its arguments ix, iy"""
    def deco(f):
        def w(*a, **k):
            cx, cy = float(a[ix]), float(a[iy]); size = float(a[isz]) if isz is not None and len(a) > isz else 60.0
            if quad_kw and k.get(quad_kw): GRP.append((None, None, 0.0, 0.0))
            else: GRP.append((cx, cy, size, sign))
            try: return f(*a, **k)
            finally: GRP.pop()
        w.__name__, w.__doc__ = f.__name__, f.__doc__; return w
    return deco
def _boxes(ix, iy, size):
    """the boxes a function draws are one motif, centred at its arguments ix, iy"""
    def deco(f):
        def w(*a, **k):
            CTX.append((float(a[ix]), float(a[iy]), float(size(a))))
            try: return f(*a, **k)
            finally: CTX.pop()
        w.__name__, w.__doc__ = f.__name__, f.__doc__; return w
    return deco

# ---------------------------------------------------------------- levels and colours
COL = {"ivory": [], "cream": [("yellow", .16)], "gold": [("yellow", 1), ("pink", .17)], "amber": [("yellow", 1), ("pink", .42)],
       "red": [("pink", 1), ("yellow", .8), ("blue", .26)], "cherry": [("pink", 1), ("yellow", .9), ("blue", .2)], "scarlet": [("pink", 1), ("yellow", 1)], "wine": [("pink", 1), ("yellow", .6), ("blue", .55)],
       "rose": [("pink", .5), ("yellow", .1)], "pink": [("pink", 1)], "indigo": [("blue", 1), ("pink", .82)], "navy": [("blue", 1), ("pink", .35)],
       "blue": [("blue", 1)], "sky": [("aqua", 1)], "pale": [("aqua", .45)], "teal": [("aqua", 1), ("blue", .45)], "green": [("yellow", 1), ("blue", .78)],
       "olive": [("yellow", 1), ("blue", .5), ("pink", .3)], "plum": [("pink", .9), ("aqua", 1)], "black": [("blue", 1), ("pink", 1), ("yellow", .8)]}
def _s(s, a):
    if not callable(s) and not callable(a): return s * a
    return lambda x, y: (s(x, y) if callable(s) else s) * (a(x, y) if callable(a) else a)
COLW = {"red": [("pink", 1), ("yellow", .85), ("blue", .5)], "cherry": [("pink", 1), ("yellow", 1), ("blue", .3)], "scarlet": [("pink", 1), ("yellow", 1), ("blue", .12)],
        "wine": [("pink", 1), ("yellow", .7), ("blue", .7)], "indigo": [("blue", 1), ("pink", .65), ("yellow", .35)], "navy": [("blue", 1), ("pink", .45), ("yellow", .3)],
        "blue": [("blue", 1), ("pink", .28)], "gold": [("yellow", .9), ("pink", .28), ("blue", .1)], "amber": [("yellow", 1), ("pink", .5), ("blue", .1)],
        "sky": [("aqua", .7), ("blue", .22), ("pink", .1)], "pale": [("aqua", .4), ("blue", .08)], "teal": [("aqua", 1), ("blue", .6), ("yellow", .3)],
        "rose": [("pink", .5), ("yellow", .45), ("blue", .08)], "pink": [("pink", .85), ("yellow", .3), ("blue", .06)], "green": [("yellow", 1), ("blue", .8), ("pink", .25)],
        "olive": [("yellow", 1), ("blue", .55), ("pink", .4)], "plum": [("pink", .9), ("aqua", .9), ("blue", .3)], "cream": [("yellow", .14), ("pink", .04)]}      # the same colours as dyed wool
def _col(c):
    if not WOOL or c not in COLW: return COL[c]
    if WDEPTH >= 1.0: return COLW[c]
    a, b = dict(COL[c]), dict(COLW[c]); return [(k, (1 - WDEPTH) * a.get(k, 0.0) + WDEPTH * b.get(k, 0.0)) for k in INK if k in a or k in b]          # between print and wool
USED = set()                                                     # the carpet colours the carpet laid out last uses, by name
def _rc(c):
    """a colour, through the colourway"""
    if not isinstance(c, str): return c
    c = ROLE.get(c, c); USED.add(c); return _col(c)
def _add(lv, key, p): LV.setdefault(lv, {}).setdefault(key, []).append(p)
def glaze(c, p, lv, a=1.0):
    """ink laid over what is there: it prints through"""
    for ink, s in _rc(c): _add(lv, ink, (p[0], p[1], _s(s, a)))
def paint(c, p, lv, a=1.0):
    """a clean colour: what is under it is cut away first"""
    if c is None: return
    if isinstance(c, str) and c[0] == "~": return glaze(c[1:], p, lv, a)
    if lv > 0: _add(lv, "paper", p)
    glaze(c, p, lv, a)
# ---------------------------------------------------------------- pieces
def box(x, y, w, h, n=1): return rect(x, y, x + w, y + h, 1.0, n)
def wl(i): return WORDL[i % N]
def cl(ch, x, y, w, h, fill=0.7): return glyph(ch, x + w / 2, y + h / 2, min(w, h) * fill * CAP / WMAX)
def blob(cx, cy, rf, seg=288, rings=6):
    """a shape drawn round a centre: rf(angle) is how far its edge lies in each direction"""
    th = np.linspace(0, 2 * PI, seg, endpoint=False); R = rf(th); ts = np.linspace(0, 1, rings + 1)[1:]
    v = [(cx, cy)] + [(cx + R[i] * t * math.cos(th[i]), cy + R[i] * t * math.sin(th[i])) for t in ts for i in range(seg)]
    f = [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
    for j in range(rings - 1):
        for i in range(seg): p, q = 1 + j * seg + i, 1 + j * seg + (i + 1) % seg; f.append((p, q, q + seg, p + seg))
    V = np.array(v); _reg(V, 2, cx, cy, float(R.max()), rnd=float(R.min()) > 0.62 * float(R.max()))          # a long shape (an oval, a niche) does not turn
    return (V, f, 1.0)
def circ(R): return lambda th: np.full_like(th, R)
def lobes(R, n, d, p=0.7, ph=0.0): return lambda th: R * (1 - d * (1 - np.abs(np.sin(n * (th - ph) / 2)) ** p))     # n round lobes
def star(R, n, d, ph=0.0): return lambda th: R * (1 - d * np.abs(np.sin(n * (th - ph) / 2)))                           # n points
def oval(A, B, q=2.0): return lambda th: (np.abs(np.cos(th) / A) ** q + np.abs(np.sin(th) / B) ** q) ** (-1 / q)      # q=2 an oval, q=1 a lozenge
def times(f, g): return lambda th: f(th) * g(th)
def rad(cx, cy, r, a0, a1): return lambda x, y: a0 + (a1 - a0) * np.clip(np.hypot(x - cx, y - cy) / r, 0, 1)
def abrash(seed, lo, hi, y0, y1, bmin=24, bmax=130):
    """the wool was dyed in batches: the ground changes tone in bands across the carpet"""
    rng = np.random.default_rng(seed + 7919 * SEED); ys, vs, y = [], [], y0
    while y < y1: h = rng.uniform(bmin, bmax); v = rng.uniform(lo, hi); ys += [y + 2, y + h - 2]; vs += [v, v]; y += h
    ys, vs = np.array(ys), np.array(vs); return lambda x, yy: np.interp(yy, ys, vs)
def contour(ch, cx, cy, cap, rings, lv, rot=0.0):
    """a letter with lines drawn round it, as every motif in a carpet is outlined. rings = [fill, (colour, width), ...] outward"""
    g = sum(w for _, w in rings[1:]) * OUTL; k = lv
    for c, w in reversed(rings[1:]):
        if w * OUTL > 0.05: paint(c, glyph(ch, cx, cy, cap, 1.0, rot, g * CAP / cap), k)
        g -= w * OUTL; k += 1
    paint(rings[0], glyph(ch, cx, cy, cap, 1.0, rot), k); return k
@_group(0, 1, 2, -1.0, quad_kw="quad")
def ring(cx, cy, r, cap, nw, c, lv, th0=-90.0, inward=False, a=1.0, line=None, quad=False):
    """the word nw times round a circle, read from the right. th0 = where the middle of the first word sits.
    a word too long to go round nw times goes round fewer times; if once is still too many the letters shrink.
    quad: whole words in every quarter of the circle (for a medallion that a corner cuts into a quarter)"""
    need = sum(gw(ch, cap) for ch in WORDL); step = 4 if quad else 1
    while nw > step and 2 * PI * r / nw < need: nw -= step
    if 2 * PI * r / nw < need: cap *= 2 * PI * r / nw / need * 0.97
    if quad: th0 = 180.0 / nw
    ws = [gw(ch, cap) for ch in WORDL]; g = (2 * PI * r / nw - sum(ws)) / N; d = 1 if inward else -1
    for k in range(nw):
        s = -(sum(ws) + N * g) / 2
        for m, ch in enumerate(WORDL):
            th = math.radians(th0) + d * ((s + g / 2 + ws[m] / 2) / r + k * 2 * PI / nw); rot = th + (-PI / 2 if inward else PI / 2)
            px, py = cx + r * math.cos(th), cy + r * math.sin(th)
            if line: contour(ch, px, py, cap, [c, line], lv, rot)
            else: paint(c, glyph(ch, px, py, cap, 1.0, rot), lv, a)
            s += ws[m] + g
def blockpos(cx, cy, cap, gap=0.16, gapy=None):
    """where the letters sit when the word is set as a block: four letters are two over two, other lengths the squarest
    block there is; every row reads from the right, a short last row sits in the middle. returns the places and the letter size"""
    cols = math.ceil(math.sqrt(N)); rows = math.ceil(N / cols); cap = cap * 2 / max(cols, rows)
    px, py = cap * (WMAX / CAP + gap), cap * (1 + (gap if gapy is None else gapy)); out = []
    for i, ch in enumerate(WORDL):
        r, q = divmod(i, cols); nrow = min(cols, N - r * cols); out.append((ch, cx + ((nrow - 1) / 2 - q) * px, cy + (r - (rows - 1) / 2) * py))
    return out, cap
@_group(0, 1, 2)
def block(cx, cy, cap, c, lv, gap=0.16, line=None, echo=None):
    """the word as a block: אג over אב"""
    places, cap = blockpos(cx, cy, cap, gap)
    for ch, px, py in places:
        if echo: glaze(echo[0], glyph(ch, px + echo[1], py + echo[1], cap), lv)
        if line: contour(ch, px, py, cap, [c] + list(line), lv + 1)
        else: paint(c, glyph(ch, px, py, cap), lv + 1)
@_boxes(1, 2, lambda a: a[3] * max(len(a[0]), len(a[0][0])) / 2)
def stamp(rows, cx, cy, s, cmap, lv):
    """a small motif drawn in knots; with PURE, a star of the word in its place"""
    if PURE: rose(cx, cy, len(rows[0]) * s * .7, cmap.get("X") or next(iter(cmap.values())), lv); return
    h, w = len(rows), len(rows[0])
    for j, r in enumerate(rows):
        for i, chx in enumerate(r):
            if chx in cmap: paint(cmap[chx], box(cx + (i - w / 2) * s, cy + (j - h / 2) * s, s, s), lv)
STAR8 = ["...X...", ".X.X.X.", "..XXX..", "XXXOXXX", "..XXX..", ".X.X.X.", "...X..."]
DIAM = ["..X..", ".XOX.", "XOOOX", ".XOX.", "..X.."]

# ---------------------------------------------------------------- shapes made of letters (1.4)
PURE = True     # every shape is made of letters: a line is the word set along it, a star is the word turned out from a heart, a
                # filled figure is rows of the word in its colour; nothing is drawn that is not a letter, a plain ground or a rule.
                # False: the carpets of before 1.4 as designed, with their small drawn stars, lozenges, teeth and leaves
def group(cx, cy, size):
    """with group(...): what is drawn inside is one motif and turns about (cx, cy) in the moving pattern"""
    class _G:
        def __enter__(self_): GRP.append((float(cx), float(cy), float(size), 1.0))
        def __exit__(self_, *a): GRP.pop()
    return _G()
def rose(cx, cy, R, c, lv, line=None, inward=False, th0=-90.0):
    """a star, a flower, a knot of the carpet: the word turned out from a heart, read round from the right, as large as goes inside R"""
    cap = R * 0.62; ring(cx, cy, R - cap * 0.5, cap, 1, c, lv, th0, inward, line=line)
def wcurve(pts, cap, c, lv, nw=None, gap=0.06, line=None, space=0.7):
    """a line made of the word: the word set along a path (points), whole words, as many as fit (or nw), spread evenly; every
    letter turned to the path. it is read from the right: a path that runs to the right is taken from its other end, an
    upright one from its top. a word too long for the path is set smaller. returns the letter size used"""
    P = np.asarray(pts, float)
    if abs(P[-1, 0] - P[0, 0]) > 0.35 * abs(P[-1, 1] - P[0, 1]):
        if P[-1, 0] > P[0, 0]: P = P[::-1]
    elif P[-1, 1] < P[0, 1]: P = P[::-1]
    d = np.diff(P, axis=0); seg = np.hypot(d[:, 0], d[:, 1]); cum = np.concatenate([[0.0], np.cumsum(seg)]); L = float(cum[-1])
    if L <= 0: return cap
    if SHAPED and nw == 1 and not line:                                                      # one word to a line: it fills the line, as a leaf does
        w_ = min(max(cap * 1.7, 13.0), L / WSUM * 1.5); wband(P, lambda t: w_ * (.62 + .38 * np.sin(PI * np.asarray(t))), c, lv, 1); return w_
    unit = WSUM + gap * (N - 1); fit = L * 0.98 / unit                                  # the largest letter at which one word fits the path
    if TYPESC and PURE: cap = snap(min(cap, fit * 1.15), fit)                               # a size of the type scale (it may run a little past a short path)
    elif cap > fit: cap = fit
    wlen = unit * cap; WCAPS.append(cap)
    nw = max(1, min(nw or 10 ** 6, int((L + space * cap) // (wlen + space * cap)))); free = L - nw * wlen
    for k in range(nw):
        s0 = free * (k + .5) / nw + k * wlen
        for ch in WORDL:
            w = gw(ch, cap); t = s0 + w / 2; i = min(len(seg) - 1, max(0, int(np.searchsorted(cum, t) - 1))); f = (t - cum[i]) / seg[i] if seg[i] > 0 else 0.0
            x, y = P[i] + d[i] * f; rot = math.atan2(-d[i, 1], -d[i, 0])
            if line: contour(ch, x, y, cap, [c, line], lv, rot)
            else: paint(c, glyph(ch, x, y, cap, 1.0, rot), lv)
            s0 += w + gap * cap
    return cap
TS = (120.0, 76.0, 46.0, 30.0, 19.0, 12.0)          # the type scale: every line of the word is set at one of these sizes (times the letter size), so a carpet has a few sizes, not every size
TYPESC = True; WCAPS = []
def snap(target, fit):
    """the largest size of the type scale up to target; below the smallest, the smallest if the word can still be read on the
    path (it may run past it by half), or the path's own size when the path is too short for any"""
    for s in TS:
        if s * LET <= target + 1e-9: return s * LET
    m = TS[-1] * LET; return m if m <= fit * 1.6 else fit
# ---------------------------------------------------------------- letters that are the shape (2.0)
SHAPED = True      # a letter stretches and bends until it fills its place, so the word itself is the leaf, the fish, the frame
_DENSE = {}
def dense(ch):
    """a letter's outline in a unit box (u from the right 0 to the left 1, v from the top 0 to the foot 1), its long sides cut into short steps so it can bend"""
    if ch not in _DENSE:
        sp = subpaths(ch); xs = [x for q in sp for x, _ in q]; ys = [y for q in sp for _, y in q]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        if ch in "יI-": y0, y1 = (min(y0, -CAP / 2), max(y1, CAP / 2)) if ch != "י" else (-CAP / 2, CAP / 2 * .62)
        out = []
        for q in sp:
            r = []
            for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
                n = max(1, int(math.hypot(bx - ax, by - ay) / 62))
                r += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n)]
            out.append(np.array([((x1 - x) / (x1 - x0), (y - y0) / (y1 - y0)) for x, y in r]))
        _DENSE[ch] = out
    return _DENSE[ch]
def bent(ch, fn):
    """a letter drawn through fn(u, v) -> x, y (arrays): the piece"""
    loops = [np.stack(fn(q[:, 0], q[:, 1]), 1) for q in dense(ch)]; V = np.concatenate(loops); mid = fn(np.array([.5]), np.array([.5])); up = fn(np.array([.5]), np.array([0.0]))
    cx, cy = float(mid[0][0]), float(mid[1][0]); ux, uy = float(up[0][0]) - cx, float(up[1][0]) - cy; L = math.hypot(ux, uy) or 1.0
    _reg(V, 1, cx, cy, 2 * L, ux / L, uy / L)
    if bpy is None:
        f, b = [], 0
        for q in loops: f.append(tuple(range(b, b + len(q)))); b += len(q)
        GLYPH[id(V)] = (V, 0.0); return (V, f, 1.0)
    from mathutils.geometry import tessellate_polygon
    area = [abs(float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))) for q in loops]; starts = np.cumsum([0] + [len(q) for q in loops]); outer = []; f = []
    ins = [any(i != j and area[j] > area[i] and inside(q[:1, 0], q[:1, 1], [loops[j]])[0] for j in range(len(loops))) for i, q in enumerate(loops)]
    for i, q in enumerate(loops):
        if ins[i]: continue
        grp = [i] + [j for j in range(len(loops)) if ins[j] and inside(loops[j][:1, 0], loops[j][:1, 1], [q])[0]]; idx = np.concatenate([np.arange(starts[j], starts[j + 1]) for j in grp])
        f += [tuple(int(idx[k]) for k in t) for t in tessellate_polygon([[(float(x), float(y), 0.0) for x, y in loops[j]] for j in grp])]
    return (V, f, 1.0)
def wband(pts, wid, c, lv, nw=1, gap=.1, fill=.94):
    """the word stretched along a path until it fills a band: wid is the band's width, a number or a function of how far
    along (0 to 1). each letter is as long as the band is wide there, so a tapering band is a tapering word: a leaf, a fish,
    a horn. c: one colour or one for each letter in turn. nw: how many words, None = as many as keep the letters' shape"""
    P = np.asarray(pts, float); w = wid if callable(wid) else (lambda t, k=float(wid): np.full(np.shape(t), k))
    if abs(P[-1, 0] - P[0, 0]) > 0.35 * abs(P[-1, 1] - P[0, 1]): flip = P[-1, 0] > P[0, 0]
    else: flip = P[-1, 1] < P[0, 1]
    if flip: P = P[::-1]; w0 = w; w = lambda t: w0(1 - np.asarray(t))
    d = np.diff(P, axis=0); seg = np.hypot(d[:, 0], d[:, 1]); cum = np.concatenate([[0.0], np.cumsum(seg)]); L = float(cum[-1])
    if L <= 0: return
    ts = np.linspace(0, 1, 160); ww = np.maximum(np.asarray(w(ts), float), .5)
    if nw is None: nw = max(1, round(float(np.sum(L / 160 / ww)) / (WSUM + gap * N)))
    tg = np.gradient(np.stack([np.interp(ts * L, cum, P[:, 0]), np.interp(ts * L, cum, P[:, 1])], 1), axis=0); tg /= np.maximum(np.hypot(tg[:, 0], tg[:, 1]), 1e-9)[:, None]
    def at(t, off):
        t = np.clip(t, 0, 1); x, y = np.interp(t * L, cum, P[:, 0]), np.interp(t * L, cum, P[:, 1]); tx, ty = np.interp(t, ts, tg[:, 0]), np.interp(t, ts, tg[:, 1]); n = np.maximum(np.hypot(tx, ty), 1e-9)
        return x - ty / n * off, y + tx / n * off
    # letters take their length by the band's width where they stand: equal steps of (length / width)
    q = np.concatenate([[0.0], np.cumsum(1 / (.45 * ww.mean() + .55 * (ww[1:] + ww[:-1]) / 2))]); q /= q[-1]; word = WORDL * nw; need = np.array([max(.42, PATHS[ch]["w"] / CAP) + gap for ch in word]); e = np.concatenate([[0.0], np.cumsum(need)]) / need.sum()
    for k, ch in enumerate(word):
        g = gap / need[k] / 2 * (e[k + 1] - e[k]); a0, a1 = e[k] + g, e[k + 1] - g; col = c if isinstance(c, str) else c[k % len(c)]
        def fn(u, v, a0=a0, a1=a1): t = np.interp(a0 + (a1 - a0) * u, q, ts); return at(t, (.5 - v) * np.interp(t, ts, ww) * fill)
        paint(col, bent(ch, fn), lv)
def wquad(a, b, c_, d, c, lv, word=None, gap=.1, nw=None):
    """the word filling a four-sided place: a = its top right corner, b top left, c_ foot left, d foot right"""
    a, b, c_, d = (np.array(p_, float) for p_ in (a, b, c_, d)); wd = word or WORDL
    if nw is None and word is None: nw = max(1, round((np.hypot(*(b - a)) + np.hypot(*(c_ - d))) / 2 / max(1e-6, (np.hypot(*(d - a)) + np.hypot(*(c_ - b))) / 2) / (WSUM + gap * N)))
    wd = wd * (nw or 1); need = np.array([max(.42, PATHS[ch]["w"] / CAP) + gap for ch in wd]); e = np.concatenate([[0.0], np.cumsum(need)]) / need.sum()
    for k, ch in enumerate(wd):
        g = gap / need[k] / 2 * (e[k + 1] - e[k]); u0, u1 = e[k] + g, e[k + 1] - g; col = c if isinstance(c, str) else c[k % len(c)]
        def fn(u, v, u0=u0, u1=u1):
            s = (u0 + (u1 - u0) * u)[:, None]; v = v[:, None]; p_ = (a + (b - a) * s) * (1 - v) + (d + (c_ - d) * s) * v; return p_[:, 0], p_[:, 1]
        paint(col, bent(ch, fn), lv)
def wframe(pts, t, c, lv, gap=.1, nw=None):
    """a figure drawn as a thick line that is the word: every side a place between the figure and the same figure t smaller, the corners mitred"""
    P = np.asarray(pts, float); n = len(P); A = float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])); s = 1 if A > 0 else -1; Q = []
    for i in range(n):
        e0, e1 = P[i] - P[i - 1], P[(i + 1) % n] - P[i]; n0, n1 = np.array([-e0[1], e0[0]]) / (np.hypot(*e0) or 1), np.array([-e1[1], e1[0]]) / (np.hypot(*e1) or 1); m = n0 + n1; k = max(.25, float(m @ m) / 2); Q.append(P[i] + s * t * m / k / 1.0 * .5 * 2 / 2 * 1.0 if False else P[i] + s * t * m / max(.5, 1 + float(n0 @ n1)))
    for i in range(n):
        j = (i + 1) % n; po, qo, pi_, qi = P[i], P[j], Q[i], Q[j]; mid_o, mid_i = (po + qo) / 2, (pi_ + qi) / 2; dx, dy = qo - po
        if abs(dx) >= .35 * abs(dy):                                              # a lying side: read from the right, the top of the letters up
            r_o, l_o, r_i, l_i = (po, qo, pi_, qi) if po[0] > qo[0] else (qo, po, qi, pi_)
            if mid_o[1] < mid_i[1]: wquad(r_o, l_o, l_i, r_i, c, lv, gap=gap, nw=nw)
            else: wquad(r_i, l_i, l_o, r_o, c, lv, gap=gap, nw=nw)
        else:                                                                     # a standing side: read from the top, the top of the letters to the right
            t_o, b_o, t_i, b_i = (po, qo, pi_, qi) if po[1] < qo[1] else (qo, po, qi, pi_)
            if mid_o[0] > mid_i[0]: wquad(t_o, b_o, b_i, t_i, c, lv, gap=gap, nw=nw)
            else: wquad(t_i, b_i, b_o, t_o, c, lv, gap=gap, nw=nw)
def wshape(poly, c, lv, rows=None, gap=.1, split=None):
    """the word filling a closed figure, row under row, every row as wide as the figure is there"""
    P = np.asarray(poly, float); y0, y1 = P[:, 1].min(), P[:, 1].max(); ys = np.linspace(y0, y1, 240); lo, hi = np.full(240, np.inf), np.full(240, -np.inf)
    for (ax, ay), (bx, by) in zip(P, np.roll(P, -1, 0)):
        if ay == by: continue
        m = (ys >= min(ay, by) - 1e-9) & (ys <= max(ay, by) + 1e-9); x = ax + (ys - ay) * (bx - ax) / (by - ay); lo = np.where(m, np.minimum(lo, x), lo); hi = np.where(m, np.maximum(hi, x), hi)
    ok = np.isfinite(lo) & np.isfinite(hi); lo, hi = np.interp(ys, ys[ok], lo[ok]), np.interp(ys, ys[ok], hi[ok]); rows = rows or ([N] if N <= 2 else [math.ceil(N / 2), N - math.ceil(N / 2)] if N <= 6 else [math.ceil(N / 3)] * 2 + [N - 2 * math.ceil(N / 3)]); nr = len(rows)
    cut_ = split or [k / nr for k in range(nr + 1)]; k = 0; gy = gap * (y1 - y0) / nr * .6
    for r, n in enumerate(rows):
        wd = WORDL[k:k + n]; need = np.array([max(.42, PATHS[ch]["w"] / CAP) + gap for ch in wd]); e = np.concatenate([[0.0], np.cumsum(need)]) / need.sum(); ya, yb = y0 + (y1 - y0) * cut_[r] + gy / 2 * (r > 0), y0 + (y1 - y0) * cut_[r + 1] - gy / 2 * (r < nr - 1)
        for q, ch in enumerate(wd):
            g = gap / need[q] / 2 * (e[q + 1] - e[q]); u0, u1 = e[q] + g * (q > 0), e[q + 1] - g * (q < n - 1); col = c if isinstance(c, str) else c[(k + q) % len(c)]
            def fn(u, v, u0=u0, u1=u1): y = ya + (yb - ya) * v; a_, b_ = np.interp(y, ys, lo), np.interp(y, ys, hi); return b_ + (a_ - b_) * (u0 + (u1 - u0) * u), y
            paint(col, bent(ch, fn), lv)
        k += n
def taper(a=.15, m=1.0, b=.0, at=.45, p=1.0):
    """the width of a leaf along it: a at its foot, m where it is widest (at), b at its tip"""
    return lambda t: np.where(np.asarray(t) < at, a + (m - a) * np.sin(np.clip(np.asarray(t) / at, 0, 1) * PI / 2) ** p, b + (m - b) * np.cos(np.clip((np.asarray(t) - at) / (1 - at), 0, 1) * PI / 2) ** p)
def wleaf(p, q, w, c, lv, bow=.2, a=.35, b=.12):
    """a leaf of the word from p to q, w wide at its widest, bent by bow"""
    f = taper(a, 1.0, b); wband(_bow(p, q, bow, 18), lambda t: f(t) * w, c, lv, 1)
def oval_pts(cx, cy, A, B, n=60): return [(cx + A * math.cos(2 * PI * k / n), cy + B * math.sin(2 * PI * k / n)) for k in range(n)]
def turn_over():
    """the finished carpet turned over left to right (for a Latin word): every piece once, where it lies, its inks' shading with it"""
    global LV
    done = set()
    for lv in LV:
        for key in LV[lv]:
            new = []
            for v, f, a in LV[lv][key]:
                if id(v) not in done:
                    done.add(id(v))
                    if isinstance(v, np.ndarray): v[:, 0] = W - v[:, 0]
                    else: v[:] = [(W - q[0],) + tuple(q[1:]) for q in v]
                new.append((v, [tuple(reversed(t)) for t in f] if not isinstance(f, np.ndarray) else f[:, ::-1], (lambda x, y, a=a: a(W - x, y)) if callable(a) else a))
            LV[lv][key] = new
    for k, m in list(REG.items()): REG[k] = (m[0], m[1], W - m[2], m[3], W - m[4], m[5], m[6], -m[7]) + m[8:]
def fill_field(b, cols, n0, sizes=(60, 34), lv=2, gap=7.0, most=400, keep=None):
    """a weaver leaves no bare ground: find the widest empty place left in the field, set a flower of the word there, and
    again, smaller and smaller; the same on both sides and above and below. n0 = how many pieces were there before the motifs
    (the ground does not count). sizes = the largest flower and the smallest"""
    x0, y0, x1, y1 = b; st = 5.0; cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2; gx, gy = np.meshgrid(np.arange(cxm, x1, st), np.arange(cym, y1, st)); free = np.minimum(x1 - gx, y1 - gy)
    E = []
    for m in list(REG.values())[n0:]:
        v = np.asarray(m[0], float)
        if len(v) == 0: continue
        lo_, hi_ = v.min(0), v.max(0)
        if hi_[0] < x0 or lo_[0] > x1 or hi_[1] < y0 or lo_[1] > y1: continue
        s = v if len(v) <= (600 if m[1] == 2 else 48) else v[::max(1, len(v) // (600 if m[1] == 2 else 48))]          # a motif's outline whole (a star's tips), a letter's sampled
        d_ = np.roll(s, -1, 0) - s; n_ = np.maximum(1, (np.hypot(d_[:, 0], d_[:, 1]) / 6).astype(int))          # long sides cut every 6 units, so a bare frame is felt along its whole length
        if n_.max() > 1: s = np.concatenate([s[i] + d_[i] * (np.arange(n_[i])[:, None] / n_[i]) for i in range(len(s))])
        for px, py in s: E.append((cxm + abs(px - cxm), cym + abs(py - cym)))          # folded onto one quarter
        if m[1] == 2: pass
    E = np.unique(np.round(np.array(E) / 4) * 4, axis=0) if E else np.zeros((0, 2))
    for i in range(0, len(E), 400): free = np.minimum(free, np.sqrt(((gx[..., None] - E[i:i + 400, 0]) ** 2 + (gy[..., None] - E[i:i + 400, 1]) ** 2).min(-1)))
    solid = np.zeros(gx.shape, bool)
    for m in list(REG.values())[n0:]:                                             # the inside of a filled ground is not empty
        if m[1] == 2:
            for sx in (1, -1):
                for sy in (1, -1): r2 = np.hypot(cxm + sx * (gx - cxm) - m[2], cym + sy * (gy - cym) - m[3]); solid |= r2 < np.hypot(*(np.asarray(m[0], float) - np.array([m[2], m[3]])).T).min() if len(m[0]) else False
    if keep is not None: solid |= ~keep(gx, gy)
    free[solid] = 0; big, small = sizes; k = 0
    while k < most:
        fr = np.where(gx - cxm < free, np.where(gx - cxm < st, free, 0), free); fr = np.where(gy - cym < free, np.where(gy - cym < st, fr, 0), fr)          # on an axis, or far enough from it that its mirror cannot touch it
        j, i = np.unravel_index(int(np.argmax(fr)), fr.shape); r = min(float(fr[j, i]) - gap, big)
        if r < small: break
        ax, ay = float(gx[j, i]), float(gy[j, i]); ax = cxm if ax - cxm < st else ax; ay = cym if ay - cym < st else ay
        for px in {ax, 2 * cxm - ax}:
            for py in {ay, 2 * cym - ay}: filler(px, py, r, cols, k, lv)
        free = np.minimum(free, np.maximum(0, np.hypot(gx - ax, gy - ay) - r)); k += 1
    return k
def filler(x, y, r, cols, k, lv):
    """one of the small flowers that fill a ground: large ones are eight leaves of the word, small ones the word turned out from a heart"""
    c1, c2 = cols[k % len(cols)], cols[(k + 1) % len(cols)]
    with group(x, y, r):
        if r > 27:
            for q in range(8 if r > 36 else 4):
                a = q * PI / (4 if r > 36 else 2) + (0 if r > 36 else PI / 4); w_ = r * (.36 if r > 36 else .5)
                wband([(x + r * .34 * math.cos(a), y + r * .34 * math.sin(a)), (x + r * math.cos(a), y + r * math.sin(a))], lambda t, w_=w_: w_ * np.interp(t, [0, .55, 1], [.35, 1.0, .2]), (c1, c2)[q % 2], lv, 1)
            rose(x, y, r * .34, "gold" if "gold" not in (c1, c2, GROUNDC[0]) else c2, lv + 1)
        else: rose(x, y, r, c1, lv)
def wpoly(pts, cap, c, lv, closed=True, **kw):
    """an outline made of the word: whole words along every side of a figure (a lozenge, a hexagon, a square), each side read from the right"""
    n = len(pts)
    if SHAPED and PURE and closed and not kw.get("line"): wframe(pts, cap * 1.18, c, lv); return
    for i in range(n if closed else n - 1): cap_ = wcurve([pts[i], pts[(i + 1) % n]], cap, c, lv, **kw)
def arc(cx, cy, r, a0, a1, n=24): return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
def wfill(b, cols, colfn, lv, fill=0.76, ratio=1.14):
    """a figure made of letters as a carpet is made of knots: the box b set with the word in rows (cols letters across, every
    row read from the right), and colfn(column, row, columns, rows) gives every letter its colour (None = no letter there).
    returns (columns, rows, cell width, cell height)"""
    cols = max(N, N * round(cols / N)); x0, y0, x1, y1 = b; ny, cw, chh, cells = grid(b, cols, max(1, round((y1 - y0) / ((x1 - x0) / cols * ratio))))
    for i, j, x, y, ch in cells:
        c = colfn(i, j, cols, ny)
        if isinstance(c, tuple): paint(c[0], cl(ch, x, y, cw, chh, fill), lv, c[1])          # (colour, strength): a faint letter, tone on tone
        elif c: paint(c, cl(ch, x, y, cw, chh, fill), lv)
    return cols, ny, cw, chh
def polyp(pts): return (np.array(pts, float), [tuple(range(len(pts)))], 1.0)          # a plain many-sided ground (a panel, a niche)
def clipseg(p, q, b):
    """the part of the line p-q inside box b, or None"""
    x0, y0, x1, y1 = b; t0, t1 = 0.0, 1.0; dx, dy = q[0] - p[0], q[1] - p[1]
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pp == 0:
            if qq < 0: return None
        else:
            t = qq / pp
            if pp < 0: t0 = max(t0, t)
            else: t1 = min(t1, t)
    return None if t0 >= t1 else ((p[0] + t0 * dx, p[1] + t0 * dy), (p[0] + t1 * dx, p[1] + t1 * dy))

# ---------------------------------------------------------------- borders
def frame(c, x0, y0, x1, y1, t, lv, a=1.0):
    n = 14 if callable(a) else 1
    for r in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)): paint(c, rect(*r, 1.0, n), lv, a)
def whole(length, t): return max(N, N * round(length / t / N))          # so many letters that the run is whole words
def sides(x0, y0, x1, y1, t, pitch=None):
    pitch = pitch or t
    nh = whole(x1 - x0 - 2 * t, pitch); cw = (x1 - x0 - 2 * t) / nh; nv = whole(y1 - y0 - 2 * t, pitch); chh = (y1 - y0 - 2 * t) / nv
    cells = [(x1 - t - (i + 1) * cw, y, cw, t, i) for y in (y0, y1 - t) for i in range(nh)]
    cells += [(x, y0 + t + j * chh, t, chh, j) for x in (x0, x1 - t) for j in range(nv)]
    return cells, [(x, y, t, t) for x in (x0, x1 - t) for y in (y0, y1 - t)]
def pxband(x0, y0, x1, y1, t, rows, fn, lv):
    """a guard stripe drawn in knots; it mirrors about the middle of every side, as the weaver turns the pattern there"""
    s = t / rows; nu = round((x1 - x0) / s); su = (x1 - x0) / nu; nv = round((y1 - y0 - 2 * t) / s); sv = (y1 - y0 - 2 * t) / nv
    def run(n, place):
        g = lambda u, v: fn(int(abs(u + .5 - n / 2)), v)
        for v in range(rows):
            u = 0
            while u < n:
                c = g(u, v); e = u + 1
                while e < n and g(e, v) == c: e += 1
                if c: paint(c, place(u, e, v), lv)
                u = e
    run(nu, lambda u, e, v: rect(x0 + u * su, y0 + v * s, x0 + e * su, y0 + (v + 1) * s))
    run(nu, lambda u, e, v: rect(x0 + u * su, y1 - (v + 1) * s, x0 + e * su, y1 - v * s))
    run(nv, lambda u, e, v: rect(x0 + v * s, y0 + t + u * sv, x0 + (v + 1) * s, y0 + t + e * sv))
    run(nv, lambda u, e, v: rect(x1 - (v + 1) * s, y0 + t + u * sv, x1 - v * s, y0 + t + e * sv))
def tile(rows, cmap): return lambda u, v: cmap.get(rows[v][u % len(rows[0])])
def pole(cols, w=2): return lambda u, v: cols[((u + v) // w) % len(cols)]                 # the barber's pole
PYR = ["XXXXX.", ".XXX..", "..X..."]                                                      # teeth that lock into each other
HOOK = ["XXX.", "X.X.", "X...", "XXXX"]                                                   # the running hook
ZIG = ["X...X.", "XX.XXX", ".XXX.X", "..X..."]
def main_band(ground, cols, corner=("gold", "indigo"), capk=0.62, ga=1.0, line=None, per=1, fill=None, sep=None, pitch=0.8):
    """the wide border: the word all the way round, in turn of colours, the word as a block of four in each corner"""
    def draw(x0, y0, x1, y1, t, lv):
        frame(ground, x0, y0, x1, y1, t, lv, ga); cellz, corners = sides(x0, y0, x1, y1, t, t * pitch * max(1.0, LET)); nh = whole(x1 - x0 - 2 * t, t * pitch * max(1.0, LET))
        for q, (x, y, w, h, i) in enumerate(cellz):
            if fill: fill(x, y, w, h, i, lv + 1)
            if sep and i > 0: sep(*((x + w, y + h / 2) if q < 2 * nh else (x + w / 2, y)), t, lv + 1)          # a small motif between every two letters
            c = cols[(i // per) % len(cols)]; cap = min(t * capk * LET, min(w, h) * 0.92 * CAP / WMAX, t * 0.8)      # never so large that neighbours touch
            if line: contour(wl(i), x + w / 2, y + h / 2, cap, [c, line], lv + 3)
            else: paint(c, glyph(wl(i), x + w / 2, y + h / 2, cap), lv + 3)
        for x, y, w, h in corners: paint(corner[0], box(x + 5, y + 5, w - 10, h - 10), lv + 1); block(x + w / 2, y + h / 2, t * 0.27, corner[1], lv + 1)
    return draw
def trim(spec):
    """fewer guard stripes, if asked: without those drawn in knots, or the wide border alone between its two rules"""
    if GUARDS >= 2: return spec
    if GUARDS == 1: return [b for b in spec if b[0] != "px"]
    return [spec[0]] + ([b for b in spec if b[0] == "main"] or [b for b in spec if b[0] == "micro"][:1]) + [spec[-1]]
def ogee(R, n, d, p=0.55, ph=0.0): return lambda th: R * (1 - d * np.abs(np.sin(n * (th - ph) / 2)) ** p)          # n points with hollow sides between, as a carpet medallion is cut
def cartouche_band(ground, pairs, rim="gold", med=("gold", "red"), corner=("gold", "indigo"), ga=1.0):
    """the wide border of the court carpets: long cartouches, the word written whole in each (down the sides it is read
    from the top), and a small medallion between every two. pairs = [(cartouche colour, letter colour), ...] taken in turn"""
    def draw(x0, y0, x1, y1, t, lv):
        frame(ground, x0, y0, x1, y1, t, lv, ga)
        def run(a0, a1, c, horiz):
            L = a1 - a0; nw = max(1, round(L / (t * 3.3))); Lc = L / nw; ca, cb = (Lc - t * 0.9) / 2, t * 0.37
            for k in range(nw):
                m = a0 + (k + .5) * Lc; cx, cy = (m, c) if horiz else (c, m); fill, lc = pairs[k % len(pairs)]
                def shape(d):
                    A, B = (ca + d, cb + d) if horiz else (cb + d, ca + d); nib = (lambda th: 1 + 0.2 * np.abs(np.cos(th)) ** 12) if horiz else (lambda th: 1 + 0.2 * np.abs(np.sin(th)) ** 12)
                    return blob(cx, cy, times(oval(A, B, 2.6), nib), 160, 3)
                paint(rim, shape(3.0), lv + 1); paint(fill, shape(0.0), lv + 2)
                if horiz:
                    cap = min(t * 0.47 * LET, 2 * ca * 0.8 / (WSUM + 0.1 * (N - 1)))
                    for ch, px, py in word_row(cx - ca, cx + ca, cy, cap, 0.1): paint(lc, glyph(ch, px, py, cap), lv + 3)
                else:
                    pit = 2 * ca * 0.84 / N; cap = min(t * 0.5 * LET, pit * 0.8, 2 * cb * 0.8 * CAP / WMAX)
                    for i, ch in enumerate(WORDL): paint(lc, glyph(ch, cx, cy + (i - (N - 1) / 2) * pit, cap), lv + 3)
            for k in range(nw + 1):
                m = a0 + k * Lc; cx, cy = (m, c) if horiz else (c, m)
                if not (a0 + t * 0.2 < m < a1 - t * 0.2): continue
                paint(med[0], blob(cx, cy, lobes(t * 0.27, 8, .16), 96, 2), lv + 1); paint(med[1], blob(cx, cy, lobes(t * 0.22, 8, .16), 96, 2), lv + 2); stamp(STAR8, cx, cy, t * 0.036, {"X": "ivory", "O": med[0]}, lv + 3)
        run(x0 + t, x1 - t, y0 + t / 2, True); run(x0 + t, x1 - t, y1 - t / 2, True); run(y0 + t, y1 - t, x0 + t / 2, False); run(y0 + t, y1 - t, x1 - t / 2, False)
        for x, y in ((x0, y0), (x1 - t, y0), (x0, y1 - t), (x1 - t, y1 - t)): paint(corner[0], box(x + 5, y + 5, t - 10, t - 10), lv + 1); block(x + t / 2, y + t / 2, t * 0.27, corner[1], lv + 1)
    return draw
def total(spec): return sum(b[1] for b in spec) * BORD
def fieldbox(spec): t = total(trim(spec)); return X0 + t, Y0 + t, X1 - t, Y1 - t
def bands(b, spec, lv):
    """borders one inside the other, from the outside in. line = a plain rule; micro = a guard of the small word;
    px = a guard drawn in knots; main = the wide border"""
    x0, y0, x1, y1 = b
    for band in spec:
        kind, t = band[0], band[1] * BORD
        if kind == "line": frame(band[2], x0, y0, x1, y1, t, lv)
        elif kind == "micro":
            frame(band[2], x0, y0, x1, y1, t, lv)
            for x, y, w, h, i in sides(x0, y0, x1, y1, t)[0]: paint(band[3] if isinstance(band[3], str) else band[3][(i // N) % len(band[3])], cl(wl(i), x, y, w, h, 0.72), lv + 1)
        elif kind == "px":
            frame(band[3], x0, y0, x1, y1, t, lv)
            if PURE:          # a guard that was teeth, hooks or a barber's pole: the small word in the pattern's colours, a colour to a word
                pal = [c for c in dict.fromkeys(band[4](u, v) for u in range(12) for v in range(band[2])) if c and c != band[3]] or ["indigo"]
                for x, y, w, h, i in sides(x0, y0, x1, y1, t)[0]: paint(pal[(i // N) % len(pal)], cl(wl(i), x, y, w, h, 0.72), lv + 1)
            else: pxband(x0, y0, x1, y1, t, band[2], band[4], lv + 1)
        elif kind == "main": band[2](x0, y0, x1, y1, t, lv)
        x0, y0, x1, y1 = x0 + t, y0 + t, x1 - t, y1 - t
    return x0, y0, x1, y1
def borders(spec, lv=BL, fr=("navy", 0.8)):
    """the borders, laid over whatever the field let run under them, and the fringe: every strand is the word, read down"""
    global FIELD
    fx0, fy0, fx1, fy1 = FIELD = fieldbox(spec)
    if SHAPED and FILLUP > 0 and NAME[0] in FILLS:                                          # no bare ground: flowers of the word in what is left empty
        big, small, cols = FILLS[NAME[0]]; g_ = GROUNDC[0]; cols = cols or [k for k in (("gold", "ivory", "rose", "sky") if g_ not in LIGHT else ("red", "indigo", "green", "wine")) if k != g_]
        fill_field((fx0, fy0, fx1, fy1), cols, MARK[0], (big, small / FILLUP ** .7), most=int(60 * FILLUP))
    for r in ((-40, -40, W + 40, fy0), (-40, fy1, W + 40, H + 40), (-40, fy0, fx0, fy1), (fx1, fy0, W + 40, fy1)): _add(lv, "paper", rect(*r))
    bands((X0, Y0, X1, Y1), trim(spec), lv)
    _fringe(lv, fr)                                # a knotted carpet gets a fringe of threads instead (to_knots)
def grid(b, nx, ny=None):
    """the knot grid of a ground. every knot is a letter, counted from the right so each row reads the word"""
    x0, y0, x1, y1 = b; cw = (x1 - x0) / nx; ny = ny or round((y1 - y0) / cw); chh = (y1 - y0) / ny
    return ny, cw, chh, [(i, j, x0 + i * cw, y0 + j * chh, wl(nx - 1 - i)) for j in range(ny) for i in range(nx)]
MARK = [0]; GROUNDC = ["red"]
def ground(b, c, ny, lv=0, a=1.0, n=1):
    MARK[0] = len(REG)
    x0, y0, x1, y1 = b; h = (y1 - y0) / ny
    for j in range(ny): paint(c, rect(x0, y0 + j * h, x1, y0 + (j + 1) * h, 1.0, n), lv, a)
def lattice(b, nx, hi, lo, lv=1, m=6, la=0.55, skip=None, fill=0.72):
    """a ground full of the small word: most of it tone on tone, and a trellis of it picked out in another colour"""
    nx = max(2 * N, N * round(nx * DENS / N)); ny, cw, chh, cells = grid(b, nx)
    for i, j, x, y, ch in cells:
        if skip and skip(x + cw / 2, y + chh / 2): continue
        u, v = i - nx // 2, j - ny // 2
        if hi and ((u + v) % m == 0 or (u - v) % m == 0): paint(hi, cl(ch, x, y, cw, chh, fill + .03), lv)
        elif lo: paint(lo, cl(ch, x, y, cw, chh, fill), lv, la if lo[0] == "~" else 1.0)
    MARK[0] = len(REG); return ny, cw, chh
def word_row(x0, x1, cy, cap, gap=0.06):
    tot = sum(gw(c, cap) for c in WORDL) + gap * cap * (N - 1); px = (x0 + x1) / 2 + tot / 2; out = []
    for c in WORDL: w = gw(c, cap); out.append((c, px - w / 2, cy)); px -= w + gap * cap
    return out
def fitcap(width, cap, gap=0.06): return min(cap, width / (WSUM + gap * (N - 1)))        # the largest the word can be set in a width, up to cap
def sc(f, k): return lambda th: f(th) * k
def bend(p, cy, k): v = p[0].copy(); d = np.clip(cy - v[:, 1], 0, None); v[:, 0] += k * d * d; return (_carry(p[0], v), p[1], p[2])
def drop(cx, cy, R, lean, n=44, L=2.5, curl=2.7):
    """the boteh: a round belly that narrows to a tip and curls over to one side"""
    left, right = [], []; x, y = cx, cy; ds = L * R / n
    for k in range(n + 1):
        t = k / n; phi = -PI / 2 + lean * curl * t ** 2.0; w = R * (1 - t ** 1.15) ** 0.9
        nx_, ny_ = -math.sin(phi), math.cos(phi); left.append((x + nx_ * w, y + ny_ * w)); right.append((x - nx_ * w, y - ny_ * w))
        x += math.cos(phi) * ds; y += math.sin(phi) * ds
    m = 24; arc = [(cx + R * math.cos(a), cy + R * math.sin(a)) for a in np.linspace(0, PI, m + 2)[1:-1]]
    v = left + right + [(cx, cy)] + arc; c = 2 * (n + 1); f = [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)]
    idx = [0] + [c + 1 + i for i in range(m)] + [n + 1]; f += [(c, idx[i], idx[i + 1]) for i in range(len(idx) - 1)]
    V = np.array(v); _reg(V, 2, cx, cy, R * L * .6, rnd=False); return (V, f, 1.0)
@_boxes(0, 1, lambda a: a[2] * a[3] + a[3])
def stepdia(cx, cy, n, s, c, lv, sy=None, saw=False):
    """a lozenge with stepped edges, n knots from the middle to the point. saw: every other row a knot longer, the hooked edge of the kilims"""
    sy = sy or s
    for j in range(-n, n + 1): w = n - abs(j) + .5 + (1.0 if saw and j % 2 else 0.0); paint(c, rect(cx - w * s, cy + (j - .5) * sy, cx + w * s, cy + (j + .5) * sy), lv)
def turned(p, cx, cy, ang):
    """a piece turned about a point"""
    c, s_ = math.cos(ang), math.sin(ang); v = p[0] - np.array([cx, cy]); V = np.stack([cx + v[:, 0] * c - v[:, 1] * s_, cy + v[:, 0] * s_ + v[:, 1] * c], 1)
    return (_carry(p[0], V, cx, cy, ang), p[1], p[2])
def stroke(pts, w, closed=False):
    """a line of even width through points: a stem, a vine"""
    P = np.array(pts, float); n = len(P); nxt = np.roll(P, -1, 0) if closed else np.vstack([P[1:], P[-1:] * 2 - P[-2:-1]]); prv = np.roll(P, 1, 0) if closed else np.vstack([P[:1] * 2 - P[1:2], P[:-1]])
    d = nxt - prv; d /= np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]; nrm = np.stack([-d[:, 1], d[:, 0]], 1) * w / 2
    v = np.vstack([P + nrm, P - nrm]); f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n if closed else n - 1)]
    return (v, f, 1.0)
@_group(0, 1, 2)
def rosette(cx, cy, R, cols, lv, nw=1, lob=8, letters="ivory", inward=False, th0=-90.0):
    """a small flower: the word once (or more) round a lobed disc"""
    paint(cols[0], blob(cx, cy, lobes(R, lob, .12), 96, 2), lv); paint(cols[1], blob(cx, cy, lobes(R * .86, lob, .12), 96, 2), lv + 1)
    r = R * .56; cap = min(R * .42, (2 * PI * r / nw) / (WSUM + .5))
    ring(cx, cy, r, cap, nw, letters, lv + 2, th0, inward)
    paint(cols[0], blob(cx, cy, circ(R * .2), 48, 1), lv + 2)

AB = {"red": ("blue", .12, .5), "indigo": ("pink", .55, .95), "green": ("blue", .6, .95), "wine": ("blue", .3, .62), "cherry": ("blue", .05, .35), "teal": ("blue", .25, .6),
      "navy": ("pink", .15, .5), "plum": ("pink", .6, .95), "amber": ("pink", .3, .55), "gold": ("pink", .08, .28), "sky": ("aqua", .7, 1.0), "cream": ("yellow", .1, .22)}
def tone(c, seed, y0, y1):
    """a ground colour whose tone shifts in bands down the carpet (see abrash); how far it shifts is ABR"""
    GROUNDC[0] = c; c = ROLE.get(c, c); USED.add(c)
    if c not in AB: return _col(c)
    ink, lo, hi = AB[c]; mid, half = (lo + hi) / 2, (hi - lo) / 2 * ABR
    if WOOL: mid = dict(_col(c)).get(ink, mid)
    return [(i, s) for i, s in _col(c) if i != ink] + [(ink, abrash(seed, max(0.0, mid - half), min(1.0, mid + half), y0, y1))]
def pick(*opts):
    """the dice: with seed 0 always the first choice, otherwise one of the allowed ones"""
    return opts[0] if SEED == 0 else opts[int(RNG.integers(len(opts)))]
def turn(seq):
    """the dice again: the same colours in the same order, started somewhere else"""
    k = 0 if SEED == 0 else int(RNG.integers(len(seq))); return list(seq[k:]) + list(seq[:k])

# ================================================================ the carpets
def std(main, outer="red", g1=("red", "gold"), g2=("indigo", "ivory"), tooth="red", ln="indigo", ln2="gold", mt=86):
    """the usual run of borders: selvedge, barber's pole, small word, wide border, teeth, small word"""
    return [("line", 4, ln), ("px", 12, 3, "ivory", pole([outer, "ivory", ln, "ivory"])), ("line", 3, ln), ("micro", 17, g1[0], g1[1]), ("line", 3, ln2),
            ("main", mt, main), ("line", 3, ln2), ("px", 15, 3, "ivory", tile(PYR, {"X": tooth})), ("line", 3, ln), ("micro", 17, g2[0], g2[1]), ("line", 3, ln2)]
def across(n=4): return N * max(1, round(n * REP / N))          # how many motifs in a row, so that a row is whole words

def t_kashan():
    """the city carpet: a round lobed medallion with the word running round it in rings, a pendant above and below,
    a quarter medallion in every corner, on a madder field whose tone shifts in bands; indigo main border"""
    SPEC = std(cartouche_band("indigo", turn([("red", "ivory"), ("ivory", "indigo"), ("gold", "indigo")]), "gold", ("gold", "red"), ("gold", "indigo")))
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    NY = round((fy1 - fy0) / 17.4); ground(fb, tone("red", 5, fy0, fy1), NY); lattice(fb, 40, "gold", "~navy", 1, pick(6, 4, 8)); LB = LOBE or pick(16, 24, 12)
    def medallion(cx, cy, k, inward=False, th=22.5, centre=True, quad=False):
        tall = oval(1.0, 1.12, 2.0); cut = lambda R: times(ogee(R * k, LB, .09), tall)                # a pointed medallion, taller than it is wide
        paint("gold", blob(cx, cy, cut(262)), 2); paint("ivory", blob(cx, cy, cut(257)), 3); paint("indigo", blob(cx, cy, cut(250)), 4)
        ring(cx, cy, 205 * k, 40 * k, 8, "gold", 5, th, inward, quad=quad)
        paint("ivory", blob(cx, cy, lobes(172 * k, LB, .08)), 5); paint("red", blob(cx, cy, lobes(166 * k, LB, .08)), 6)
        ring(cx, cy, 138 * k, 27 * k, 8, "ivory", 7, th, inward, quad=quad)
        paint("gold", blob(cx, cy, lobes(110 * k, 8, .12)), 7); paint("sky", blob(cx, cy, lobes(104 * k, 8, .12)), 8, rad(cx, cy, 104 * k, 0.35, 1.0))
        if centre: block(cx, cy, 56 * k, "indigo", 9, echo=None if KNOTS else ("pink", 7 * k))
    medallion(cxm, cym, MOT, th=-90)
    # a garland round the medallion: a vine that waves in and out, and on it flowers that hold the word, read round from the right
    gr = lambda th: (262 * MOT * (np.abs(np.cos(th)) ** 2 + np.abs(np.sin(th) / 1.12) ** 2) ** -0.5 + 44) + 8 * np.sin(LB * th)
    ths = np.linspace(0, 2 * PI, 480, endpoint=False); paint("gold", stroke(np.stack([cxm + gr(ths) * np.cos(ths), cym + gr(ths) * np.sin(ths)], 1), 3.4, True), 1)
    nb = N * max(1, round(8 / N))
    for i in range(nb):
        th = math.radians(-90 + 180 / nb - 360 / nb * i); bx, by = cxm + float(gr(np.array(th))) * math.cos(th), cym + float(gr(np.array(th))) * math.sin(th)
        if abs(by - cym) > (fy1 - fy0) / 2 - 30 or abs(bx - cxm) > (fx1 - fx0) / 2 - 26: continue
        paint("gold", blob(bx, by, lobes(24, 6, .2), 72, 2), 2); paint(("ivory", "sky")[(i // N) % 2], blob(bx, by, lobes(20.5, 6, .2), 72, 2), 3); paint("indigo", glyph(wl(i), bx, by, 21 * CAP / WMAX * 569 / CAP * 0.92), 4)
    def pendant(py, sgn):
        paint("gold", blob(cxm, py, times(oval(50, 68, 1.5), lobes(1, 8, .1))), 2); paint("indigo", blob(cxm, py, times(oval(44, 62, 1.5), lobes(1, 8, .1))), 3)
        block(cxm, py, 19, "ivory", 3); stamp(STAR8, cxm, py + sgn * 92, 5, {"X": "ivory", "O": "gold"}, 2)
        paint("gold", rect(cxm - 2.5, min(py - sgn * 66, cym + sgn * 288 * MOT), cxm + 2.5, max(py - sgn * 66, cym + sgn * 288 * MOT)), 1)          # the stem the pendant hangs by
    if STORY:
        for sgn in (-1, 1): medallion(cxm, cym + sgn * (484 * MOT + 30), 0.6 * MOT, th=-90)
    else:
        for sgn in (-1, 1): pendant(cym + sgn * (294 * MOT + 76), sgn)
    for qx, qy, inw in ((fx0, fy0, True), (fx1, fy0, True), (fx0, fy1, False), (fx1, fy1, False)): medallion(qx, qy, 0.74 * MOT, inw, centre=False, quad=True)
    borders(SPEC)

def t_bagh():
    """the garden carpet: a garden for every letter, set out as the word is set as a block (four letters: four gardens,
    two over two); water runs between them in channels full of the word and meets in pools"""
    SPEC = [("line", 4, "indigo"), ("px", 12, 3, "ivory", tile(PYR, {"X": "green"})), ("line", 3, "indigo"), ("micro", 16, "gold", "indigo"), ("line", 3, "indigo"),
            ("main", 74, cartouche_band("red", [("green", "ivory"), ("ivory", "red")], "gold", ("gold", "indigo"), ("ivory", "red"))), ("line", 3, "indigo"),
            ("px", 16, 4, "ivory", tile(HOOK, {"X": "indigo"})), ("line", 3, "indigo"), ("micro", 15, "green", "ivory"), ("line", 3, "gold")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; fw, fh = fx1 - fx0, fy1 - fy0
    cols = math.ceil(math.sqrt(N)); nrows = math.ceil(N / cols); cwd = 58 * (2 / max(cols, nrows)) ** 0.5; rh = (fh - (nrows - 1) * cwd) / nrows
    ga, gb = pick(("red", "green"), ("red", "indigo"), ("wine", "green"), ("indigo", "red")); plots, vch = [], []
    for r in range(nrows):
        nrow = min(cols, N - r * cols); pw = (fw - (nrow - 1) * cwd) / nrow; y0_ = fy0 + r * (rh + cwd)
        for q in range(nrow):
            x1_ = fx1 - q * (pw + cwd); plots.append(((x1_ - pw, y0_, x1_, y0_ + rh), WORDL[r * cols + q], ga if (r + q) % 2 == 0 else gb))
            if q < nrow - 1: vch.append((x1_ - pw - cwd / 2, y0_, y0_ + rh, r))
    hch = [fy0 + r * (rh + cwd) + rh + cwd / 2 for r in range(nrows - 1)]
    for hy in hch:                                    # the channels across: three rows of the word
        paint("sky", rect(fx0, hy - cwd / 2, fx1, hy + cwd / 2, 1.0, 24), 0, rad(cxm, cym, 380, 1.0, 0.5)); nh = whole(fw, cwd / 3); ww = fw / nh
        for i in range(nh):
            for r in range(3): paint("ivory" if r != 1 else "navy", cl(wl(i), fx1 - (i + 1) * ww, hy - cwd / 2 + r * cwd / 3, ww, cwd / 3, .74), 1)
    for vx, y0_, y1_, r_ in vch:                      # the channels down: three columns of the word, read from the top
        paint("sky", rect(vx - cwd / 2, y0_, vx + cwd / 2, y1_, 1.0, 24), 0, rad(cxm, cym, 460, 1.0, 0.5)); nv = whole(y1_ - y0_, cwd / 3); hh = (y1_ - y0_) / nv
        for j in range(nv):
            for r in range(3): paint("ivory" if r != 1 else "navy", cl(wl(j), vx - cwd / 2 + r * cwd / 3, y0_ + j * hh, cwd / 3, hh, .74), 1)
    for pi, (pbx, ch, gc) in enumerate(plots):
        ny = round((pbx[3] - pbx[1]) / 18)
        ground(pbx, tone(gc, 3 + pi, pbx[1], pbx[3]), ny)
        ib = bands(pbx, [("line", 4, "ivory"), ("micro", 14, "gold" if gc == ga else "ivory", "indigo"), ("line", 3, "indigo")], 1)
        iw, ih = ib[2] - ib[0], ib[3] - ib[1]; rk = min(1.0, iw / 291, ih / 291)
        lattice(ib, round(iw / 18.19), "gold" if gc == ga else "ivory", "~navy", 1, 4)
        px, py = (ib[0] + ib[2]) / 2, (ib[1] + ib[3]) / 2
        contour(ch, px, py, min(iw * 230 / 291 * 569 / WMAX, ih * 196 / 384) * LET, ["ivory", ("indigo", 6), ("gold", 5), ("indigo", 3)], 3)
        for qx in (ib[0] + 36 * rk, ib[2] - 36 * rk):
            for qy in (ib[1] + 36 * rk, ib[3] - 36 * rk): rosette(qx, qy, 29 * rk, ("gold", "indigo"), 3, 1, 8, "ivory")
    pools = {(round(vx, 1), round(hy, 1)) for hy_i, hy in enumerate(hch) for vx, _, _, r_ in vch if r_ in (hy_i, hy_i + 1)} or {(round(vx, 1), round((y0_ + y1_) / 2, 1)) for vx, y0_, y1_, _ in vch}
    pk = MOT * cwd / 58; LB = LOBE or 8
    for x, y in sorted(pools):
        paint("gold", blob(x, y, lobes(84 * pk, LB, .14)), 7); paint("ivory", blob(x, y, lobes(80 * pk, LB, .14)), 8); paint("indigo", blob(x, y, lobes(74 * pk, LB, .14)), 9)
        ring(x, y, 52 * pk, 17 * pk, 4, "gold", 10); paint("gold", blob(x, y, lobes(31 * pk, 8, .1)), 10); paint("teal", blob(x, y, lobes(27 * pk, 8, .1)), 11, rad(x, y, 27 * pk, .4, 1))
        stamp(STAR8, x, y, 4 * pk, {"X": "ivory", "O": "gold"}, 12)
    borders(SPEC)

def t_mihrab():
    """the prayer rug: a stepped niche of madder under an indigo sky, a lamp hanging from its point, a column of the word
    at each side, the word large at its foot, an inscription panel above"""
    SPEC = std(cartouche_band("red", [("indigo", "gold"), ("ivory", "indigo")], "gold", ("gold", "indigo"), ("ivory", "red")), outer="gold", g1=("indigo", "gold"), g2=("gold", "indigo"), tooth="indigo", ln2="gold", mt=80)
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm = (fx0 + fx1) / 2; fw, fh = fx1 - fx0, fy1 - fy0
    hw, ya, yw, yb, ST = min(306 * MOT, fw / 2 - 16), fy0 + 152, fy0 + 0.47 * fh, fy1 + 20, pick(10, 8, 12, 6); ys = [yw - (yw - ya) * k / (ST - 1) for k in range(ST)]
    def zig(c, lv, d=0.0, a=1.0):
        paint(c, rect(cxm - hw + d, yw + d, cxm + hw - d, yb, 1.0, 26 if callable(a) or not isinstance(c, str) else 1), lv, a)
        for k in range(1, ST): hk = hw * (1 - k / ST); paint(c, rect(cxm - hk + d, ys[k] + d, cxm + hk - d, ys[k - 1] + d), lv, a)
    def inside(x, y, d):
        if y >= yw + d: return abs(x - cxm) <= hw - d
        for k in range(1, ST):
            if ys[k] + d <= y < ys[k - 1] + d: return abs(x - cxm) <= hw * (1 - k / ST) - d
        return False
    NY = round(fh / 17.8); ground(fb, tone("indigo", 2, fy0, fy1), NY)
    lattice(fb, 40, "gold", "blue", 1, 6, skip=lambda x, y: inside(x, y, 4))
    zig("gold", 2); zig("ivory", 3, 5); zig("indigo", 4, 10); zig(tone("red", 9, fy0, fy1), 5, 14)
    lattice(fb, 40, "gold", "~navy", 6, 6, skip=lambda x, y: not inside(x, y, 26))
    # the inscription panel
    paint("gold", rect(fx0 + 12, fy0 + 12, fx1 - 12, fy0 + 122), 7); paint("ivory", rect(fx0 + 17, fy0 + 17, fx1 - 17, fy0 + 117), 8); pc = fitcap(fw - 214, 76 * min(LET, 1.15), .1)
    for ch, px, py in word_row(fx0, fx1, fy0 + 67, pc, .1):
        if not KNOTS: glaze("pink", glyph(ch, px + 6, py + 6, pc), 8)
        contour(ch, px, py, pc, ["indigo"], 9)
    for sx in (-1, 1): rosette(cxm + sx * (fw / 2 - 70), fy0 + 67, 38, ("red", "gold"), 9, 1, 8, "indigo")
    # the lamp: a chain of the word, read down
    nch = N * max(1, round(8 / N)); cp = 124 / nch
    for k in range(nch): paint("gold", glyph(wl(k), cxm, ya + 34 + k * cp, min(13, cp * .84)), 7)
    ly = ya + 34 + 124 + 70
    paint("gold", blob(cxm, ly, times(oval(62, 84, 1.6), lobes(1, 8, .08))), 7); paint("ivory", blob(cxm, ly, times(oval(57, 79, 1.6), lobes(1, 8, .08))), 8)
    paint("indigo", blob(cxm, ly, times(oval(51, 73, 1.6), lobes(1, 8, .08))), 9); block(cxm, ly, 27, "gold", 9); stamp(DIAM, cxm, ly + 104, 5, {"X": "gold", "O": "ivory"}, 7)
    # the columns: the word read down
    cy0, cy1 = yw + 46, fy1 - 150; ncol = N * max(1, round(8 / N)); pit = (cy1 - cy0) / ncol
    for sx in (-1, 1):
        cx = cxm + sx * (hw - 62)
        paint("gold", rect(cx - 30, cy0 - 16, cx + 30, cy0 - 6), 7); paint("gold", rect(cx - 30, cy1 + 6, cx + 30, cy1 + 16), 7)
        paint("indigo", rect(cx - 22, cy0 - 6, cx + 22, cy1 + 6), 7)
        for k in range(ncol): paint("ivory" if (k // N) % 2 == 0 else "gold", glyph(wl(k), cx, cy0 + (k + .5) * pit, min(pit * .78, 60)), 8)
    # the word at the foot, and a flower between
    fc_ = fitcap(2 * (hw - 84) - 10, 104 * LET, .08)
    for ch, px, py in word_row(fx0, fx1, fy1 - 78, fc_, .08): contour(ch, px, py, fc_, ["gold", ("ivory", 4), ("indigo", 4)], 7)
    my = (ly + 110 + fy1 - 140) / 2
    paint("gold", blob(cxm, my, lobes(96, 8, .13)), 7); paint("ivory", blob(cxm, my, lobes(91, 8, .13)), 8); paint("indigo", blob(cxm, my, lobes(84, 8, .13)), 9)
    ring(cxm, my, 60, 20, 4, "gold", 10); paint("gold", blob(cxm, my, lobes(36, 8, .1)), 10); paint("sky", blob(cxm, my, lobes(31, 8, .1)), 11, rad(cxm, my, 31, .3, 1)); block(cxm, my, 11.5, "indigo", 11)
    for sx in (-1, 1): rosette(cxm + sx * (fw / 2 - 94), fy0 + 232, 58, ("gold", "red"), 2, 3, 12, "ivory")
    borders(SPEC)

def t_boteh():
    """rows of boteh, the bent drop of the shawls, a letter in each so that every row is the word; each row leans the other
    way; small flowers of the word between them, on indigo"""
    def disc(x, y, w, h, i, lv): paint("gold", blob(x + w / 2, y + h / 2, lobes(40 * BORD * .86, 8, .14), 96, 2), lv); paint(("indigo", "green")[(i // N) % 2], blob(x + w / 2, y + h / 2, lobes(35 * BORD * .86, 8, .14), 96, 2), lv + 1)
    def bud(cx, cy, t, lv): stamp(STAR8, cx, cy, t * 0.034, {"X": "ivory", "O": "gold"}, lv)
    SPEC = std(main_band("red", ["ivory", "gold"], ("ivory", "red"), capk=.4, per=N, fill=disc, sep=bud, pitch=1.0), outer="red", g1=("cream", "red"), g2=("gold", "indigo"), tooth="indigo", ln2="red", mt=80)
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0
    ground(fb, tone("indigo", 4, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "blue", 1)
    na = across(4); px = fw / na; q0 = px / (fw / 4); rows = max(1, round(fh / (184 * q0))); py = fh / rows; body = turn(("red", "teal", "amber", "wine", "green")); m = min(MOT, 1.12)
    for r in range(rows):
        lean = 1 if r % 2 == 0 else -1
        for i in range(na):
            cx, cy = fx1 - (i + .5) * px - lean * 20 * q0, fy0 + (r + .5) * py + 36 * q0; ch = wl(i)
            for k, (c, q) in enumerate((("gold", 1.0), ("ivory", .94), ("indigo", .885), (body[r % 5], .83))): paint(c, drop(cx, cy, 54 * q * q0 * m, lean), 2 + k)
            contour(ch, cx, cy + 2 * q0, 50 * q0 * m * min(LET, 1.1), ["ivory", ("indigo", 3)], 6)
            rosette(cx - lean * px / 2 + lean * 20 * q0, cy - py / 2 + 30 * q0, 21 * q0, ("gold", "red"), 2, 1, 8, "ivory")
    borders(SPEC)

def t_turkmen():
    """the Turkmen carpet: rows of guls on wine red. a gul is quartered and holds the word set as a block (four letters:
    one in each quarter), so every gul is the word; thin lines run from gul to gul; a skirt of the word at each end"""
    SPEC = [("line", 4, "indigo"), ("px", 12, 3, "ivory", pole(["red", "ivory", "indigo", "ivory"])), ("line", 3, "indigo"), ("micro", 15, "red", "ivory"), ("line", 3, "indigo"),
            ("px", 20, 4, "ivory", tile(HOOK, {"X": "red"})), ("line", 3, "indigo"), ("micro", 15, "indigo", "gold"), ("line", 3, "indigo"),
            ("px", 15, 3, "ivory", tile(PYR, {"X": "red"})), ("line", 3, "indigo")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0; EL = 98
    ground(fb, tone("wine", 11, fy0, fy1), round(fh / 17.5)); lattice(fb, 48, None, "~navy", 1, la=.6)
    qc = pick("amber", "sky", "rose", "gold")
    gc_ = max(1, round(3 * REP)); px = fw / gc_; gk = px / (fw / 3); rows = max(1, round((fh - 2 * EL) / (206 * gk))); py = (fh - 2 * EL) / rows; m = gk * min(MOT, 1.1)
    gul = times(oval(118 * m, 84 * m, 2.7), lobes(1, 8, .07, ph=PI / 8))
    for i in range(gc_): paint("indigo", rect(fx0 + (i + .5) * px - 1.5, fy0 + EL, fx0 + (i + .5) * px + 1.5, fy1 - EL), 1)
    for r in range(rows): paint("indigo", rect(fx0, fy0 + EL + (r + .5) * py - 1.5, fx1, fy0 + EL + (r + .5) * py + 1.5), 2)
    for r in range(rows + 1):
        for i in range(gc_ + 1):
            mx, my = fx0 + i * px, fy0 + EL + r * py
            if PURE:                                                              # the minor gul: a star of the word (none where the border would cut it)
                if 0 < i < gc_ and 0 < r < rows: rose(mx, my, 8.5 * 6.2 * gk, "ivory", 3)
                continue
            stepdia(mx, my, 5, 6.2 * gk, "ivory", 3, saw=True); stepdia(mx, my, 4, 6.2 * gk, "indigo", 4); stepdia(mx, my, 2, 6.2 * gk, "gold", 5); stepdia(mx, my, 0, 6.2 * gk, "red", 6)
            for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):                     # four small lozenges about it: the cross-shaped minor gul
                stepdia(mx + ax * 9.5 * 6.2 * gk, my + ay * 9.5 * 6.2 * gk, 2, 6.2 * gk, "ivory", 3); stepdia(mx + ax * 9.5 * 6.2 * gk, my + ay * 9.5 * 6.2 * gk, 1, 6.2 * gk, "indigo", 4)
    for r in range(rows):
        for i in range(gc_):
            gx, gy = fx0 + (i + .5) * px, fy0 + EL + (r + .5) * py
            paint("indigo", blob(gx, gy, gul), 3); paint("ivory", blob(gx, gy, sc(gul, .94)), 4)
            for q in ((gx - 400, gy - 400, gx, gy), (gx, gy, gx + 400, gy + 400)): paint(qc, clip(blob(gx, gy, sc(gul, .94)), *q), 5)
            places, lc = blockpos(gx, gy, 50 * m, 1.88 - WMAX / CAP, 0.44)
            for ch, lx, ly in places:
                c = "indigo" if (lx >= gx) == (ly < gy) else "red"
                if N == 4: paint(c, glyph(ch, lx, ly, lc), 6)
                else: contour(ch, lx, ly, lc, [c, ("ivory", 2.5)], 6)          # a block that is not two over two crosses the quarters: a line keeps it clear
            if not PURE and all(math.hypot(lx - gx, ly - gy) > lc * .6 for _, lx, ly in places): stepdia(gx, gy, 2, 5 * m, "indigo", 8); stepdia(gx, gy, 1, 5 * m, "ivory", 9)
    for y0_ in (fy0, fy1 - EL):
        paint("gold", rect(fx0, y0_, fx1, y0_ + EL), 10); paint("indigo", rect(fx0, y0_ + 4, fx1, y0_ + EL - 4), 11); n = N * max(1, round(16 / N)); w = fw / n
        for rr in range(2):
            for i in range(n): paint(("ivory", "gold", "sky", "rose")[(i // N + rr) % 4], glyph(wl(i), fx1 - (i + .5) * w, y0_ + 4 + (rr + .5) * (EL - 8) / 2, min(34, w * .7)), 12)
    borders(SPEC)

def t_kilim():
    """the flat-woven kilim: bands across, a row of stepped lozenges in each, a letter in each lozenge, so every band
    is the word; narrow stripes of the small word and of teeth between the bands"""
    SPEC = [("line", 4, "indigo"), ("px", 15, 3, "ivory", tile(PYR, {"X": "red"})), ("line", 3, "indigo"), ("micro", 15, "gold", "indigo"), ("line", 3, "indigo")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0
    nb = max(1, round((fh - 75) / 265 * REP)); SH = 75; BH = (fh - (nb + 1) * SH) / nb; na = across(4)
    pal = turn([("red", "indigo", "gold"), ("indigo", "red", "ivory"), ("green", "amber", "ivory"), ("wine", "sky", "gold"), ("teal", "red", "ivory"), ("amber", "indigo", "ivory")])
    def stripe(y):
        paint("indigo", rect(fx0, y, fx1, y + 4), 0); paint("indigo", rect(fx0, y + SH - 4, fx1, y + SH), 0)
        for k, (yy, gc, lc) in enumerate(((y + 4, "ivory", "red"), (y + SH - 4 - 21, "ivory", "indigo"))):
            paint(gc, rect(fx0, yy, fx1, yy + 21), 0); n = whole(fw, 21); w = fw / n
            for i in range(n): paint(lc, cl(wl(i), fx1 - (i + 1) * w, yy, w, 21, .74), 1)
        yz, s = y + 25, (SH - 50) / 4; nz = round(fw / s); sz = fw / nz; paint("gold", rect(fx0, yz, fx1, yz + SH - 50), 0)
        if PURE:                                 # the zigzag stripe: the small word instead
            n2 = whole(fw, SH - 50); w2 = fw / n2
            for i in range(n2): paint("red", cl(wl(i), fx1 - (i + 1) * w2, yz, w2, SH - 50, .74), 1)
        for v in range(0 if PURE else 4):
            for u in range(nz):
                if ZIG[v][int(abs(u + .5 - nz / 2)) % 6] == "X": paint("red", rect(fx0 + u * sz, yz + v * s, fx0 + (u + 1) * sz, yz + (v + 1) * s), 1)
    for b in range(nb + 1): stripe(fy0 + b * (SH + BH))
    for b in range(nb):
        y0_ = fy0 + SH + b * (SH + BH); gc, dc, lc = pal[b % len(pal)]; cy = y0_ + BH / 2; n = 13; s = fw / na / (2 * n + 1.6); sy = BH / (2 * n + 1); nm = max(6, min(13, round(13 * MOT)))
        paint(gc, rect(fx0, y0_, fx1, y0_ + BH, 1.0, 20), 0, rad(fx0 + fw / 2, cy, fw * .62, 1.0, .72))
        for i in range(na):
            cx = fx1 - (i + .5) * fw / na
            if PURE:                                                              # the lozenge: the word along its four sides, twice, one inside the other
                with group(cx, cy, (nm - 1) * s):
                    hw, hh = (nm - .3) * s, (nm - .3) * sy; wpoly([(cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)], s * 1.25, "ivory" if gc != "ivory" else "indigo", 1, space=0.35)
            else: stepdia(cx, cy, nm - 1, s, "ivory", 1, sy, saw=True); stepdia(cx, cy, nm - 3, s, "indigo" if gc != "indigo" else "gold", 2, sy, saw=True); stepdia(cx, cy, nm - 5, s, dc, 3, sy)
            contour(wl(i), cx, cy, min(BH * .36, fw / na * .42) * min(LET, 1.15) * nm / 13, [lc, ("indigo" if lc != "indigo" else "ivory", 3)], 4)
        for i in range(0 if PURE else na + 1):   # half lozenges between, from the edges of the band (drawn shapes: not with PURE)
            cx = fx1 - i * fw / na
            for sgn in (-1, 1):
                for j in range(6): w = 6 - j - .5; yy = cy + sgn * (n + .5 - j) * sy; paint("gold" if gc not in ("amber",) else "red", rect(cx - w * s, min(yy, yy - sgn * sy), cx + w * s, max(yy, yy - sgn * sy)), 1)
    borders(SPEC)

def t_suzani():
    """the embroidered suzani: great round flowers on a pale cloth, the word running round each in rings; a border of
    small flowers, a letter in each, so the border reads the word all the way round"""
    fc = turn(("red", "indigo", "pink"))
    def flower(x, y, w, h, i, lv):
        c = fc[(i // N) % 3]; paint(c, blob(x + w / 2, y + h / 2, lobes(37 * BORD, 12, .14), 96, 2), lv); paint("gold", blob(x + w / 2, y + h / 2, circ(24 * BORD), 64, 1), lv + 1)
    SPEC = [("line", 4, "red"), ("micro", 16, "cream", "red"), ("line", 3, "red"), ("main", 96, main_band("cream", ["indigo"], ("red", "ivory"), capk=.3, fill=flower)), ("line", 3, "red"),
            ("micro", 16, "red", "ivory"), ("line", 3, "indigo")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; fh = fy1 - fy0; LB = LOBE or 24
    ground(fb, "cream", round(fh / 18)); lattice(fb, 40, "~pink", "~pink", 1, 6, la=.3)
    def big(cx, cy, k, l=0):
        paint("indigo", blob(cx, cy, lobes(256 * k, LB, .08)), l + 2); paint("red", blob(cx, cy, lobes(248 * k, LB, .08)), l + 3, rad(cx, cy, 250 * k, .7, 1))
        ring(cx, cy, 208 * k, 39 * k, 8, "ivory", l + 4)
        paint("gold", blob(cx, cy, lobes(172 * k, LB, .07)), l + 4); paint("ivory", blob(cx, cy, lobes(165 * k, LB, .07)), l + 5); paint("pink", blob(cx, cy, lobes(158 * k, 12, .1)), l + 6)
        ring(cx, cy, 128 * k, 29 * k, 6, "indigo", l + 7)
        paint("indigo", blob(cx, cy, lobes(97 * k, 12, .12)), l + 7); paint("gold", blob(cx, cy, lobes(90 * k, 12, .12)), l + 8); paint("red", blob(cx, cy, lobes(82 * k, 12, .12)), l + 9)
        block(cx, cy, 42 * k, "ivory", l + 9)
    def leaves(cx, cy, k, n=10):
        """a wreath of bent leaves growing out of a flower, leaning one way and the other in turn; the flower is laid over their feet"""
        for i in range(n):
            lean = 1 if i % 2 == 0 else -1; ang = 2 * PI * (i + .5) / n; y0_ = cy - (256 * k + 16)
            paint(("indigo", "red")[i % 2], turned(drop(cx, y0_, 31, lean, L=2.3), cx, cy, ang), 2); paint("gold", turned(drop(cx, y0_ - 4, 15, lean, L=2.3), cx, cy, ang), 3)
    K0 = 0.88 * MOT; leaves(cxm, cym, K0); big(cxm, cym, K0, 2)
    def small(cx, cy, R, nw, c):
        paint("indigo", blob(cx, cy, lobes(R, 12, .12)), 2); paint(c, blob(cx, cy, lobes(R * .93, 12, .12)), 3); r = R * .66
        ring(cx, cy, r, min(R * .3, 2 * PI * r / nw / (4.4 * WSUM / (2028 / 525))), nw, "ivory", 4)
        paint("gold", blob(cx, cy, lobes(R * .4, 8, .12)), 4); paint("indigo", blob(cx, cy, lobes(R * .33, 8, .12)), 5); stamp(DIAM, cx, cy, R * .07, {"X": "ivory", "O": "gold"}, 6)
    yq = 122 if not STORY else 112; hwf = (fx1 - fx0) / 2; RB = 256 * K0 + 92                    # a small flower is left out where the great one has grown over its place
    for sx in (-1, 1):
        for sy in (-1, 1):
            if math.hypot(hwf - 118, fh / 2 - yq) > RB + 104: small(cxm + sx * (hwf - 118), cym + sy * (fh / 2 - yq), 104, 4, "pink" if sx * sy > 0 else "red")
        if hwf - 56 > RB + 48: small(cxm + sx * (hwf - 56), cym, 48, 2, "pink")
    for sy in (-1, 1):
        if fh / 2 - 66 > RB + 58 + (330 * min(MOT, 1.0) if STORY else 0): small(cxm, cym + sy * (fh / 2 - 66), 58, 2, "red")
        if STORY: big(cxm, cym + sy * (RB + 170 * min(MOT, 1.0)), 0.62 * min(MOT, 1.0))
    borders(SPEC, fr=("pink", 1.0))

def t_mamluk():
    """the Mamluk carpet of Cairo: red, green and light blue; one great wheel of stars and rings turning about the middle,
    the word round it four times over; a cartouche with the word above and below"""
    SPEC = [("line", 4, "green"), ("micro", 16, "red", "gold"), ("line", 3, "green"), ("main", 72, cartouche_band("green", turn([("red", "gold"), ("sky", "red")]), "gold", ("gold", "red"), ("gold", "red"))), ("line", 3, "gold"),
            ("px", 15, 3, "sky", tile(PYR, {"X": "red"})), ("line", 3, "green"), ("micro", 15, "gold", "red"), ("line", 3, "green")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; fw, fh = fx1 - fx0, fy1 - fy0; R = fw / 2; LB = LOBE or 16
    ground(fb, tone("cherry", 8, fy0, fy1), round(fh / 18)); lattice(fb, 40, "gold", "~navy", 1, 4)
    k = R / 382 * min(MOT, 1.0)
    paint("gold", blob(cxm, cym, star(392 * k, LB, .13)), 2); paint("green", blob(cxm, cym, star(384 * k, LB, .13)), 3)
    paint("gold", blob(cxm, cym, lobes(330 * k, LB, .06)), 4); paint("red", blob(cxm, cym, lobes(323 * k, LB, .06)), 5); ring(cxm, cym, 290 * k, 36 * k, 12, "gold", 6)
    paint("gold", blob(cxm, cym, star(262 * k, LB, .1, PI / LB)), 6); paint("sky", blob(cxm, cym, star(255 * k, LB, .1, PI / LB)), 7, rad(cxm, cym, 255 * k, .55, 1))
    paint("gold", blob(cxm, cym, lobes(228 * k, LB, .05)), 8); paint("green", blob(cxm, cym, lobes(222 * k, LB, .05)), 9); ring(cxm, cym, 195 * k, 34 * k, 8, "gold", 10)
    paint("gold", blob(cxm, cym, star(170 * k, 8, .2)), 10); paint("red", blob(cxm, cym, star(162 * k, 8, .2)), 11)
    paint("gold", blob(cxm, cym, lobes(132 * k, 8, .08)), 12); paint("sky", blob(cxm, cym, lobes(126 * k, 8, .08)), 13, rad(cxm, cym, 126 * k, .3, 1))
    ring(cxm, cym, 100 * k, 19 * k, 8, "red", 13)
    paint("gold", blob(cxm, cym, star(80 * k, 8, .18, PI / 8)), 13); block(cxm, cym, 30 * k, "red", 13)
    for sx in (-1, 1):
        for sy in (-1, 1): rosette(cxm + sx * (R - 62), cym + sy * (R - 62), 54, ("gold", "sky"), 2, 2, 8, "red")
    ph = (fh - 2 * R) / 2
    for sy in (-1, 1):
        y = cym + sy * (R + ph / 2)
        if ph > 60:
            hh = min(ph / 2 - 8, 60); wc = fitcap(430, hh * 1.05, .1)
            paint("gold", blob(cxm, y, oval(250, hh, 3.0)), 2); paint("green", blob(cxm, y, oval(244, hh - 6, 3.0)), 3)
            for ch, px, py in word_row(fx0, fx1, y, wc, .1): paint("gold", glyph(ch, px, py, wc), 4)
            for sx in (-1, 1): rosette(cxm + sx * 310, y, min(hh, 44), ("gold", "sky"), 2, 1, 8, "red")
    borders(SPEC, fr=("green", 1.0))

def t_kazak():
    """the bold village carpet of the Caucasus: two great stepped medallions, toothed all round, half the word in each,
    so the two read the word: אג above, אב below. stars thrown over a red ground"""
    SPEC = [("line", 4, "indigo"), ("px", 15, 3, "ivory", tile(PYR, {"X": "red"})), ("line", 3, "indigo"),
            ("main", 90, main_band("ivory", ["red", "indigo", "green", "amber"], ("red", "ivory"), capk=.56, pitch=0.98,
                                   sep=lambda cx, cy, t, lv: None if PURE else (stepdia(cx, cy, 2, t * 0.05, "indigo", lv), stepdia(cx, cy, 1, t * 0.05, "gold", lv + 1)))), ("line", 3, "indigo"),
            ("px", 16, 4, "red", tile(HOOK, {"X": "ivory"})), ("line", 3, "indigo")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; fw, fh = fx1 - fx0, fy1 - fy0
    ground(fb, tone("red", 21, fy0, fy1), round(fh / 19)); lattice(fb, 40, None, "~navy", 1, la=.5)
    ia, ib_ = pick(("green", "indigo"), ("indigo", "green"), ("teal", "indigo"), ("green", "wine"))
    s = fw / 76; ny0 = int((fh / 2 - 50) / s / 2) - 1; mk = min(MOT, 1.06); nx = max(14, round(31 * mk)); ny = max(9, round(ny0 * mk)); cut = min(12, ny - 6); half = math.ceil(N / 2)
    def octo(cx, cy, d, c, lv, a=1.0):
        for j in range(-(ny - d), ny - d + 1):
            w = (nx - d) - max(0, abs(j) - (ny - d - cut)); paint(c, rect(cx - w * s, cy + (j - .5) * s, cx + w * s, cy + (j + .5) * s, 1.0, 1), lv, a)
    def teeth(cx, cy, c, lv):
        for u in range(-(nx - cut) + 1, nx - cut, 2):
            for sg in (-1, 1): paint(c, rect(cx + (u - .5) * s, cy + sg * (ny + 1) * s - s / 2, cx + (u + .5) * s, cy + sg * (ny + 1) * s + s / 2), lv)
        for v in range(-(ny - cut) + 1, ny - cut, 2):
            for sg in (-1, 1): paint(c, rect(cx + sg * (nx + .5) * s - s / 2, cy + (v - .5) * s, cx + sg * (nx + .5) * s + s / 2, cy + (v + .5) * s), lv)
    for (cy, pair, inner) in ((cym - (ny0 + 2.2) * s, WORDL[:half], ia), (cym + (ny0 + 2.2) * s, WORDL[half:], ib_)):
        octo(cxm, cy, 0, "ivory", 2); (None if PURE else teeth(cxm, cy, "ivory", 2)); octo(cxm, cy, 2, ib_ if inner == ia else ia, 3); octo(cxm, cy, 4, "gold", 4)
        octo(cxm, cy, 5, inner, 5)
        if not pair: continue
        cap = min(2 * (ny - 7) * s * .78, 190) * LET; cap = min(cap, 2 * (nx - 9) * s / (sum(gw(c, 1.0) for c in pair) + .16 * (len(pair) - 1)))
        wtot = sum(gw(c, cap) for c in pair) + cap * .16 * (len(pair) - 1); px = cxm + wtot / 2
        for ch in pair:
            w = gw(ch, cap); glaze("black", glyph(ch, px - w / 2 + 9, cy + 9, cap), 5, .55); contour(ch, px - w / 2, cy, cap, ["ivory", ("red", 6), ("gold", 5)], 6); px -= w + cap * .16
    for sx in (-1, 0, 1):
        if PURE: rose(cxm + sx * 220, cym, 3.6 * s, "ivory", 2); continue
        stepdia(cxm + sx * 220, cym, 3, s, "ivory", 2); stepdia(cxm + sx * 220, cym, 2, s, "indigo", 3); stepdia(cxm + sx * 220, cym, 0, s, "gold", 4)
    k = 0; y = fy0 + 30                           # stars down both sides and in the cut corners of the medallions, the same left and right
    while y < fy1 - 20:
        for x in (fx0 + 27, fx1 - 27): stamp(STAR8, x, y, 3.6, {"X": ("ivory", "gold", "sky")[k % 3], "O": "red"}, 2)
        y += 58; k += 1
    for sgy in (-1, 1):
        for sg2 in (-1, 1):
            for sgx in (-1, 1): stamp(STAR8, cxm + sgx * (nx - 3) * s, cym + sgy * (ny0 + 2.2) * s + sg2 * (ny - 3) * s, 4.4, {"X": "gold" if sg2 * sgy > 0 else "ivory", "O": "red"}, 2)
    borders(SPEC)

# ---------------------------------------------------------------- more carpets (0.6)
def poly(R, n, ph=0.0):
    """a shape with n straight sides, a corner at angle ph"""
    a = 2 * PI / n; return lambda th: R * math.cos(a / 2) / np.cos(np.mod(th - ph, a) - a / 2)
def star2(R, n, ph=0.0):
    """two such shapes laid across each other: a star of 2n points with straight sides"""
    f, g = poly(R, n, ph), poly(R, n, ph + PI / n); return lambda th: np.maximum(f(th), g(th))
@_group(0, 1, 2)
def flower(x, y, R, fill, ch, lc, lv, lob=6, rim="gold"):
    """a small flower that holds one letter"""
    paint(rim, blob(x, y, lobes(R, lob, .2), 72, 2), lv); paint(fill, blob(x, y, lobes(R * .84, lob, .2), 72, 2), lv + 1)
    if ch: paint(lc, glyph(ch, x, y, R * 0.98 * CAP / max(WMAX, CAP)), lv + 2)
def leaf(x, y, ang, R, c, lv, lean=1):
    if PURE: wcurve([(x, y), (x + 2.3 * R * math.sin(ang), y - 2.3 * R * math.cos(ang))], R * .62, c, lv, nw=1); return          # a leaf: the word set along it
    paint(c, turned(drop(x, y, R, lean, L=2.2), x, y, ang), lv)          # a bent leaf with its foot at x, y, pointing along ang (0 = up)

def t_isfahan():
    """the arabesque carpet: vines spring from a pointed medallion and coil over a dark field, the same four ways; on
    every vine flowers that hold the word in order from its root to its heart, and leaves between"""
    SPEC = std(cartouche_band("red", [("indigo", "gold"), ("ivory", "red")], "gold", ("gold", "indigo"), ("gold", "red")), outer="red", g1=("gold", "indigo"), g2=("red", "ivory"), tooth="red", mt=84)
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; hw, hh = (fx1 - fx0) / 2, (fy1 - fy0) / 2
    ground(fb, tone("indigo", 31, fy0, fy1), round(2 * hh / 18)); lattice(fb, 40, None, "blue", 1)
    rows = max(1, round(hh / 225 * REP)); RX, RY = hw * 0.47, hh / rows * 0.485; FR = min(28, min(RX, RY) * 0.27); pal = turn(["rose", "ivory", "sky", "gold"]); T = 1.55
    for sx in (1, -1):
        for sy in (1, -1):
            for r in range(rows):
                cx, cy = cxm + sx * hw * 0.52, cym + sy * hh * (r + .5) / rows; a0 = math.atan2(cym - cy, cxm - cx); d = sx * sy * (1 if r % 2 == 0 else -1)
                def at(t): a = a0 + d * 2 * PI * T * t; f = 1 - 0.8 * t; return cx + RX * f * math.cos(a), cy + RY * f * math.sin(a)
                paint("gold", stroke([(cxm, cym)] + [at(t) for t in np.linspace(0, 1, 170)], 6.0), 1); ts = [0.2 + 0.8 * (i / max(1, N - 1)) for i in range(N)] if N > 1 else [1.0]
                for k in range(1, 19):
                    t = k / 19.3
                    if min(abs(t - q) for q in ts) < 0.045: continue
                    (xa, ya_), (xb, yb_) = at(t - .01), at(t + .01); side = 1 if k % 2 else -1; nx_, ny_ = -(yb_ - ya_) * side, (xb - xa) * side
                    x, y = at(t); leaf(x, y, math.atan2(ny_, nx_) + PI / 2, 13.5, ("sky", "rose", "green")[k % 3], 2, side)
                for i, t in enumerate(ts): x, y = at(t); c = pal[i % len(pal)]; flower(x, y, FR, c, WORDL[i], "indigo", 3)
    Rm = min(hw * .42, 150) * MOT; cut = lambda R: times(ogee(R, LOBE or 8, .16), oval(1.0, 1.15, 2.0))
    paint("gold", blob(cxm, cym, cut(Rm)), 6); paint("ivory", blob(cxm, cym, cut(Rm - 5)), 7); paint("red", blob(cxm, cym, cut(Rm - 11)), 8)
    ring(cxm, cym, Rm * .66, Rm * .14, 4, "gold", 9)
    paint("gold", blob(cxm, cym, lobes(Rm * .47, 8, .1)), 9); paint("sky", blob(cxm, cym, lobes(Rm * .43, 8, .1)), 10, rad(cxm, cym, Rm * .43, .35, 1)); block(cxm, cym, Rm * .2, "indigo", 10)
    for sy in (-1, 1):                                      # a pendant above and below, hung by a stem, the word in each
        py = cym + sy * (Rm * 1.15 + 74)
        if abs(py - cym) + 66 < hh:
            paint("gold", rect(cxm - 2.5, min(py, cym), cxm + 2.5, max(py, cym)), 5); paint("gold", blob(cxm, py, times(oval(46, 62, 1.5), lobes(1, 8, .1))), 6); paint("red", blob(cxm, py, times(oval(40, 56, 1.5), lobes(1, 8, .1))), 7); block(cxm, py, 18, "ivory", 7)
    borders(SPEC)

def t_heriz():
    """the village carpet of Heriz: one great medallion cut in straight lines, stars laid over squares, corners cut off
    by straight ivory spandrels; the word round the medallion and whole at its heart"""
    def hexa(x, y, w, h, i, lv): paint("ivory", blob(x + w / 2, y + h / 2, poly(42 * BORD * .86, 6, PI / 6), 48, 2), lv); paint(("red", "green")[(i // N) % 2], blob(x + w / 2, y + h / 2, poly(36 * BORD * .86, 6, PI / 6), 48, 2), lv + 1)
    SPEC = [("line", 4, "indigo"), ("px", 12, 3, "ivory", tile(PYR, {"X": "indigo"})), ("line", 3, "indigo"),
            ("main", 92, main_band("indigo", ["ivory", "gold"], ("red", "ivory"), capk=.38, per=N, fill=hexa, pitch=1.0,
                                   sep=lambda cx, cy, t, lv: None if PURE else (stepdia(cx, cy, 2, t * 0.045, "gold", lv), stepdia(cx, cy, 1, t * 0.045, "red", lv + 1)))), ("line", 3, "indigo"),
            ("px", 15, 3, "ivory", tile(PYR, {"X": "red"})), ("line", 3, "gold")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; hw, hh = (fx1 - fx0) / 2, (fy1 - fy0) / 2
    ground(fb, tone("red", 41, fy0, fy1), round(2 * hh / 18)); lattice(fb, 40, "gold", "~navy", 1, 8)
    Rc = min(hw, hh) * 0.62
    for sx in (-1, 1):
        for sy in (-1, 1):
            qx, qy = cxm + sx * hw, cym + sy * hh
            paint("indigo", blob(qx, qy, poly(Rc, 4), 96, 2), 2); paint("ivory", blob(qx, qy, poly(Rc - 7, 4), 96, 2), 3); paint("gold", blob(qx, qy, poly(Rc * .62, 4), 96, 2), 4); paint("sky", blob(qx, qy, poly(Rc * .62 - 6, 4), 96, 2), 5)
            rosette(qx - sx * Rc * .21, qy - sy * Rc * .21, min(Rc * .17, 36), ("gold", "red"), 6, 1, 8, "ivory")
    R1 = min(hw * 0.92, hh * 0.66) * min(MOT, 1.05); sq = oval(1.0, min(1.25, hh / hw * 0.8), 2.0); S = lambda f: times(f, sq)
    paint("gold", blob(cxm, cym, S(star2(R1, 4))), 6); paint("indigo", blob(cxm, cym, S(star2(R1 - 7, 4))), 7); paint("gold", blob(cxm, cym, S(poly(R1 * .80, 8, PI / 8))), 8); paint("ivory", blob(cxm, cym, S(poly(R1 * .80 - 6, 8, PI / 8))), 9)
    ring(cxm, cym, R1 * .62, R1 * .105, 8, "red", 10)
    paint("indigo", blob(cxm, cym, star2(R1 * .50, 4)), 10); paint("red", blob(cxm, cym, star2(R1 * .50 - 6, 4)), 11); paint("gold", blob(cxm, cym, poly(R1 * .33, 8, PI / 8)), 12); paint("indigo", blob(cxm, cym, poly(R1 * .33 - 5, 8, PI / 8)), 13)
    block(cxm, cym, R1 * .145, "ivory", 13)
    for sy in (-1, 1):                                      # the pendants: a lozenge on a stem, above and below
        py = cym + sy * (R1 * float(sq(np.array(PI / 2))) + 46)
        if abs(py - cym) < hh - 40: paint("indigo", rect(cxm - 3, min(py, cym), cxm + 3, max(py, cym)), 5); paint("gold", blob(cxm, py, poly(34, 4), 48, 2), 6); paint("indigo", blob(cxm, py, poly(27, 4), 48, 2), 7); stamp(STAR8, cxm, py, 4, {"X": "ivory", "O": "gold"}, 8)
    borders(SPEC)

def t_tree():
    """the tree of life under an arch: a trunk up the middle and boughs to both sides, heavy with leaves; at the end of
    every bough a flower with a letter, so each side reads the word from the top; the word whole in the crown and at the root"""
    def disc(x, y, w, h, i, lv): paint("gold", blob(x + w / 2, y + h / 2, lobes(40 * BORD * .86, 8, .14), 96, 2), lv); paint(("red", "indigo")[(i // N) % 2], blob(x + w / 2, y + h / 2, lobes(35 * BORD * .86, 8, .14), 96, 2), lv + 1)
    SPEC = std(main_band("green", ["ivory", "gold"], ("ivory", "red"), capk=.4, per=N, fill=disc, pitch=1.0, sep=lambda cx, cy, t, lv: stamp(STAR8, cx, cy, t * 0.034, {"X": "ivory", "O": "gold"}, lv)),
               outer="green", g1=("cream", "indigo"), g2=("red", "ivory"), tooth="green", mt=80)
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; hw, hh = (fx1 - fx0) / 2, (fy1 - fy0) / 2; fh = 2 * hh
    aw, ya, yw, ST = hw - 14, fy0 + 26, fy0 + min(0.36 * fh, 330), 9; ys = [yw - (yw - ya) * k / (ST - 1) for k in range(ST)]
    def zig(c, lv, d=0.0, a=1.0):
        paint(c, rect(cxm - aw + d, yw + d, cxm + aw - d, fy1 + 20, 1.0, 26 if not isinstance(c, str) else 1), lv, a)
        for k in range(1, ST): hk = aw * (1 - k / ST) ** 0.8; paint(c, rect(cxm - hk + d, ys[k] + d, cxm + hk - d, ys[k - 1] + d), lv, a)
    def inside(x, y, d):
        if y >= yw + d: return abs(x - cxm) <= aw - d
        for k in range(1, ST):
            if ys[k] + d <= y < ys[k - 1] + d: return abs(x - cxm) <= aw * (1 - k / ST) ** 0.8 - d
        return False
    ground(fb, tone("red", 51, fy0, fy1), round(fh / 18)); lattice(fb, 40, "gold", "~navy", 1, 4, skip=lambda x, y: inside(x, y, 2))
    zig("gold", 2); zig("indigo", 3, 4); zig(tone("cream", 52, fy0, fy1), 4, 9); lattice(fb, 40, None, "~gold", 5, la=.6, skip=lambda x, y: not inside(x, y, 20))
    top, foot = ya + 150, fy1 - 118; nb = N * max(1, round((foot - top) / 100 * REP / N)); dy = (foot - top) / (nb + 0.3); FR = min(34, dy * 0.36) * min(MOT, 1.1)
    trunk = [(cxm + 7 * math.sin((y - top) / 70), y) for y in np.linspace(top - 40, foot + 8, 70)]; paint("wine", stroke(trunk, 19), 6)
    for i in range(nb):
        y = top + (i + .6) * dy; L = min(hw * (0.50 + 0.34 * i / max(1, nb - 1)), aw - 20 if y > yw + 30 else aw * 0.62) - FR - 6
        for sx in (-1, 1):
            pts = [(cxm + sx * L * t, y + 40 * (1 - t) ** 2 - 14 * math.sin(PI * t)) for t in np.linspace(0, 1, 40)]; paint("wine", stroke(pts, 8), 6)
            for k in range(1, 8):
                t = k / 8.3; x, yy = pts[int(t * 39)]; up = 1 if k % 2 else -1; leaf(x, yy, (0 if up > 0 else PI) + sx * 0.55, 14, ("green", "teal", "green", "gold")[k % 4], 7, sx * up)
            flower(pts[-1][0], pts[-1][1], FR, ("red", "indigo", "rose", "sky")[i % 4], WORDL[i % N], "ivory" if i % 4 < 2 else "indigo", 8, 8)
    Rc = min(70, hw * .22); paint("gold", blob(cxm, top - 62, lobes(Rc, 12, .12)), 8); paint("red", blob(cxm, top - 62, lobes(Rc - 6, 12, .12)), 9); block(cxm, top - 62, Rc * .36, "ivory", 9)
    A, B = min(hw * .66, 240), 36; ry = fy1 - 58; wc = fitcap(2 * A * .78, 40, .1)                    # the root: the word whole, in a cartouche the tree stands on
    paint("gold", blob(cxm, ry, oval(A + 4, B + 4, 2.6), 160, 3), 8); paint("indigo", blob(cxm, ry, oval(A, B, 2.6), 160, 3), 9)
    for ch, px, py in word_row(cxm - A, cxm + A, ry, wc, .1): paint("gold", glyph(ch, px, py, wc), 10)
    borders(SPEC)

def t_khesti():
    """the tile carpet of the Bakhtiari: square compartments, a letter in each, so every row is the word; each compartment
    has its own ground and frames its letter its own way: a flower, a boteh, a star, a niche"""
    SPEC = [("line", 4, "indigo"), ("px", 12, 3, "ivory", pole(["red", "ivory", "indigo", "ivory"])), ("line", 3, "indigo"),
            ("main", 84, main_band("indigo", ["gold", "ivory", "rose"], ("red", "ivory"), capk=.56, pitch=0.98, sep=lambda cx, cy, t, lv: None if PURE else (stepdia(cx, cy, 2, t * 0.05, "red", lv), stepdia(cx, cy, 1, t * 0.05, "gold", lv + 1)))),
            ("line", 3, "gold"), ("px", 15, 3, "ivory", tile(PYR, {"X": "red"})), ("line", 3, "indigo")]
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0
    nc = across(4); cw = fw / nc; nr = max(1, round(fh / cw)); chh = fh / nr; G = {"red": ("indigo", "ivory"), "indigo": ("red", "ivory"), "green": ("gold", "indigo"), "cream": ("red", "ivory"), "wine": ("gold", "indigo"), "teal": ("ivory", "red")}
    gs = turn(["red", "indigo", "green", "cream", "wine", "teal"]); m = min(cw, chh)
    for r in range(nr):
        for i in range(nc):
            x0, y0 = fx1 - (i + 1) * cw, fy0 + r * chh; cx, cy = x0 + cw / 2, y0 + chh / 2; gc = gs[(r * 2 + i) % len(gs)]; fill, lc = G[gc]; ch = wl(i); kind = (r + i) % 4
            paint(gc, rect(x0, y0, x0 + cw, y0 + chh, 1.0, 6), 0, rad(cx, cy, m * .8, 1.0, .78)); frame("ivory", x0, y0, x0 + cw, y0 + chh, 3.2, 1); frame("gold" if gc != "cream" else "indigo", x0 + 7, y0 + 7, x0 + cw - 7, y0 + chh - 7, 2.4, 1)
            for qx in (x0 + 19, x0 + cw - 19):
                for qy in (y0 + 19, y0 + chh - 19): stamp(DIAM, qx, qy, 2.6, {"X": "gold" if gc != "cream" else "red", "O": "ivory"}, 1)
            rim = "gold" if fill != "gold" else "ivory"; R = m * 0.33 * min(MOT, 1.1); cap = R * 0.92
            if kind == 0: paint(rim, blob(cx, cy, lobes(R, 8, .16), 96, 2), 2); paint(fill, blob(cx, cy, lobes(R - 5, 8, .16), 96, 2), 3)
            elif kind == 1: lean = 1 if r % 2 == 0 else -1; paint(rim, drop(cx - lean * 6, cy + R * .34, R * .74, lean), 2); paint(fill, drop(cx - lean * 6, cy + R * .34, R * .74 - 4.5, lean), 3); cy = cy + R * .34; cx = cx - lean * 6; cap = R * .78
            elif kind == 2: paint(rim, blob(cx, cy, star2(R * 1.04, 4), 96, 2), 2); paint(fill, blob(cx, cy, star2(R * 1.04 - 5.5, 4), 96, 2), 3); cap = R * .82
            else:
                for q, c in ((0.0, rim), (4.5, fill)):
                    paint(c, rect(cx - R * .78 + q, cy - R * .2 + q, cx + R * .78 - q, cy + R - q), 2 if q == 0 else 3)
                    for k in range(1, 5): hk = R * .78 * (1 - k / 5); paint(c, rect(cx - hk + q, cy - R * .2 - k * R * .2 + q, cx + hk - q, cy - R * .2 - (k - 1) * R * .2 + q), 2 if q == 0 else 3)
                cy = cy + R * .3; cap = R * .82
            paint(lc, glyph(ch, cx, cy, cap * CAP / max(WMAX, CAP) * min(LET, 1.1)), 4)
    borders(SPEC)

def t_ushak():
    """the star carpet of Ushak: great pointed stars down the middle and half stars at the sides, a pattern without end
    that the border cuts where it falls. every whole star holds the word; a star the border cuts holds none"""
    def disc(x, y, w, h, i, lv): paint("gold", blob(x + w / 2, y + h / 2, lobes(40 * BORD * .86, 8, .14), 96, 2), lv); paint(("red", "sky")[(i // N) % 2], blob(x + w / 2, y + h / 2, lobes(35 * BORD * .86, 8, .14), 96, 2), lv + 1)
    SPEC = std(main_band("indigo", ["ivory", "indigo"], ("gold", "indigo"), capk=.4, per=N, fill=disc, pitch=1.0, sep=lambda cx, cy, t, lv: stamp(STAR8, cx, cy, t * 0.034, {"X": "ivory", "O": "gold"}, lv)),
               outer="red", g1=("gold", "red"), g2=("indigo", "gold"), tooth="indigo", mt=80)
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; hw, hh = (fx1 - fx0) / 2, (fy1 - fy0) / 2
    ground(fb, tone("cherry", 61, fy0, fy1), round(2 * hh / 18)); lattice(fb, 40, "gold", "~navy", 1, 4)
    Rs = min(hw * 0.46, 170) * min(MOT, 1.05); py = hh / max(1, round(hh / (2.75 * Rs) * REP)); LB = LOBE or 8
    def star_(cx, cy, whole_):
        cut = lambda R: ogee(R, LB, .2, .6)
        paint("gold", blob(cx, cy, cut(Rs)), 2); paint("ivory", blob(cx, cy, cut(Rs - 5)), 3); paint("indigo", blob(cx, cy, cut(Rs - 11)), 4)
        paint("gold", blob(cx, cy, lobes(Rs * .42, 8, .1)), 6); paint("red", blob(cx, cy, lobes(Rs * .42 - 5, 8, .1)), 7)
        paint("gold", blob(cx, cy, lobes(Rs * .31, 8, .12)), 8); paint("sky", blob(cx, cy, lobes(Rs * .31 - 4.5, 8, .12)), 9, rad(cx, cy, Rs * .31, .35, 1))
        if whole_: ring(cx, cy, Rs * .6, Rs * .15, 8, "gold", 5); block(cx, cy, Rs * .125, "indigo", 9)
        else: stamp(STAR8, cx, cy, Rs * .05, {"X": "indigo", "O": "gold"}, 10)
    def loz(cx, cy, whole_):
        R = Rs * .27; paint("gold", blob(cx, cy, times(ogee(R, 4, .2, .8), oval(1, 1.25, 2))), 2); paint("sky", blob(cx, cy, times(ogee(R - 5, 4, .2, .8), oval(1, 1.25, 2))), 3)
        if whole_: block(cx, cy, R * .3, "indigo", 3)
    k = 0
    while k * py - Rs < hh:
        for sy in ((1,) if k == 0 else (1, -1)): cy = cym + sy * k * py; star_(cxm, cy, abs(cy - cym) + Rs <= hh)
        k += 1
    k = 0
    while (k + .5) * py - Rs < hh:
        for sy in (1, -1):
            cy = cym + sy * (k + .5) * py
            for sx in (-1, 1): star_(cxm + sx * hw, cy, False)
            loz(cxm, cy, abs(cy - cym) + Rs * .34 <= hh)
        k += 1
    for k in range(0, int(hh / py) + 2):
        for sy in ((1,) if k == 0 else (1, -1)):
            for sx in (-1, 1): loz(cxm + sx * hw, cym + sy * k * py, False)
    borders(SPEC)


# ================================================================ the composer: a carpet put together from parts
PART_CHOICES = {
    "border": [("cartouche", "Cartouches", "The word whole in long cartouches, a small medallion between every two"),
               ("letters", "Large letters", "The word all the way round in large outlined letters"),
               ("chain", "Chain of medallions", "A small medallion for every letter, a bud between every two"),
               ("hexagons", "Hexagons", "A six-sided medallion for every letter, a stepped lozenge between"),
               ("flowers", "Flowers", "A round flower for every letter, on a pale band")],
    "ground": [("red", "Madder red", "The field is madder red"), ("indigo", "Indigo", "The field is indigo"), ("wine", "Wine", "The field is deep wine"),
               ("green", "Green", "The field is green"), ("teal", "Teal", "The field is teal"), ("cream", "Ivory", "The field is pale wool")],
    "centre": [("pointed", "Pointed medallion", "Pointed and taller than wide, the word in two rings and as a block at its heart"),
               ("round", "Round medallion", "Lobed all round, the word in two rings and as a block at its heart"),
               ("angular", "Angular medallion", "Cut in straight lines: a star laid over squares, an octagon with the word round it"),
               ("wheel", "Wheel of stars", "Rings of stars and lobes turning about the middle, the word round it three times"),
               ("flower", "Great flower", "A great embroidered flower in a wreath of leaves"),
               ("none", "None", "No centre: the field pattern fills the whole field")],
    "field": [("rosettes", "Rosettes", "Small flowers in rows, the word round each"), ("guls", "Guls", "Quartered guls, the word as a block in each"),
              ("boteh", "Boteh rows", "Rows of boteh, a letter in each, every row the word"), ("diamonds", "Lozenges", "Stepped lozenges with hooked edges, the word as a block in each"),
              ("vines", "Vines", "Vines that coil out from the middle, flowers on them that hold the word in order"), ("none", "Plain", "Only the small word that fills the ground")],
    "corner": [("quarter", "Quarter medallions", "A quarter of a medallion in every corner, the word whole in every quarter of its rings"),
               ("spandrel", "Spandrels", "Straight-cut corner pieces"), ("rosette", "Rosettes", "A flower in every corner, the word round it"), ("none", "None", "Nothing in the corners")],
    "pendant": [("yes", "Pendants", "A pendant on a stem above and below the centre, the word in each"), ("no", "No pendants", "")],
}
PART_DEFAULT = {k: v[0][0] for k, v in PART_CHOICES.items()}; PARTS = dict(PART_DEFAULT)
LIGHT = ("ivory", "gold", "sky", "rose", "cream", "amber", "pale")
def lc(c): return "indigo" if c in LIGHT else "ivory"                     # the letter colour that reads on a fill
def _disc(cols):
    def f(x, y, w, h, i, lv): paint("gold", blob(x + w / 2, y + h / 2, lobes(40 * BORD * .86, 8, .14), 96, 2), lv); paint(cols[(i // N) % len(cols)], blob(x + w / 2, y + h / 2, lobes(35 * BORD * .86, 8, .14), 96, 2), lv + 1)
    return f
def _hexa(cols):
    def f(x, y, w, h, i, lv): paint("ivory", blob(x + w / 2, y + h / 2, poly(42 * BORD * .86, 6, PI / 6), 48, 2), lv); paint(cols[(i // N) % len(cols)], blob(x + w / 2, y + h / 2, poly(36 * BORD * .86, 6, PI / 6), 48, 2), lv + 1)
    return f
def _bloom(cols):
    def f(x, y, w, h, i, lv): paint(cols[(i // N) % len(cols)], blob(x + w / 2, y + h / 2, lobes(37 * BORD, 12, .14), 96, 2), lv); paint("gold", blob(x + w / 2, y + h / 2, circ(24 * BORD), 64, 1), lv + 1)
    return f
def _bud(cx, cy, t, lv): stamp(STAR8, cx, cy, t * 0.034, {"X": "ivory", "O": "gold"}, lv)
def _sdia(c1, c2): return lambda cx, cy, t, lv: None if PURE else (stepdia(cx, cy, 2, t * 0.045, c1, lv), stepdia(cx, cy, 1, t * 0.045, c2, lv + 1))

@_group(0, 1, 2)
def c_round(cx, cy, R, centre=True, quad=False, inward=False, pointed=False):
    """the medallion of the city carpets, lobed (or pointed and taller than wide); the word in two rings and as a block at its heart"""
    k = R / 262; LB = LOBE or 16; th = -90.0
    if pointed: cut = lambda r: times(ogee(r * k, LB, .09), oval(1.0, 1.12, 2.0)); a, b, c = 262, 257, 250
    else: cut = lambda r: lobes(r * k, LB, .10); a, b, c = 256, 251, 243
    paint("gold", blob(cx, cy, cut(a)), 2); paint("ivory", blob(cx, cy, cut(b)), 3); paint("indigo", blob(cx, cy, cut(c)), 4)
    ring(cx, cy, 205 * k, 40 * k, 8, "gold", 5, th, inward, quad=quad)
    paint("ivory", blob(cx, cy, lobes(172 * k, LB, .08)), 5); paint("red", blob(cx, cy, lobes(166 * k, LB, .08)), 6)
    ring(cx, cy, 138 * k, 27 * k, 8, "ivory", 7, th, inward, quad=quad)
    paint("gold", blob(cx, cy, lobes(110 * k, 8, .12)), 7); paint("sky", blob(cx, cy, lobes(104 * k, 8, .12)), 8, rad(cx, cy, 104 * k, 0.35, 1.0))
    if centre: block(cx, cy, 56 * k, "indigo", 9, echo=None if KNOTS else ("pink", 7 * k))
    return a * k * (1.12 if pointed else 1.0)
@_group(0, 1, 2)
def c_angular(cx, cy, R):
    """the medallion of Heriz, cut in straight lines"""
    paint("gold", blob(cx, cy, star2(R, 4)), 2); paint("indigo", blob(cx, cy, star2(R - 7, 4)), 3); paint("gold", blob(cx, cy, poly(R * .80, 8, PI / 8)), 4); paint("ivory", blob(cx, cy, poly(R * .80 - 6, 8, PI / 8)), 5)
    ring(cx, cy, R * .62, R * .105, 8, "red", 6)
    paint("indigo", blob(cx, cy, star2(R * .50, 4)), 6); paint("red", blob(cx, cy, star2(R * .50 - 6, 4)), 7); paint("gold", blob(cx, cy, poly(R * .33, 8, PI / 8)), 8); paint("indigo", blob(cx, cy, poly(R * .33 - 5, 8, PI / 8)), 9)
    block(cx, cy, R * .145, "ivory", 9); return R
@_group(0, 1, 2)
def c_wheel(cx, cy, R):
    """the wheel of the Mamluk carpets"""
    k = R / 392; LB = LOBE or 16
    paint("gold", blob(cx, cy, star(392 * k, LB, .13)), 2); paint("green", blob(cx, cy, star(384 * k, LB, .13)), 3)
    paint("gold", blob(cx, cy, lobes(330 * k, LB, .06)), 4); paint("red", blob(cx, cy, lobes(323 * k, LB, .06)), 5); ring(cx, cy, 290 * k, 36 * k, 12, "gold", 6)
    paint("gold", blob(cx, cy, star(262 * k, LB, .1, PI / LB)), 6); paint("sky", blob(cx, cy, star(255 * k, LB, .1, PI / LB)), 7, rad(cx, cy, 255 * k, .55, 1))
    paint("gold", blob(cx, cy, lobes(228 * k, LB, .05)), 8); paint("green", blob(cx, cy, lobes(222 * k, LB, .05)), 9); ring(cx, cy, 195 * k, 34 * k, 8, "gold", 10)
    paint("gold", blob(cx, cy, star(170 * k, 8, .2)), 10); paint("red", blob(cx, cy, star(162 * k, 8, .2)), 11)
    paint("gold", blob(cx, cy, lobes(132 * k, 8, .08)), 12); paint("sky", blob(cx, cy, lobes(126 * k, 8, .08)), 13, rad(cx, cy, 126 * k, .3, 1)); ring(cx, cy, 100 * k, 19 * k, 8, "red", 13)
    paint("gold", blob(cx, cy, star(80 * k, 8, .18, PI / 8)), 13); block(cx, cy, 30 * k, "red", 13); return R
@_group(0, 1, 2)
def c_flower(cx, cy, R):
    """the great flower of the suzani, in a wreath of bent leaves"""
    k = R / 340; LB = LOBE or 24
    for i in range(10):
        lean = 1 if i % 2 == 0 else -1; ang = 2 * PI * (i + .5) / 10; y0 = cy - (256 + 16) * k
        paint(("indigo", "red")[i % 2], turned(drop(cx, y0, 31 * k, lean, L=2.3), cx, cy, ang), 2); paint("gold", turned(drop(cx, y0 - 4 * k, 15 * k, lean, L=2.3), cx, cy, ang), 3)
    paint("indigo", blob(cx, cy, lobes(256 * k, LB, .08)), 4); paint("red", blob(cx, cy, lobes(248 * k, LB, .08)), 5, rad(cx, cy, 250 * k, .7, 1)); ring(cx, cy, 208 * k, 39 * k, 8, "ivory", 6)
    paint("gold", blob(cx, cy, lobes(172 * k, LB, .07)), 6); paint("ivory", blob(cx, cy, lobes(165 * k, LB, .07)), 7); paint("pink", blob(cx, cy, lobes(158 * k, 12, .1)), 8); ring(cx, cy, 128 * k, 29 * k, 6, "indigo", 9)
    paint("indigo", blob(cx, cy, lobes(97 * k, 12, .12)), 9); paint("gold", blob(cx, cy, lobes(90 * k, 12, .12)), 10); paint("red", blob(cx, cy, lobes(82 * k, 12, .12)), 11); block(cx, cy, 42 * k, "ivory", 11)
    return R
CENTRES = {"pointed": lambda x, y, R: c_round(x, y, R, pointed=True), "round": c_round, "angular": c_angular, "wheel": c_wheel, "flower": c_flower}

def f_rosettes(fb, free, mot, centre, light):
    fx0, fy0, fx1, fy1 = fb; g = 118 / max(REP, .5) ** .5; nx = max(1, int((fx1 - fx0) / g)); gx = (fx1 - fx0) / nx; ny = max(1, int((fy1 - fy0) / g)); gy = (fy1 - fy0) / ny; Rr = min(gx, gy) * .32
    for j in range(ny):
        for i in range(nx + j % 2):
            x, y = fx0 + (i + (.5 if j % 2 == 0 else 0)) * gx, fy0 + (j + .5) * gy
            if free(x, y, Rr): c = mot[(i + j) % len(mot)]; rosette(x, y, Rr, ("gold" if not light else "indigo", c), 2, 1, 8, lc(c))
def f_guls(fb, free, mot, centre, light):
    fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0; g = 170 / max(REP, .5) ** .5; nx = max(1, round(fw / g)); gx = fw / nx; ny = max(1, round(fh / (g * .8))); gy = fh / ny
    A, B = gx * .40, min(gy * .40, gx * .29); qc = pick("amber", "sky", "rose", "gold"); gul = times(oval(A, B, 2.7), lobes(1, 8, .07, ph=PI / 8))
    for j in range(ny):
        for i in range(nx):
            x, y = fx0 + (i + .5) * gx, fy0 + (j + .5) * gy
            if not free(x, y, A): continue
            paint("indigo", blob(x, y, gul), 2); paint("ivory", blob(x, y, sc(gul, .94)), 3)
            for q in ((x - 400, y - 400, x, y), (x, y, x + 400, y + 400)): paint(qc, clip(blob(x, y, sc(gul, .94)), *q), 4)
            places, cap = blockpos(x, y, B * .6, 1.88 - WMAX / CAP, 0.44)
            for ch, lx, ly in places:
                c = "indigo" if (lx >= x) == (ly < y) else "red"
                if N == 4: paint(c, glyph(ch, lx, ly, cap), 5)
                else: contour(ch, lx, ly, cap, [c, ("ivory", 2.5)], 5)
def f_boteh(fb, free, mot, centre, light):
    fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0; na = across(4); px = fw / na; q0 = min(px / 175, 1.2); rows = max(1, round(fh / (184 * q0))); py = fh / rows
    body = turn(("red", "teal", "amber", "wine", "green"))
    for r in range(rows):
        lean = 1 if r % 2 == 0 else -1
        for g in range(na // N):                                          # a row is drawn a whole word at a time, or not at all
            pos = [(fx1 - (i + .5) * px - lean * 20 * q0, fy0 + (r + .5) * py + 36 * q0, i) for i in range(g * N, (g + 1) * N)]
            if not all(free(x, y, 58 * q0) and free(x + lean * 40 * q0, y - 100 * q0, 44 * q0) for x, y, i in pos): continue
            for x, y, i in pos:
                for k, (c, q) in enumerate((("gold", 1.0), ("ivory", .94), ("indigo", .885), (body[r % 5], .83))): paint(c, drop(x, y, 54 * q * q0, lean), 2 + k)
                contour(wl(i), x, y + 2 * q0, 50 * q0 * min(LET, 1.1), ["ivory", ("indigo", 3)], 6)
def f_diamonds(fb, free, mot, centre, light):
    fx0, fy0, fx1, fy1 = fb; fw, fh = fx1 - fx0, fy1 - fy0; g = 150 / max(REP, .5) ** .5; nx = max(1, round(fw / g)); gx = fw / nx; ny = max(1, round(fh / g)); gy = fh / ny; n = 7; s = min(gx, gy) * .44 / (n + 1)
    rim = "indigo" if light else "ivory"
    for j in range(ny):
        for i in range(nx):
            x, y = fx0 + (i + .5) * gx, fy0 + (j + .5) * gy
            if not free(x, y, (n + 1.5) * s): continue
            c = mot[(i + j) % len(mot)]; stepdia(x, y, n, s, rim, 2, saw=True); stepdia(x, y, n - 2, s, "indigo" if c in LIGHT else "gold", 3, saw=True); stepdia(x, y, n - 4, s, c, 4)
            block(x, y, (n - 4) * s * .62, lc(c), 4)
def f_vines(fb, free, mot, centre, light):
    fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; hw, hh = (fx1 - fx0) / 2, (fy1 - fy0) / 2
    rows = max(1, round(hh / 225 * REP)); pal = ["red", "indigo", "teal", "green"] if light else ["rose", "ivory", "sky", "gold"]; lvs = ("green", "teal", "red") if light else ("sky", "rose", "green")
    ts = [0.2 + 0.8 * (i / max(1, N - 1)) for i in range(N)] if N > 1 else [1.0]
    for sx in (1, -1):
        for sy in (1, -1):
            for r in range(rows):
                cx, cy = cxm + sx * hw * 0.52, cym + sy * hh * (r + .5) / rows; a0 = math.atan2(cym - cy, cxm - cx); d = sx * sy * (1 if r % 2 == 0 else -1)
                for f in (1.0, .85, .7, .55):                               # the coil is made smaller until all its flowers are clear
                    RX, RY = hw * .47 * f, hh / rows * .485 * f; FR = min(28, min(RX, RY) * .27)
                    def at(t, RX=RX, RY=RY): a = a0 + d * 2 * PI * 1.55 * t; q = 1 - 0.8 * t; return cx + RX * q * math.cos(a), cy + RY * q * math.sin(a)
                    if all(free(*at(t), FR) for t in ts): break
                else: continue
                paint("gold", stroke(([(cxm, cym)] if centre else []) + [at(t) for t in np.linspace(0, 1, 170)], 6.0), 1)
                for k in range(1, 19):
                    t = k / 19.3
                    if min(abs(t - q) for q in ts) < 0.045: continue
                    (xa, ya), (xb, yb) = at(t - .01), at(t + .01); side = 1 if k % 2 else -1; x, y = at(t)
                    if free(x, y, 16): leaf(x, y, math.atan2((xb - xa) * side, -(yb - ya) * side) + PI / 2, 13.5, lvs[k % 3], 2, side)
                for i, t in enumerate(ts): c = pal[i % len(pal)]; flower(*at(t), FR, c, WORDL[i], lc(c), 3)
FIELDS = {"rosettes": f_rosettes, "guls": f_guls, "boteh": f_boteh, "diamonds": f_diamonds, "vines": f_vines}

def t_compose():
    """a carpet put together from parts (PARTS): border, ground, centre, field pattern, corners, pendants. every part keeps
    the rules: whatever carries letters carries the word whole and in order, and whatever would be cut is left out"""
    P = PARTS; gc = P["ground"]; light = gc == "cream"; band = "indigo" if gc not in ("indigo", "teal") else "red"; alt = "red" if gc != "red" else "green"; B = P["border"]
    if B == "cartouche": main, mt = cartouche_band(band, [(alt, "ivory"), ("ivory", "indigo"), ("gold", "indigo")], "gold", ("gold", alt), ("gold", "indigo")), 84
    elif B == "letters": main, mt = main_band(band, turn(["gold", "ivory", "rose", "sky"]), ("gold", "indigo"), line=(alt, 3)), 86
    elif B == "chain": main, mt = main_band(alt, ["ivory", "gold"], ("ivory", alt), capk=.4, per=N, fill=_disc(("indigo", "green")), sep=_bud, pitch=1.0), 80
    elif B == "hexagons": main, mt = main_band(band, ["ivory", "gold"], (alt, "ivory"), capk=.38, per=N, fill=_hexa((alt, "green")), pitch=1.0, sep=_sdia("gold", alt)), 92
    else: main, mt = main_band("cream", ["indigo"], (alt, "ivory"), capk=.3, fill=_bloom((alt, "indigo", "pink"))), 96
    SPEC = std(main, outer=alt, g1=(alt, "gold"), g2=(band, "ivory"), tooth=alt, ln=band, mt=mt)
    fb = fieldbox(SPEC); fx0, fy0, fx1, fy1 = fb; cxm, cym = (fx0 + fx1) / 2, (fy0 + fy1) / 2; hw, hh = (fx1 - fx0) / 2, (fy1 - fy0) / 2
    ground(fb, tone(gc, 71, fy0, fy1), round(2 * hh / 18))
    if light: lattice(fb, 40, None, "~gold", 1, la=.55)
    else: lattice(fb, 40, "gold", "blue" if gc == "indigo" else "~navy", 1, pick(6, 4, 8))
    mot = ["red", "indigo", "green", "teal"] if light else ["ivory", "gold", "sky", "rose"]; keep = []          # keep: (x, y, rx, ry) — places nothing with letters may reach into
    def free(x, y, r, pad=6):
        if x - r < fx0 + pad or x + r > fx1 - pad or y - r < fy0 + pad or y + r > fy1 - pad: return False
        return all(((x - kx) / (rx + r)) ** 2 + ((y - ky) / (ry + r)) ** 2 >= 1 for kx, ky, rx, ry in keep)
    C = P["centre"]; R = (min(hw * .74, hh * .62) if P["field"] == "none" else min(hw * .52, hh * .44)) * MOT; ry = 0.0          # a field pattern needs room round the centre
    if C != "none": ry = CENTRES[C](cxm, cym, R); keep.append((cxm, cym, R + 16, ry + 16))
    if C != "none" and P["pendant"] == "yes":
        pin = "indigo" if gc != "indigo" else "red"
        for sgn in (-1, 1):
            py = cym + sgn * (ry + 78)
            if abs(py - cym) + 70 < hh:
                paint("gold", rect(cxm - 2.5, min(py, cym), cxm + 2.5, max(py, cym)), 1)
                paint("gold", blob(cxm, py, times(oval(46, 62, 1.5), lobes(1, 8, .1))), 2); paint(pin, blob(cxm, py, times(oval(40, 56, 1.5), lobes(1, 8, .1))), 3); block(cxm, py, 18, "ivory", 3)
                keep.append((cxm, py, 50, 66))
    Q = P["corner"]
    for qx, qy in ((fx0, fy0), (fx1, fy0), (fx0, fy1), (fx1, fy1)):
        sx, sy = (1 if qx < cxm else -1), (1 if qy < cym else -1)
        if Q == "quarter": Rq = min(hw, hh) * .55; c_round(qx, qy, Rq, centre=False, quad=True, inward=qy < cym); keep.append((qx, qy, Rq + 12, Rq + 12))
        elif Q == "spandrel":
            Rs = min(hw, hh) * .62; paint(band, blob(qx, qy, poly(Rs, 4), 96, 2), 2); paint("ivory", blob(qx, qy, poly(Rs - 7, 4), 96, 2), 3)
            paint("gold", blob(qx, qy, poly(Rs * .62, 4), 96, 2), 4); paint("sky", blob(qx, qy, poly(Rs * .62 - 6, 4), 96, 2), 5)
            rosette(qx + sx * Rs * .21, qy + sy * Rs * .21, min(Rs * .17, 36), ("gold", alt), 6, 1, 8, "ivory"); keep.append((qx, qy, Rs, Rs))
        elif Q == "rosette":
            Rr = min(hw, hh) * .16; x, y = qx + sx * (Rr + 16), qy + sy * (Rr + 16); rosette(x, y, Rr, ("gold", mot[1]), 2, 2, 8, lc(mot[1])); keep.append((x, y, Rr + 4, Rr + 4))
    if P["field"] != "none": FIELDS[P["field"]](fb, free, mot, C != "none", light)
    borders(SPEC)

# ================================================================ making a carpet, and putting it in a scene
# ================================================================ the grid (1.3): carpets thought in knots, as on a weaver's chart
# A village carpet or a kilim is not drawn and then knotted: it is thought on squared paper, one colour in every square,
# and every motif is a count of squares. Its diagonals are steps, its motifs are symmetric four ways (a quarter drawn and
# turned), its letters are stepped letters. The carpets below are made that way: one grid of cells over the whole carpet,
# from the selvedge strips to the middle of the field; the borders are bands so many cells deep; the motifs are the old
# names of the Kurdish and Persian kilim sheets and the Anatolian eyes, counted in cells; the word is set in the Haim font
# read cell by cell, whole and in order. In the knotted look a cell is a whole number of knots and the grid lies on the knots.
GRIDS = []                                  # the grids of the carpet laid out last (for the chart look)
GLYPH_CELLS = {}
def glyph_cells(ch, h, rot=0.0):
    """a letter read on the grid: h cells for the height of the letters (the font's cap height), turned by rot (radians,
    as glyph() turns: its up becomes (sin rot, -cos rot)), a cell taken when its middle is inside the letter. returns (mask
    (rows, cols) of bool, column and row of its top left, counted from where glyph() puts the letter's middle)"""
    h = max(3, int(h)); rot = round(float(rot) % (2 * PI), 4); rot = 0.0 if rot in (0.0, round(2 * PI, 4)) else rot; key = (ch, h, rot)
    if key in GLYPH_CELLS: return GLYPH_CELLS[key]
    k = h / CAP; polys = [np.array(p, np.float64) for p in subpaths(ch)]; L = lift(ch); allp = np.concatenate(polys); c, s_ = math.cos(rot), math.sin(rot)
    X, Y = allp[:, 0] * k, (allp[:, 1] + L) * k; RX, RY = X * c - Y * s_, X * s_ + Y * c
    i0, i1, j0, j1 = int(np.floor(RX.min())), int(np.ceil(RX.max())), int(np.floor(RY.min())), int(np.ceil(RY.max()))
    jj, ii = np.mgrid[j0:j1, i0:i1]; qx, qy = ii + .5, jj + .5; px = (qx * c + qy * s_) / k; py = (-qx * s_ + qy * c) / k - L; m = np.zeros(px.shape, bool)
    for p in polys:                                                                  # even-odd: the font's holes stay holes
        x, y = p[:, 0], p[:, 1]; xn, yn = np.roll(x, -1), np.roll(y, -1)
        for a, b, cc, d in zip(x, y, xn, yn):
            if b == d: continue
            m ^= (py >= min(b, d)) & (py < max(b, d)) & (px < a + (cc - a) * (py - b) / (d - b))
    if not m.any(): m[m.shape[0] // 2, m.shape[1] // 2] = True                     # a letter too small to take a cell still takes one
    rows, cols = np.nonzero(m.any(1))[0], np.nonzero(m.any(0))[0]                  # trimmed to the cells it takes
    out = (m[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1], i0 + cols[0], j0 + rows[0]); GLYPH_CELLS[key] = out; return out
def _mirror4(q):
    """a motif drawn as its top left quarter (the middle row and column included), turned out into the whole"""
    rows = [r + r[:-1][::-1] for r in q]; return rows + rows[:-1][::-1]
def _mirror2(half):
    """a motif drawn as its left half (the middle column included), mirrored to the right"""
    return [r + r[:-1][::-1] for r in half]

class Grid:
    """a carpet drawn on squared paper: rows and columns of cells, one colour in each (or nothing). drawing is done in cells;
    lay() turns every run of one colour along a row into one piece, and runs that stand over each other alike into one.
    a motif or a letter drawn inside element() stays one element for the moving pattern and the volume"""
    def __init__(self, x0, y0, sx, sy, nx, ny, bg="ivory", lv=0):
        self.x0, self.y0, self.sx, self.sy, self.nx, self.ny = x0, y0, sx, sy, nx, ny
        self.c = np.full((ny, nx), bg, dtype=object); self.own = np.zeros((ny, nx), np.int32); self.lv = np.full((ny, nx), lv, np.int32)
        self.u = 1.0; self.els = [None]; self.cur = 0; self.curlv = lv; self.base = lv; self.tones = {}; self.ends = 0; self.letters = []          # letters: every letter placed, in the order placed (ch, column, row, height)
    # ---- where things are
    def xy(self, i, j): return self.x0 + (i + .5) * self.sx, self.y0 + (j + .5) * self.sy
    def element(self, kind, ci, cj, r, lv=None):
        """everything drawn until done() is one element: kind 1 = a letter, 2 = a motif; its middle is cell (ci, cj), r cells across its half"""
        cx, cy = self.xy(ci, cj); g = GRP[-1] if GRP else None
        self.els.append((kind, cx, cy, max(self.sx, self.sy) * (r + .5), g)); self.cur = len(self.els) - 1; self.curlv = self.base if lv is None else lv; return self
    def done(self): self.cur = 0; self.curlv = self.base; return self
    def at(self, lv):
        """what is drawn from now on, outside an element, lies on level lv"""
        self.base = self.curlv = lv; return self
    # ---- cells
    def put(self, ii, jj, c):
        """colour the cells at columns ii, rows jj (numbers or arrays); outside the grid is left out; None draws nothing"""
        if c is None: return
        ii, jj = np.atleast_1d(np.asarray(ii, int)), np.atleast_1d(np.asarray(jj, int)); ii, jj = np.broadcast_arrays(ii, jj)
        m = (ii >= 0) & (ii < self.nx) & (jj >= 0) & (jj < self.ny); ii, jj = ii[m], jj[m]
        self.c[jj, ii] = c; self.own[jj, ii] = self.cur; self.lv[jj, ii] = self.curlv
    def fill(self, i0, j0, i1, j1, c):
        """the cells from column i0 to i1 and row j0 to j1, the last ones left out"""
        if i1 <= i0 or j1 <= j0: return
        jj, ii = np.mgrid[j0:j1, i0:i1]; self.put(ii, jj, c)
    def _shape(self, ci, cj, r, test, c):
        if r < 0: return
        dj, di = np.mgrid[-r:r + 1, -r:r + 1]; m = test(np.abs(di), np.abs(dj)); self.put(ci + di[m], cj + dj[m], c)
    def dia(self, ci, cj, r, c, w=None, ry=None):
        """a lozenge with stepped sides, r cells from the middle to the side points, ry to the top and bottom (taller or
        flatter). w: only its outline, w cells thick; its steps join side by side, as a weaver steps a diagonal"""
        ry = r if ry is None else ry; big = r * ry; k = 2 * (w or 0) * max(r, ry)
        self._shape(ci, cj, max(r, ry), lambda a, b: (a * ry + b * r <= big) & ((a * ry + b * r > big - k) if w else True), c)
    def sq(self, ci, cj, r, c, w=None, ry=None):
        """a square (or an oblong, ry high), r cells from the middle to the side. w: only its outline"""
        ry = r if ry is None else ry
        self._shape(ci, cj, max(r, ry), lambda a, b: (a <= r) & (b <= ry) & (True if w is None else (a > r - w) | (b > ry - w)), c)
    def octo(self, ci, cj, rx, ry, cut, c, w=None):
        """an eight-sided shape with stepped corners: rx, ry to the sides, the corners cut cut cells in. w: only its outline"""
        S = rx + ry - cut
        def t(a, b):
            out = (a <= rx) & (b <= ry) & (a + b <= S)
            return out if w is None else out & ~((a <= rx - w) & (b <= ry - w) & (a + b <= S - 2 * w))
        self._shape(ci, cj, max(rx, ry), t, c)
    def cross(self, ci, cj, r, c, w=0):
        """a cross, r cells to the end of each arm, 2w + 1 cells thick"""
        self.fill(ci - r, cj - w, ci + r + 1, cj + w + 1, c); self.fill(ci - w, cj - r, ci + w + 1, cj + r + 1, c)
    def sym(self, ci, cj, pts, c):
        """cells given for one eighth, put in all eight places a square motif has them (turned and mirrored)"""
        for dx, dy in pts:
            for a, b in ((dx, dy), (dy, dx)):
                for sa in (1, -1):
                    for sb in (1, -1): self.put(ci + sa * a, cj + sb * b, c)
    def bits(self, rows, ci, cj, cmap):
        """a motif drawn as rows of characters, its middle at cell (ci, cj); cmap gives a colour for every character used"""
        h, w = len(rows), len(rows[0])
        for j, row in enumerate(rows):
            for i, ch_ in enumerate(row):
                if ch_ in cmap: self.put(ci - w // 2 + i, cj - h // 2 + j, cmap[ch_])
    # ---- letters and the word
    def letter(self, ch, ci, cj, h, c, halo=None, lv=None, rot=0.0):
        """a letter of the word, h cells high, its middle at cell (ci, cj), turned by rot; halo: a line of cells round it (OUTL wide) so it reads on any ground"""
        m, i0, j0 = glyph_cells(ch, h, rot); rr, cc = np.nonzero(m); self.letters.append((ch, ci, cj, h))
        self.element(1, ci, cj, max(m.shape) / 2, lv)
        k = int(round(OUTL)) if OUTL >= 0.25 else 0
        if halo and k:
            for dy in range(-k, k + 1):
                for dx in range(-k, k + 1):
                    if dx * dx + dy * dy <= k * k + k: self.put(ci + i0 + cc + dx, cj + j0 + rr + dy, halo)
        self.put(ci + i0 + cc, cj + j0 + rr, c); self.done(); return m.shape
    def fit_dia(self, ch, rx, ry, hmax, hmin=5):
        """the largest height (cells, up to hmax) at which letter ch, set in the middle, lies wholly inside a lozenge rx by ry"""
        for h in range(int(hmax), hmin - 1, -1):
            m, i0, j0 = glyph_cells(ch, h); rr, cc = np.nonzero(m); dx, dy = np.abs(cc + i0 + .0), np.abs(rr + j0 + .0)
            if np.all(np.maximum(np.abs(cc + i0), np.abs(cc + i0 + 1) - 1) * ry + np.abs(rr + j0) * rx <= (rx - 1) * ry): return h
        return hmin
    def wordw(self, h, gap=None, letters=None):
        letters = WORDL if letters is None else letters; gap = max(1, round(h * .14)) if gap is None else gap
        return sum(glyph_cells(ch, h)[0].shape[1] for ch in letters) + gap * (len(letters) - 1)
    def fith(self, width, hmax, hmin=5, gap=None, letters=None):
        """the largest letter height (cells) at which the word (or some of its letters) fits a width of cells"""
        h = int(hmax)
        while h > hmin and self.wordw(h, gap, letters) > width: h -= 1
        return h
    def word(self, ci, cj, h, c, halo=None, gap=None, cols=None, lv=None, letters=None):
        """the word in a row, read from the right, its middle at cell (ci, cj), every letter h cells high; cols: a colour for each letter in turn"""
        letters = WORDL if letters is None else letters; gap = max(1, round(h * .14)) if gap is None else gap; right = ci + self.wordw(h, gap, letters) // 2
        for k, ch in enumerate(letters):
            m, i0, j0 = glyph_cells(ch, h); w = m.shape[1]; lc = cols[k % len(cols)] if cols else c
            self.letter(ch, right - (w - 1) - i0, cj, h, lc, halo, lv)
            right -= w + gap
    LEGIBLE = 7                                     # below this many cells the Haim letters close up (ש becomes a block)
    def text(self, ci, cj, wmax, hmax, c, halo=None, lv=None):
        """the word as large as it goes in a box wmax by hmax cells about cell (ci, cj): one line, or, when one line would be
        smaller than legible, a block of two lines (the first half above, read from the right, the rest centred below it)"""
        h1 = self.fith(wmax, min(hmax, 40), self.LEGIBLE - 2)
        if h1 >= self.LEGIBLE or N < 4: self.word(ci, cj, h1, c, halo, lv=lv); return h1
        a, b = WORDL[:math.ceil(N / 2)], WORDL[math.ceil(N / 2):]; lead = 1.25
        h2 = min(self.fith(wmax, 40, self.LEGIBLE - 2, letters=a), int(hmax / (1 + lead)))
        if h2 <= h1: self.word(ci, cj, h1, c, halo, lv=lv); return h1
        dy = round(h2 * lead / 2); self.word(ci, cj - dy, h2, c, halo, lv=lv, letters=a); self.word(ci, cj + dy, h2, c, halo, lv=lv, letters=b); return h2
    # ---- bands, from the edge in
    def strips(self, k, t):
        """the cells of a band k cells in from the edge, t deep: (columns, rows, along, depth, run length) for the top, bottom, right and left"""
        nx, ny, e = self.nx, self.ny, self.ends; out = []          # e: the flat-woven ends come first at the top and bottom
        for v in range(t):
            u = np.arange(k, nx - k); n = nx - 2 * k
            out.append((u, np.full_like(u, e + k + v), u - k, v, n)); out.append((u, np.full_like(u, ny - 1 - e - k - v), u - k, v, n))
            w = np.arange(e + k + t, ny - e - k - t); n2 = ny - 2 * e - 2 * k - 2 * t
            out.append((np.full_like(w, nx - 1 - k - v), w, w - e - k - t, v, n2)); out.append((np.full_like(w, k + v), w, w - e - k - t, v, n2))
        return out
    def rule(self, k, t, c):
        """a plain band k cells in, t deep"""
        for ii, jj, *_ in self.strips(k, t): self.put(ii, jj, c)
        return k + t
    def guard(self, k, t, fn, mirror=True):
        """a guard band drawn in cells: fn(along, depth) gives every cell its colour (None = leave it); mirrored about the
        middle of every side, as the weaver turns the pattern there"""
        for ii, jj, u, v, n in self.strips(k, t):
            uu = np.abs(u + .5 - n / 2).astype(int) if mirror else u
            for a, b, x in zip(ii, jj, uu): self.put(a, b, fn(int(x), v))
        return k + t
    # ---- laying it
    def tone(self, c, seed):
        """the cells of colour c are dyed in batches: their tone shifts in bands down the carpet (abrash, ABR)"""
        self.tones[c] = seed; return self
    def lay(self):
        """every run of one colour, one element and one level along a row becomes a piece; runs alike in the rows under it join it"""
        GRIDS.append(self); open_ = {}
        def emit(key, j0, j1):
            i0, i1, c, o, l = key; v = rect(self.x0 + i0 * self.sx, self.y0 + j0 * self.sy, self.x0 + i1 * self.sx, self.y0 + j1 * self.sy)
            if o:
                kind, cx, cy, size, g = self.els[o]
                if g is not None: GRP.append(g)
                try: _reg(v[0], kind, cx, cy, size)
                finally:
                    if g is not None: GRP.pop()
            col = tone(c, self.tones[c], self.y0, self.y0 + self.ny * self.sy) if c in self.tones else c
            paint(col, v, int(l))
        for j in range(self.ny + 1):
            now = {}
            if j < self.ny:
                rc, ro, rl = self.c[j], self.own[j], self.lv[j]; i = 0
                while i < self.nx:
                    e = i + 1
                    while e < self.nx and rc[e] == rc[i] and ro[e] == ro[i] and rl[e] == rl[i]: e += 1
                    if rc[i] is not None and rc[i] != "none": key = (i, e, rc[i], int(ro[i]), int(rl[i])); now[key] = open_.pop(key, j)
                    i = e
            for key, j0 in open_.items(): emit(key, j0, j)
            open_ = now
        return self

# ---------------------------------------------------------------- the chart look: the carpet as the chart it was thought on
CHART = False   # True: a carpet thought on the grid is drawn as its weaver's chart instead of as a print
CHART_INK = [("blue", 1.0), ("pink", .35)]          # the one ink of a printed chart (navy), past the colourways
def _symbol(kind, x, y, s):
    """the mark of a colour in one cell of the chart, as the pattern books print them; returns pieces"""
    e = s * .14; a, b = x + e, y + e; w = s - 2 * e
    if kind == "solid": return [rect(x, y, x + s, y + s)]
    if kind == "hatch": return [(np.array([(a, b + w), (a, b + w * .62), (a + w * .62, b), (a + w, b), (a + w, b + w * .38), (a + w * .38, b + w)]), [(0, 1, 2, 3, 4, 5)], 1.0)]
    if kind == "dot": return [rect(x + s * .32, y + s * .32, x + s * .68, y + s * .68)]
    if kind == "cross": return [rect(a, y + s * .41, a + w, y + s * .59), rect(x + s * .41, b, x + s * .59, y + s * .41), rect(x + s * .41, y + s * .59, x + s * .59, b + w)]
    if kind == "half": return [(np.array([(a, b), (a + w, b + w), (a, b + w)]), [(0, 1, 2)], 1.0)]
    if kind == "ring":
        t = w * .2; return [rect(a, b, a + w, b + t), rect(a, b + w - t, a + w, b + w), rect(a, b + t, a + t, b + w - t), rect(a + w - t, b + t, a + w, b + w - t)]
    if kind == "bar": return [rect(x + s * .4, b, x + s * .6, b + w)]
    return [rect(a, b, a + w * .4, b + w * .4), rect(a + w * .6, b + w * .6, a + w, b + w)]          # "pair"
SYMBOLS = ["solid", "hatch", "dot", "cross", "half", "ring", "bar", "pair"]
def _darkness(c):
    """how dark a carpet colour prints (through the colourway): the chart gives the darkest the solid mark"""
    wt = {"blue": 1.0, "pink": .62, "aqua": .38, "yellow": .16}; return sum(wt[k] * s for k, s in _col(ROLE.get(c, c)) if not callable(s))
def draw_chart():
    """the carpet laid out last, redrawn as its chart: the grid's lines (every tenth heavier, counted from the middle, so a
    weaver can count), a mark in every cell for its colour, the paper colour left empty; under the carpet the key, without
    words (only the word's letters are ever used): every mark beside a swatch of the colour it stands for"""
    global LV
    if not GRIDS: return False
    count = {}
    for g in GRIDS:
        for c in g.c.ravel():
            if c is not None and c != "none" and ROLE.get(c, c) != "ivory": count[c] = count.get(c, 0) + 1
    order = sorted(count, key=lambda c: (-_darkness(c), -count[c])); sym = {c: SYMBOLS[i % len(SYMBOLS)] for i, c in enumerate(order)}
    LV = {}; REG.clear(); GRP.clear(); CTX.clear(); line = [(k, s * .55) for k, s in CHART_INK]
    for g in GRIDS:
        s = min(g.sx, g.sy); lw = max(.6, s * .1)
        for j in range(g.ny):                                                  # the solid marks, a run of them one piece
            i = 0
            while i < g.nx:
                c = g.c[j, i]; e = i + 1
                while e < g.nx and g.c[j, e] == c: e += 1
                if c in sym:
                    if sym[c] == "solid": paint(CHART_INK, rect(g.x0 + i * g.sx, g.y0 + j * g.sy, g.x0 + e * g.sx, g.y0 + (j + 1) * g.sy), 1)
                    else:
                        for q in range(i, e):
                            for pc in _symbol(sym[c], g.x0 + q * g.sx, g.y0 + j * g.sy, s): paint(CHART_INK, pc, 1)
                i = e
        ci, cj = g.nx // 2, g.ny // 2
        for i in range(g.nx + 1):
            t = lw * (2.6 if (i - ci) % 10 == 0 else 1.0); x = g.x0 + i * g.sx; paint(line, rect(x - t / 2, g.y0, x + t / 2, g.y0 + g.ny * g.sy), 2)
        for j in range(g.ny + 1):
            t = lw * (2.6 if (j - cj) % 10 == 0 else 1.0); y = g.y0 + j * g.sy; paint(line, rect(g.x0, y - t / 2, g.x0 + g.nx * g.sx, y + t / 2), 2)
    keys = order + ["ivory"]; s = min(GRIDS[0].sx * 2.2, max(8.0, (H - Y1) * .42)); step = s * 2.9; x = W / 2 + len(keys) * step / 2 - step * .2; y = Y1 + ((H - Y1) - s) / 2
    for c in keys:                                                                # the key, read from the right: the mark, then the colour
        x -= step; bx = x + s * 1.25
        for k in (0, 1):
            for r_ in ((bx, y, bx + s, y + lw), (bx, y + s - lw, bx + s, y + s), (bx, y, bx + lw, y + s), (bx + s - lw, y, bx + s, y + s)): paint(line, rect(*r_), 2)
            bx = x
        if c in sym:
            for pc in _symbol(sym[c], x + s * 1.25, y, s): paint(CHART_INK, pc, 1)
        paint(c, rect(x + lw, y + lw, x + s - lw, y + s - lw), 1)
    return True

def grid_carpet(across=151):
    """the carpet's own grid over the whole carpet: about `across` cells from side to side (DENS finer or coarser). a cell
    is a whole number of knots of a carpet knotted 320 across (or of the knots asked for, in the knotted look), and the grid
    lies on the knots, so the knotted look ties every cell exactly. the carpet's edges become the grid's"""
    global X0, X1, Y0, Y1
    kn = KNOTS or 320; kx = W / kn; ky = H / round(kn * H / W); m = max(1, round((X1 - X0) / max(40, across * DENS) / kx))
    i0, i1 = math.ceil(X0 / kx - 1e-9), math.floor(X1 / kx + 1e-9); j0, j1 = math.ceil(Y0 / ky - 1e-9), math.floor(Y1 / ky + 1e-9)
    nx, ny = (i1 - i0) // m, (j1 - j0) // m; gx, gy = (i0 + ((i1 - i0) - nx * m) // 2) * kx, (j0 + ((j1 - j0) - ny * m) // 2) * ky
    X0, X1, Y0, Y1 = gx, gx + nx * m * kx, gy, gy + ny * m * ky
    g = Grid(gx, gy, m * kx, m * ky, nx, ny); g.u = nx / 101.0; return g          # u: cells of this grid per cell of the grid of 101 the designs are counted on

# ---------------------------------------------------------------- the motifs, made of the word
# A symbol in these carpets is never a drawing: it is the word, set in a figure. The old names of the kilim sheets and the
# Anatolian eyes are kept for the figures that carry their idea: the petal flower is the word turned out from a heart, the
# eye the same on the diagonal, the chain the word turned in to a ring, the wheel the word spinning round, the star the word
# twice, the lamp the word hung as a column, the four flowers the word as a block. Every motif is the whole word, in order:
# round from the right, starting at the top; a column from the top; a block row by row from the right.
def _cells_of(ch, h, rot, x, y):
    m, i0, j0 = glyph_cells(ch, h, rot); rr, cc = np.nonzero(m); return set(zip((cc + i0 + x).tolist(), (rr + j0 + y).tolist()))
def _apart(sets):
    """no two letters touch, a cell of space kept between them"""
    seen = set()
    for st in sets:
        grown = {(x + dx, y + dy) for x, y in st for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        if grown & seen: return False
        seen |= st
    return True
LM_CACHE = {}
def _lm_layout(kind, h):
    """where the letters of a motif stand, for letters h cells high: [(ch, dx, dy, rot)] and how far it reaches (cells from the middle)"""
    key = (kind, h, WORDL)
    if key in LM_CACHE: return LM_CACHE[key]
    out = []
    def ring(th0, mode, d0):
        d = d0
        while d < 6 * h:
            pl = []
            for k, ch in enumerate(WORDL):
                th = th0 - k * 2 * PI / N; rot = th + (PI / 2 if mode == "out" else -PI / 2 if mode == "in" else PI)
                pl.append((ch, round(d * math.cos(th)), round(d * math.sin(th)), rot))
            if _apart([_cells_of(ch, h, rot, x, y) for ch, x, y, rot in pl]): return pl, d
            d += .5
        return pl, d
    if kind in ("rose", "xrose", "inrose", "wheel"):
        th0 = -PI / 2 - (PI / N if kind == "xrose" else 0.0); out, _ = ring(th0, {"rose": "out", "xrose": "out", "inrose": "in", "wheel": "tan"}[kind], h * .5)
    elif kind == "star":                                           # the word twice: turned out from the heart, and again outside it between those letters
        a, d = ring(-PI / 2, "out", h * .5); out = list(a); d2 = d + h * .6
        while True:
            b = [(ch, round(d2 * math.cos(-PI / 2 - PI / N - k * 2 * PI / N)), round(d2 * math.sin(-PI / 2 - PI / N - k * 2 * PI / N)), -PI / 2 - PI / N - k * 2 * PI / N + PI / 2) for k, ch in enumerate(WORDL)]
            if _apart([_cells_of(ch, h, r_, x, y) for ch, x, y, r_ in out + b]): out += b; break
            d2 += .5
    elif kind == "column":
        hs = [glyph_cells(ch, h)[0].shape[0] for ch in WORDL]; tot = sum(hs) + (N - 1); y = -tot / 2
        for ch, hh in zip(WORDL, hs):
            m, i0, j0 = glyph_cells(ch, h); out.append((ch, 0, round(y - j0), 0.0)); y += hh + 1
    else:                                                          # block: rows of the squarest block, each read from the right, a short last row in the middle
        cols = math.ceil(math.sqrt(N)); rows = math.ceil(N / cols); ws = {ch: glyph_cells(ch, h)[0].shape[1] for ch in WORDL}; py = h + 2
        for r_ in range(rows):
            part = WORDL[r_ * cols:(r_ + 1) * cols]; tot = sum(ws[c] for c in part) + 2 * (len(part) - 1); x = tot / 2
            for ch in part:
                m, i0, j0 = glyph_cells(ch, h); out.append((ch, round(x - ws[ch] - i0), round((r_ - (rows - 1) / 2) * py), 0.0)); x -= ws[ch] + 2
    reach = max(max(abs(x), abs(y)) for ch, dx, dy, rot in out for x, y in _cells_of(ch, h, rot, dx, dy))
    LM_CACHE[key] = (out, reach); return LM_CACHE[key]
LMOTIFS = [("gol", "گل پرگ", "פרח", "rose"), ("goz", "göz", "עין", "xrose"), ("zanjir", "زنجیرگ", "שרשרת", "inrose"), ("charkh", "چرخ چاه", "גלגל", "wheel"),
           ("yildiz", "yıldız", "כוכב", "star"), ("qandil", "قندیل", "מנורה", "column"), ("chahar", "چهار گلگ", "ארבעה פרחים", "block")]
LMOTIF = {m[0]: m[3] for m in LMOTIFS}
def motif_h(name, r, hmax=16):
    """the tallest letters (cells) with which motif `name` stays inside r cells of its middle"""
    kind = LMOTIF.get(name, name)
    for h in range(hmax, 4, -1):
        if _lm_layout(kind, h)[1] <= r: return h
    return 5
def _grow(cells, d):
    """cells grown by d in every direction (a round brush)"""
    out = set(cells)
    for x, y in cells:
        for dx in range(-d, d + 1):
            for dy in range(-d, d + 1):
                if dx * dx + dy * dy <= d * d + d: out.add((x + dx, y + dy))
    return out
def _filled(cells):
    """cells with every hole closed (what the outside cannot reach)"""
    xs = [x for x, y in cells]; ys = [y for x, y in cells]; x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    seen = {(x0, y0)}; todo = [(x0, y0)]
    while todo:
        x, y = todo.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and q not in seen and q not in cells: seen.add(q); todo.append(q)
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) not in seen}
def motif(g, name, ci, cj, r, a, fill=None, rim=None, lv=None, h=None):
    """a motif made of the word, as large as it goes inside r cells of cell (ci, cj). with fill: a calligram — the letters'
    own silhouette (grown, its holes closed) filled with one colour, a rim round it, the letters cut out of it in colour a —
    so the figure is one mass whose outline is the letters'. its letters turn about its middle in the moving pattern"""
    kind = LMOTIF.get(name, name); grow = (2 if r >= 16 else 1) if fill else 0; rr = r - grow - (1 if rim else 0)          # a small figure keeps its room for the letters
    h = h or motif_h(name, rr); places, reach = _lm_layout(kind, h); cx, cy = g.xy(ci, cj); lv = LV_MOTIF if lv is None else lv
    if fill:
        lt = set()
        for ch, dx, dy, rot in places: lt |= _cells_of(ch, h, rot, dx, dy)
        body = _filled(_grow(lt, grow)); g.element(2, ci, cj, reach + grow, lv - 1)
        if rim:
            ring_ = _grow(body, 1) - body; g.put([ci + x for x, y in ring_], [cj + y for x, y in ring_], rim)
        g.put([ci + x for x, y in body], [cj + y for x, y in body], fill); g.done()
    GRP.append((cx, cy, (reach + grow) * max(g.sx, g.sy), 1.0))
    try:
        for ch, dx, dy, rot in places: g.letter(ch, ci + dx, cj + dy, h, a, None, lv, rot)
    finally: GRP.pop()
    return h
TONE = {"red": "wine", "wine": "red", "indigo": "navy", "navy": "indigo", "ivory": "cream", "cream": "gold", "gold": "amber", "amber": "gold", "green": "olive",
        "olive": "green", "sky": "pale", "pale": "sky", "teal": "green", "rose": "pink", "blue": "navy", "plum": "wine"}
def damask(g, i0, j0, i1, j1, ground, h=7, lv=1):
    """a ground woven with the small word, tone on tone: rows of whole words read from the right, every other row shifted
    half a word, so the ground is the word all over, as the grounds of the other carpets are"""
    g.fill(i0, j0, i1, j1, ground); c = TONE.get(ROLE.get(ground, ground), "cream"); gap = max(2, h // 2); ww = g.wordw(h); pitch = h + max(2, h // 2) + 1
    rows = max(1, (j1 - j0) // pitch); oy = j0 + ((j1 - j0) - rows * pitch) // 2 + pitch // 2; GLY = [glyph_cells(ch, h) for ch in WORDL]
    for r_ in range(rows):
        shift = (ww + gap) // 2 if r_ % 2 else 0; n = ((i1 - i0) - shift + gap) // (ww + gap)
        if n < 1: continue
        left = i0 + ((i1 - i0) - shift - n * (ww + gap) + gap) // 2 + shift
        for w_ in range(n): g.word(left + w_ * (ww + gap) + ww // 2, oy + r_ * pitch, h, c, lv=lv)
def grid_cartouches(g, k, t, ground, cart, c, rim=None):
    """the inscription border of the court carpets, on the grid: the word whole in every cartouche (a stepped oblong), the
    cartouches spread evenly along the top and bottom, and down the sides standing up, the word read from the top"""
    g.rule(k, t, ground); e = g.ends; h = max(5, round(t * .5)); gap = max(1, round(h * .14)); ww = g.wordw(h); pad = max(2, h // 3)
    for cj in (e + k + t // 2, g.ny - 1 - e - k - t // 2):
        span = g.nx - 2 * (k + t); cw = ww + 2 * pad + 2; n = max(1, (span + 2) // (cw + 2)); free = span - n * cw
        for w_ in range(n):
            ci = round(k + t + free * (w_ + .5) / n + w_ * cw + cw / 2); g.at(BL + LV_FRAME); ry = t // 2 - 1
            if rim: g.octo(ci, cj, cw // 2 + 1, ry + 1, ry + 1, rim)
            g.octo(ci, cj, cw // 2, ry, ry, cart); g.at(0); g.word(ci, cj, h, c, lv=BL + LV_LETTER)
    hs = [glyph_cells(ch, h)[0].shape[0] for ch in WORDL]; wh = sum(hs) + gap * (N - 1); span = g.ny - 2 * (e + k + t); chh = wh + 2 * pad + 2; n = max(1, (span + 2) // (chh + 2)); free = span - n * chh
    for ci in (k + t // 2, g.nx - 1 - k - t // 2):
        for w_ in range(n):
            y0 = e + k + t + free * (w_ + .5) / n + w_ * chh; cy = round(y0 + chh / 2); rx = t // 2 - 1; g.at(BL + LV_FRAME)
            if rim: g.octo(ci, cy, rx + 1, chh // 2 + 1, rx + 1, rim)
            g.octo(ci, cy, rx, chh // 2, rx, cart); g.at(0); y = y0 + pad + 1
            for ch, hh in zip(WORDL, hs):
                m, i0, j0 = glyph_cells(ch, h); g.letter(ch, ci - (m.shape[1] // 2 + i0), round(y - j0), h, c, None, BL + LV_LETTER); y += hh + gap
def word_band(g, k, t, c, ground=None, h=None):
    """a border band that is the word all the way round: whole words along the top and bottom, read from the right, and
    down the sides as columns read from the top"""
    if ground: g.rule(k, t, ground)
    h = h or max(5, t - 2); e = g.ends; gap = max(1, round(h * .14)); ww = g.wordw(h); sp = max(2, h // 2)
    for cj in (e + k + t // 2, g.ny - 1 - e - k - t // 2):
        span = g.nx - 2 * (k + t); n = max(1, (span + sp) // (ww + sp)); free = span - n * ww; x0 = k + t
        for w_ in range(n): g.word(round(x0 + free * (w_ + .5) / n + w_ * ww + ww / 2), cj, h, c, lv=BL + LV_LETTER)
    hs = [glyph_cells(ch, h)[0].shape[0] for ch in WORDL]; wh = sum(hs) + gap * (N - 1); span = g.ny - 2 * (e + k + t); n = max(1, (span + sp) // (wh + sp)); free = span - n * wh
    for ci in (k + t // 2, g.nx - 1 - k - t // 2):
        for w_ in range(n):
            y = e + k + t + free * (w_ + .5) / n + w_ * wh
            for ch, hh in zip(WORDL, hs):
                m, i0, j0 = glyph_cells(ch, h); g.letter(ch, ci - (m.shape[1] // 2 + i0), round(y - j0), h, c, None, BL + LV_LETTER); y += hh + gap

# ---------------------------------------------------------------- the grid carpets
LV_FRAME, LV_MOTIF, LV_LETTER = 3, 6, 9          # the levels of a grid carpet: frames and medallions, motifs, letters (so its volume steps as the other carpets' do)
def word_rows():
    """how one word is set in compartments: one row when it is short, two (the second centred, as in a block) when long"""
    return [N] if N <= 5 else [math.ceil(N / 2), N - math.ceil(N / 2)]
def _ends(g, cols):
    """the flat-woven strips at the two ends, between the fringe and the pile: stripes across, so many rows each"""
    j = 0
    for c, t in cols:
        t = max(1, round(t * g.u)); g.fill(0, j, g.nx, j + t, c); g.fill(0, g.ny - j - t, g.nx, g.ny - j, c); j += t
    g.ends = j; return j
def _gborders(g, spec):
    """the borders of a grid carpet, from the outside in: ("rule", cells, colour) or ("guard", cells, fn(along, depth)) or
    ("main", cells, fn(g, k, t)); GUARDS 1 drops the guards, 0 keeps the main border alone between two rules. returns how
    many cells in from the sides the field starts"""
    if GUARDS == 1: spec = [b for b in spec if b[0] != "guard"]
    elif GUARDS == 0: spec = [spec[0]] + [b for b in spec if b[0] == "main"] + [spec[-1]]
    k = 0; g.at(BL)
    for kind, t, what in spec:
        t = max(1, round(t * BORD * g.u)) if kind != "rule" else max(1, round(t * g.u))
        if kind == "rule": g.rule(k, t, what)
        elif kind == "guard":          # a guard is the small word all the way round, in the colour its old pattern had
            pal = [c for c in dict.fromkeys(what(a, b) for a in range(12) for b in range(4)) if c and c != "ivory"] or ["indigo"]
            t = max(t, 7); word_band(g, k, t, pal[0], None, h=max(5, t - 2))
        else: what(g, k, t)
        k += t
    g.at(0); return k
def _fringe(lv=BL, fr=("navy", 0.8)):
    """the fringe of the flat print: every strand is the word, read down (a knotted carpet gets threads instead)"""
    if FRINGE < 4 or KNOTS: return
    pitch = FRINGE * 12.4 / 49 * 4 / N; cap = pitch * 10.5 / 12.4
    for top in (True, False):
        x = X1 - 6
        while x > X0 + 4:
            for k, ch in enumerate(WORDL): paint(fr[0], glyph(ch, x, (Y0 - FRINGE if top else Y1 + 9 * FRINGE / 49) + k * pitch, cap), lv + 1, fr[1])
            x -= cap * 1.2
def _field(g, k):
    """the field's cells: first and last column and row (the last left out), and FIELD noted for the moving pattern"""
    global FIELD
    i0, j0, i1, j1 = k, g.ends + k, g.nx - k, g.ny - g.ends - k
    FIELD = (g.x0 + i0 * g.sx, g.y0 + j0 * g.sy, g.x0 + i1 * g.sx, g.y0 + j1 * g.sy); return i0, j0, i1, j1
def dots(c, every=2, row=None):
    """a guard of dots: one cell in every `every`, on the middle row of the band"""
    return lambda u, v: c if u % every == 0 and (row is None or v == row) else None
def checks(a, b): return lambda u, v: a if (u + v) % 2 == 0 else b
def running(rows, cmap):
    """a running motif for a border, drawn as rows of characters and repeated along the band"""
    return lambda u, v: cmap.get(rows[v % len(rows)][u % len(rows[0])])

def word_run(g, i0, i1, cj, h, c, lv=None):
    """as many whole words as fit between columns i0 and i1, read from the right, spread evenly, their middle on row cj"""
    ww = g.wordw(h); sp = max(2, h // 2); span = i1 - i0; n = max(1, (span + sp) // (ww + sp)); free = span - n * ww
    for w_ in range(n): g.word(round(i0 + free * (w_ + .5) / n + w_ * ww + ww / 2), cj, h, c, lv=LV_LETTER if lv is None else lv)

def t_sampler():
    """the weaver's sheet of motifs, every motif made of the word: compartments like tiles, each its own ground and its own
    figure of the word — the flower, the eye, the chain, the wheel, the star, the lamp, the four flowers — a calligram whose
    outline is the letters' own, the letters cut out of it; a border of cartouches with the word whole in each"""
    g = grid_carpet(); u = g.u; _ends(g, [("indigo", 1), ("ivory", 1), ("red", 1)])
    k = _gborders(g, [("rule", 1, "indigo"), ("guard", 2, dots("red", 2, 1)), ("rule", 1, "indigo"),
                      ("main", 8, lambda g, k, t: grid_cartouches(g, k, t, "red", "ivory", "indigo", "gold")), ("rule", 1, "indigo"),
                      ("guard", 2, checks("indigo", "ivory")), ("rule", 1, "red")])
    i0, j0, i1, j1 = _field(g, k); fw, fh = i1 - i0, j1 - j0; g.fill(i0, j0, i1, j1, "indigo")
    want = 2 * round(15 * MOT) + 4; cols = max(1, round(fw / want * REP ** .5)); cw = fw // cols; rows = max(1, round(fh / cw)); ch_ = fh // rows
    pal = turn([("ivory", "red", "indigo"), ("indigo", "gold", "ivory"), ("red", "ivory", "indigo"), ("gold", "green", "indigo"), ("sky", "indigo", "ivory"),
                ("green", "ivory", "gold"), ("wine", "gold", "ivory")])
    kinds = [m[0] for m in LMOTIFS]
    if SEED: RNG.shuffle(kinds)
    for row in range(rows):
        for q in range(cols):
            ii = i0 + (fw - cols * cw) // 2 + (cols - 1 - q) * cw; jt = j0 + (fh - rows * ch_) // 2 + row * ch_; n_ = row * cols + q
            gc, fc, rc = pal[(row * 2 + q) % len(pal)]; g.at(LV_FRAME - 1); g.fill(ii + 1, jt + 1, ii + cw - 1, jt + ch_ - 1, gc); g.at(0)
            r_ = min(cw, ch_) // 2 - 2; ks = [x for x in kinds if r_ >= 18 or x != "yildiz"]          # the star is the word twice: only where there is room for it
            motif(g, ks[n_ % len(ks)], ii + cw // 2, jt + ch_ // 2, r_, gc, fill=fc, rim=rc)          # the letters cut out to the ground
    g.lay(); _fringe()

def t_caucasus():
    """the village carpet of the Caucasus as the books draw its parts: flat-woven ends, a guard, a main border that is the
    word all the way round, three hooked medallions standing in the field with the whole word in each, and the field
    between them woven with the small word, tone on tone"""
    g = grid_carpet(); u = g.u; _ends(g, [("red", 1), ("ivory", 1), ("indigo", 2)])
    k = _gborders(g, [("rule", 1, "indigo"), ("guard", 2, dots("indigo", 2, 0)), ("rule", 1, "indigo"),
                      ("main", 8, lambda g, k, t: grid_cartouches(g, k, t, "ivory", "red", "ivory", "indigo")), ("rule", 1, "indigo"),
                      ("guard", 2, dots("red", 2, 1)), ("rule", 1, "indigo")])
    i0, j0, i1, j1 = _field(g, k); fw, fh = i1 - i0, j1 - j0; field = pick("red", "ivory", "indigo"); damask(g, i0, j0, i1, j1, field, round(7 * u ** .5))
    rim, inner, panel = ("indigo", "ivory", "indigo") if field != "indigo" else ("ivory", "red", "ivory")
    nm = 3; ph = fh // nm; cx = i0 + fw // 2
    rx = max(9, min(fw // 2 - 8, round(fw * .4 * MOT))); ry = max(7, min(ph // 2 - 3, round(ph * .4 * MOT))); cut = min(rx, ry) * 2 // 3
    for m_ in range(nm):
        cy = j0 + ph * m_ + ph // 2; g.element(2, cx, cy, rx, LV_FRAME)
        b_ = max(1, round(u)); g.octo(cx, cy, rx, ry, cut, rim); g.octo(cx, cy, rx - 2 * b_, ry - 2 * b_, cut - b_, inner); g.octo(cx, cy, rx - 3 * b_, ry - 3 * b_, max(1, cut - 2 * b_), "gold", b_)
        g.octo(cx, cy, rx - 4 * b_, ry - 4 * b_, max(1, cut - 3 * b_), panel); g.done()
        g.text(cx, cy, 2 * (rx - 4 * b_) - max(1, cut - 3 * b_) - 2, min(2 * (ry - 4 * b_) - 2, round(18 * LET * u)), "ivory" if panel != "ivory" else "red", lv=LV_LETTER)
    g.tone(field, 21); g.lay(); _fringe()

def t_balkan():
    """the kilim of the Balkans, as its chart prints it: a stepped crenellated border; down the middle a column of framed
    panels, one letter of the word in each, so the column reads the word from the top; at both sides columns of hooked
    figures of the word (the flower, the eye, the wheel, the chain, the star), the field woven with the small word"""
    g = grid_carpet(); u = g.u; _ends(g, [("indigo", 1), ("ivory", 1)])
    CREN = ["XX..", "XXXX", "XXXX"]
    k = _gborders(g, [("rule", 1, "indigo"), ("main", 5, lambda g, k, t: word_band(g, k, max(7, t), "indigo", "ivory", h=max(5, max(7, t) - 2))), ("rule", 1, "ivory"),
                      ("guard", 2, checks("red", "ivory")), ("rule", 1, "indigo")])
    i0, j0, i1, j1 = _field(g, k); fw, fh = i1 - i0, j1 - j0; damask(g, i0, j0, i1, j1, "ivory", round(7 * u ** .5))
    pw = max(15, round(fw * .3)); px0 = i0 + (fw - pw) // 2; ph = fh // N
    pal = turn([("sky", "red"), ("cream", "indigo"), ("sky", "indigo"), ("pale", "red")])
    for q in range(N):
        jt = j0 + q * ph + (fh - N * ph) // 2; gc, lc = pal[q % len(pal)]
        b_ = max(1, round(u)); g.at(LV_FRAME); g.sq(px0 + pw // 2, jt + ph // 2, pw // 2 - 1, "indigo", b_, ry=ph // 2 - 2); g.fill(px0 + 1 + 2 * b_, jt + 2 + 2 * b_, px0 + pw - 1 - 2 * b_, jt + ph - 2 - 2 * b_, gc); g.at(0)
        h = max(5, min(ph - 8 * b_, round(pw * .55), round(16 * LET * u))); g.letter(wl(q), px0 + pw // 2, jt + ph // 2, h, lc, "ivory", lv=LV_LETTER)
    sw = px0 - i0; r = max(8, min(sw // 2 - 1, round(16 * u ** .5 * MOT))); rows = max(2, round(fh / (2 * r + 2))); rh = fh / rows
    kinds = turn([("gol", "red", "indigo"), ("goz", "indigo", "red"), ("charkh", "red", "gold"), ("zanjir", "indigo", "sky"), ("yildiz", "red", "indigo")])
    for row in range(rows):
        cj = round(j0 + (row + .5) * rh)
        for side, ci in ((0, i0 + sw // 2), (1, i1 - 1 - sw // 2)):
            nm, fc, rc = kinds[(row + side) % len(kinds)]; motif(g, nm, ci, cj, min(r, round(rh / 2) - 1), "ivory", fill=fc, rim=rc)
    g.lay(); _fringe()

def t_moroccan():
    """the rug of Morocco, as its chart prints it: lozenges in rows, a letter in each so the rows read the word, every
    lozenge ringed by chevrons of colour that run into its neighbours'; a band across the middle where the word stands large
    between two great chevrons; dark bands at the ends that carry the word"""
    g = grid_carpet(); u = g.u; _ends(g, [("wine", 1), ("amber", 1)])
    k = _gborders(g, [("rule", 1, "wine"), ("guard", 3, running([".X.", "XXX", ".X."], {"X": "red"})), ("rule", 1, "wine"),
                      ("guard", 2, checks("amber", "ivory")), ("rule", 1, "wine")])
    i0, j0, i1, j1 = _field(g, k); fw, fh = i1 - i0, j1 - j0
    eb = max(round(9 * u), round(fh * .08)); g.fill(i0, j0, i1, j0 + eb, "wine"); g.fill(i0, j1 - eb, i1, j1, "wine")
    for jy in (j0 + eb // 2, j1 - 1 - eb // 2): word_run(g, i0 + 2, i1 - 2, jy, eb - 3, "ivory")
    mb = max(round(13 * u), min(round(fh * .2), round(fw * .27))); mj0 = j0 + (fh - mb) // 2          # the middle band: never so tall that its chevrons leave the word no room
    lay = word_rows(); cols = max(lay); cw = fw // cols
    stripes = turn(["red", "amber", "ivory", "gold", "red", "wine"]); t_ = max(1, round(cw / 11))
    k_ = 0
    for top in (True, False):
        y0_, y1_ = (j0 + eb, mj0) if top else (mj0 + mb, j1 - eb); per = max(1, round((y1_ - y0_) / (cw * 1.9 / REP) / len(lay)))
        rows = per * len(lay); rh = (y1_ - y0_) // rows; cen = []
        for row in range(rows):
            n = lay[row % len(lay)]; ox = i0 + (fw - n * cw) // 2
            for q in range(n): cen.append((ox + (n - 1 - q) * cw + cw // 2, y0_ + row * rh + rh // 2))
        jj, ii = np.mgrid[y0_:y1_, i0:i1]; d = np.full(ii.shape, 1e9)
        for cx, cy in cen: d = np.minimum(d, np.abs(ii - cx) * (rh / cw) + np.abs(jj - cy))          # chevrons: rings round the nearest lozenge
        band = (d // (t_ * rh / cw)).astype(int)
        for s_ in range(len(stripes)): m = band % len(stripes) == s_; g.put(ii[m], jj[m], stripes[s_])
        rx, ry = max(4, cw // 2 - 1), max(5, rh // 2 - 1)
        for cx, cy in cen:
            g.element(2, cx, cy, ry, LV_FRAME); g.dia(cx, cy, rx, "wine", ry=ry); g.dia(cx, cy, rx - 2, "ivory", ry=ry - 2); g.done()
            ch = wl(k_); h = g.fit_dia(ch, rx - 2, ry - 2, round(min(ry, 16 * u) * LET)); g.letter(ch, cx, cy, h, "red", None, lv=LV_LETTER); k_ += 1
    g.fill(i0, mj0, i1, mj0 + mb, "ivory"); g.at(LV_FRAME)
    g.at(0); g.text(i0 + fw // 2, mj0 + mb // 2, fw - 8, min(mb - 4, round(22 * LET * u)), "wine", halo="gold", lv=LV_LETTER)
    g.lay(); _fringe()

# ================================================================ ten more carpets (1.4): every shape made of letters
# Nothing in these is drawn that is not a letter, a plain ground or a rule. A line is the word set along it (wcurve, wpoly), a
# star or a flower is the word turned out from a heart (rose), a filled figure is rows of the word in its colour (wfill).
def plain_spec(main, mt=80, ln="indigo", g1=("red", "gold"), g2=("indigo", "ivory")):
    """a run of borders with nothing drawn in it: rules, guards of the small word, the wide border"""
    return [("line", 4, ln), ("micro", 17, g1[0], g1[1]), ("line", 3, ln), ("main", mt, main), ("line", 3, ln), ("micro", 17, g2[0], g2[1]), ("line", 3, ln)]
def rose_band(ground, cols, capk=0.44):
    """a wide border of stars: the word turned out from a heart, one after another all the way round, in turn of colours"""
    def draw(x0, y0, x1, y1, t, lv):
        frame(ground, x0, y0, x1, y1, t, lv); cells, corners = sides(x0, y0, x1, y1, t, t * 1.02)
        for x, y, w, h, i in cells: rose(x + w / 2, y + h / 2, min(w, h) * capk, cols[i % len(cols)], lv + 2)
        for x, y, w, h in corners: rose(x + w / 2, y + h / 2, t * capk, cols[0], lv + 2)
    return draw
def _fb(spec):
    fb = fieldbox(spec); fx0, fy0, fx1, fy1 = fb; return fb, fx0, fy0, fx1, fy1, (fx0 + fx1) / 2, (fy0 + fy1) / 2, fx1 - fx0, fy1 - fy0
def _about(pts, cx, cy, k): return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in pts]

def t_gabbeh():
    """the nomad's gabbeh: an open field of one deep colour, dyed in batches, and a few things thrown on it as the weaver
    felt. here each is the word: lozenges drawn by the word along their sides, the word as a block inside, and small stars
    that are the word turned out from a heart. a border of the word, nothing more"""
    fc = pick("red", "amber", "indigo", "green", "wine"); hi = lc(fc)
    SPEC = [("line", 5, "indigo"), ("main", 64, main_band("ivory", ["indigo", "red"], ("gold", "indigo"), capk=.6, pitch=.95)), ("line", 4, "indigo"), ("micro", 15, "gold", "indigo"), ("line", 3, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(fc, 41, fy0, fy1), round(fh / 24))
    n = max(1, round(3 * REP)); R = min(fw * .21, fh / n * .3) * min(MOT, 1.15); cols = [c for c in turn(["gold", "ivory", "sky", "rose"]) if c != fc]
    for k in range(n):
        cy = fy0 + fh * (k + .5) / n
        with group(cxm, cy, R * 1.3):
            wpoly([(cxm, cy - R * 1.3), (cxm + R, cy), (cxm, cy + R * 1.3), (cxm - R, cy)], R * .21 * LET, cols[k % len(cols)], 2); block(cxm, cy, R * .3 * LET, hi, 3)
    r = fw * .075 * MOT; k_ = 0
    for j in range(n + 1):
        for sx in (-1, 1):
            jx, jy = (float(RNG.normal(0, 14)), float(RNG.normal(0, 18))) if SEED else (0.0, 0.0)
            rose(cxm + sx * fw * .34 + jx, min(max(fy0 + fh * j / n + jy, fy0 + r + 10), fy1 - r - 10), r, cols[(k_ + 1) % len(cols)], 2); k_ += 1
    borders(SPEC)

def t_herati():
    """the Herati carpet (mahi, the fish): a net of lozenges all over, without end. every lozenge is drawn by the word along
    its four sides and holds a star of the word; where four lozenges meet, a small star, and round it four fish: the word
    bent in a bow"""
    SPEC = plain_spec(cartouche_band("red", [("indigo", "gold"), ("ivory", "red")], "gold", ("gold", "indigo"), ("gold", "red")), 84)
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("indigo", 51, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "blue", 1)
    nx_ = max(2, round(3 * REP)); cw = fw / nx_; ny_ = max(2, round(fh / (cw * 1.3))); chh = fh / ny_; cs = turn(["ivory", "gold", "rose", "sky"])
    for j in range(ny_):
        for i in range(nx_):
            cx, cy = fx0 + (i + .5) * cw, fy0 + (j + .5) * chh
            with group(cx, cy, cw * .45):
                wpoly([(cx, cy - chh * .44), (cx + cw * .44, cy), (cx, cy + chh * .44), (cx - cw * .44, cy)], cw * .1 * LET, cs[(i + j) % 2], 2)
                rose(cx, cy, cw * .17 * min(MOT, 1.2), cs[(i + j) % 2 + 2], 3)
    for j in range(1, ny_):
        for i in range(1, nx_):
            x, y = fx0 + i * cw, fy0 + j * chh
            with group(x, y, cw * .22):
                rose(x, y, cw * .085 * min(MOT, 1.2), "gold", 3)
                for a in (45, 135, 225, 315): wcurve(arc(x, y, cw * .185, a - 36, a + 36), cw * .075 * LET, cs[2 + (i + j) % 2], 2, nw=1)
    borders(SPEC)

def t_pazyryk():
    """the oldest carpet there is, from the frozen tomb at Pazyryk: border inside border, each a procession round a small
    field. here the processions are stars of the word, then the word itself marching, then stars again; and in the field,
    squares, a star of the word in each"""
    SPEC = [("line", 4, "indigo"), ("main", 70, rose_band("red", ["gold", "ivory"])), ("line", 3, "gold"), ("micro", 17, "indigo", "gold"), ("line", 3, "gold"),
            ("main", 76, main_band("gold", ["red", "indigo"], ("red", "ivory"), capk=.58, pitch=.95)), ("line", 3, "indigo"), ("micro", 17, "red", "ivory"), ("line", 3, "indigo"),
            ("main", 52, rose_band("ivory", ["red", "indigo"])), ("line", 4, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("red", 61, fy0, fy1), round(fh / 20))
    cols = max(2, round(3 * REP)); sq = fw / cols; rows = max(2, round(fh / sq)); sh = fh / rows
    for j in range(rows):
        for i in range(cols):
            x, y = fx0 + i * sq, fy0 + j * sh; lt = (i + j) % 2 == 0
            paint("wine" if lt else "indigo", rect(x + 4, y + 4, x + sq - 4, y + sh - 4), 1); frame("gold", x + 4, y + 4, x + sq - 4, y + sh - 4, 3, 2)
            rose(x + sq / 2, y + sh / 2, min(sq, sh) * .36 * min(MOT, 1.15), "gold" if lt else "ivory", 3)
    borders(SPEC)

def t_qashqai():
    """the carpet of the Qashqai of Fars: a six-sided field, its outline the word; in the middle a lozenge medallion, the
    word along its sides twice and the word as a block at its heart; a smaller lozenge above and below; stars of the word in
    the field and in the four corners left outside the six sides"""
    SPEC = plain_spec(main_band("ivory", ["red", "indigo", "green", "amber"], ("red", "ivory"), capk=.56, pitch=.98), 84, g1=("red", "gold"), g2=("indigo", "gold"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("indigo", 71, fy0, fy1), round(fh / 18)); m = 10; cut = min(fw * .46, fh * .3); hw = fw / 2 - m
    hexa = [(cxm, fy0 + m), (fx1 - m, fy0 + m + cut), (fx1 - m, fy1 - m - cut), (cxm, fy1 - m), (fx0 + m, fy1 - m - cut), (fx0 + m, fy0 + m + cut)]
    inside = lambda x, y: abs(x - cxm) <= hw * min(1.0, (y - fy0 - m) / cut, (fy1 - m - y) / cut) - 16
    paint("red", polyp(hexa), 1); lattice(fb, 40, None, "~navy", 2, la=.45, skip=lambda x, y: not inside(x, y))
    wpoly(_about(hexa, cxm, cym, .955), 25 * LET, "ivory", 3)
    R = fw * .25 * min(MOT, 1.12); dia = [(cxm, cym - R * 1.35), (cxm + R, cym), (cxm, cym + R * 1.35), (cxm - R, cym)]
    with group(cxm, cym, R * 1.35):
        paint("ivory", polyp(dia), 4); wpoly(_about(dia, cxm, cym, .87), R * .15 * LET, "indigo", 5); wpoly(_about(dia, cxm, cym, .6), R * .12 * LET, "red", 5); block(cxm, cym, R * .19 * LET, "indigo", 6)
    r = R * .42
    for sy in (-1, 1):
        cy2 = cym + sy * (R * 1.35 + r * 1.35 + 16)
        if abs(cy2 - cym) + r * 1.35 < fh / 2 - m - 34:
            with group(cxm, cy2, r * 1.35): wpoly([(cxm, cy2 - r * 1.35), (cxm + r, cy2), (cxm, cy2 + r * 1.35), (cxm - r, cy2)], r * .22 * LET, "gold", 3); rose(cxm, cy2, r * .5, "ivory", 3)
        for sx in (-1, 1):
            rose(cxm + sx * (hw - fw * .13), cym + sy * (fh / 2 - m - cut * .27), cut * .17 * min(MOT, 1.15), "gold", 2)          # in the corners outside
            rose(cxm + sx * R * 1.15, cym + sy * R * 1.0, R * .28, ("gold", "ivory")[sx * sy > 0], 3)                           # in the field
    borders(SPEC)

def t_saf():
    """the saf, the prayer carpet of many niches side by side: a row of arches, each drawn by the word running up one side,
    over the point and down the other; under every arch a letter, so the row of niches reads the word; a small star hangs in
    each as the lamp"""
    SPEC = plain_spec(main_band("indigo", ["gold", "ivory", "rose"], ("red", "ivory"), capk=.56, pitch=.98), 80)
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); paint("indigo", rect(*fb), 0)
    lay = word_rows(); cols = max(lay); cw = fw / cols; per = max(1, round(fh / (cw * 1.75) * REP ** .5 / len(lay))); nrow = per * len(lay); rh = fh / nrow; k_ = 0
    pal = turn([("red", "ivory", "gold"), ("ivory", "indigo", "red"), ("green", "gold", "ivory"), ("wine", "sky", "gold"), ("amber", "indigo", "ivory"), ("teal", "ivory", "gold")])
    for row in range(nrow):
        n = lay[row % len(lay)]; ox = fx0 + (fw - n * cw) / 2; y = fy0 + row * rh
        for q in range(n):
            x = ox + (n - 1 - q) * cw; gc, ac, lcx = pal[(row * 2 + q) % len(pal)]; cx = x + cw / 2; e = cw * .1; top = y + rh * .08; sh = y + rh * .36
            paint(gc, rect(x + 3, y + 3, x + cw - 3, y + rh - 3), 1)
            path = [(x + cw - e, y + rh - e * .8), (x + cw - e, sh), (cx + cw * .2, y + rh * .2), (cx, top), (cx - cw * .2, y + rh * .2), (x + e, sh), (x + e, y + rh - e * .8)]
            with group(cx, y + rh / 2, cw / 2):
                wcurve(path, cw * .078 * LET, ac, 3); rose(cx, y + rh * .33, cw * .085, ac, 3)
            contour(wl(k_), cx, y + rh * .66, min(cw * .4, rh * .27) * LET, [lcx, ("indigo" if lcx != "indigo" else "ivory", 3)], 4); k_ += 1
    borders(SPEC)

def t_beni():
    """the Beni Ourain of the Atlas: thick ivory wool, no border, and a net of dark lozenges drawn loosely by hand. here every
    line of the net is the word set along it; the word as a block in the middle lozenge, a few small coloured stars about it"""
    SPEC = [("line", 6, "cream"), ("line", 3, "navy")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("cream", 81, fy0, fy1), round(fh / 22))
    nd = max(2, round(2 * REP)); dw = (fw - 30) / nd; dh = dw * 1.45; cap = dw * .105 * LET; dk = pick("navy", "indigo", "wine"); box_ = (fx0 + 12, fy0 + 12, fx1 - 12, fy1 - 12)
    kc = round((cym - fy0) / dh); cyc = fy0 + kc * dh; nodes = {}
    def node(i_, j_):                                                         # where the lines of the net cross, each a little off its place, as a hand ties them
        if (i_, j_) not in nodes:
            jx, jy = (float(RNG.normal(0, dw * .035)), float(RNG.normal(0, dw * .035))) if SEED else (dw * .022 * math.sin(i_ * 2.3 + j_), dw * .022 * math.cos(j_ * 1.7 - i_))
            nodes[(i_, j_)] = (cxm + i_ * dw / 2 + jx, cyc + (j_ + 1) * dh / 2 + jy)
        return nodes[(i_, j_)]
    for j_ in range(-int(fh / dh) - 3, int(fh / dh) + 4):
        for i_ in range(-nd - 1, nd + 2):
            if (i_ + j_) % 2: continue
            for di in (1, -1):                                                # every side of every lozenge: one word, kept clear of the crossings
                a_, b_ = node(i_, j_), node(i_ + di, j_ + 1); full = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
                e_ = .03 if SHAPED else .13; a_, b_ = (a_[0] + (b_[0] - a_[0]) * e_, a_[1] + (b_[1] - a_[1]) * e_), (a_[0] + (b_[0] - a_[0]) * (1 - e_), a_[1] + (b_[1] - a_[1]) * (1 - e_))
                sg = clipseg(a_, b_, box_)                                    # a side the edge of the carpet cuts is drawn as far as the edge, if the word still has room
                if sg and math.hypot(sg[1][0] - sg[0][0], sg[1][1] - sg[0][1]) > full * .3: wband(sg, dw * .085 * LET, dk, 2, None) if SHAPED else wcurve(sg, cap, dk, 2, nw=1)
    block(cxm, cyc, dw * .16 * LET, dk, 3); mk = pick("red", "amber", "green")
    for sx in (-1, 1):
        for sy in (-1, 1):
            if fy0 + dh * .4 < cyc + sy * dh < fy1 - dh * .4: rose(cxm + sx * dw / 2, cyc + sy * dh / 2, dw * .13 * min(MOT, 1.2), mk, 3)
    borders(SPEC)

def t_jajim():
    """the jajim, the striped flat-weave: bands across, each its own colour and its own height, and in every band the word,
    large, from side to side. nothing else"""
    SPEC = [("line", 5, "indigo"), ("micro", 17, "ivory", "indigo"), ("line", 4, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); wts = turn([1.5, .8, 1.1, .7, 1.3, .9, 1.0]); nb = max(3, round(7 * REP * fh / 1100)); hs = [wts[k % len(wts)] for k in range(nb)]; sc_ = fh / sum(hs)
    pal = turn([("red", "ivory"), ("indigo", "gold"), ("gold", "indigo"), ("green", "ivory"), ("ivory", "red"), ("wine", "sky"), ("sky", "indigo")]); y = fy0
    for k in range(nb):
        bh = hs[k] * sc_; gc, c = pal[k % len(pal)]
        paint(gc, rect(fx0, y, fx1, y + bh, 1.0, 12), 0, rad(cxm, y + bh / 2, fw * .62, 1.0, .8)); paint("indigo", rect(fx0, y + bh - 3, fx1, y + bh), 1)
        wcurve([(fx1 - 12, y + bh / 2 - 1.5), (fx0 + 12, y + bh / 2 - 1.5)], min(bh * .56 * LET, bh * .7), c, 2); y += bh
    borders(SPEC)

def t_navajo():
    """the Navajo blanket of Ganado: stepped lozenges with toothed edges, one about the middle and a quarter at every corner.
    here the whole field is set with the word, letter by letter, as a weaving is made knot by knot, and the lozenges are
    only the colours of the letters: every step of their edges is a letter"""
    SPEC = [("line", 5, "ivory"), ("line", 26, "indigo"), ("line", 5, "ivory")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); fc = pick("red", "wine", "indigo"); ground(fb, tone(fc, 91, fy0, fy1), round(fh / 22))
    seq = turn(["ivory", "navy" if fc != "indigo" else "red", "ivory", "gold"]); w = 0.115; big = 0.84 * min(MOT, 1.15)
    def col(i, j, nx_, ny_):
        u, v = abs(i + .5 - nx_ / 2) / (nx_ / 2), abs(j + .5 - ny_ / 2) / (ny_ / 2); d = u + v; e = (1 - u) + (1 - v)          # a lozenge about the middle, and one about every corner
        if d < big: return seq[int(d / w) % len(seq)]
        if e < 0.5: return seq[int(e / w) % len(seq)]
        return ("~navy", .5)
    wfill((fx0 + 6, fy0 + 6, fx1 - 6, fy1 - 6), 30 * DENS, col, 2)
    borders(SPEC)

def t_tiger():
    """the tiger rug of Tibet: the pelt of a tiger laid flat, its stripes running out from the spine and bending down. here
    every stripe is the word set along it, so the tiger is written; long stripes and short ones in turn"""
    SPEC = [("line", 4, "indigo"), ("main", 70, main_band("indigo", ["gold", "ivory"], ("gold", "indigo"), capk=.5, pitch=.9)), ("line", 4, "gold"), ("micro", 15, "indigo", "gold"), ("line", 3, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); fc = pick("amber", "gold", "red"); ground(fb, tone(fc, 101, fy0, fy1), round(fh / 20)); dk = "navy"
    ns = max(5, round(11 * REP * (fh / fw) / 1.2)); pitch = fh / (ns + 1.3); cap = pitch * .5 * LET; half = fw / 2 - 16; A = pitch * 1.25
    for k in range(ns):
        yk = fy0 + pitch * (k + .45); kind = k % 3                                # long stripes from the spine, short ones from the flank, and forked ones between
        for sx in (-1, 1):
            t0, t1 = ((.04, .98), (.5, .98), (.04, .56))[kind]
            pts = [(cxm + sx * half * t, yk + A * (t * t - .12) + pitch * .16 * math.sin(2.6 * PI * t + k)) for t in np.linspace(t0, t1, 30)]
            if SHAPED: w_ = pitch * (.66, .52, .48)[kind]; f_ = taper(.16, 1.0, .1, .42); wband(pts, lambda t, f_=f_, w_=w_: f_(t) * w_, dk, 2, None)          # a stripe: the word swelling and narrowing
            else: wcurve(pts, cap * (1.0, .86, .8)[kind], dk, 2)
    borders(SPEC)

def t_aubusson():
    """the French carpet of Aubusson: a pale ground, a round wreath in the middle and sprays in the corners. here the wreath
    is the word going round twice, flowers that are the word turned out from a heart stand about it, and every spray is the
    word bent in a bow"""
    SPEC = plain_spec(cartouche_band("rose", [("ivory", "red"), ("pale", "indigo")], "gold", ("gold", "red"), ("gold", "indigo")), 84, ln="gold", g1=("cream", "red"), g2=("pale", "indigo"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("cream", 111, fy0, fy1), round(fh / 20)); lattice(fb, 44, None, "~gold", 1, la=.3)
    R = min(fw, fh) * .29 * min(MOT, 1.15); fl = turn(["red", "indigo", "green", "rose"])
    with group(cxm, cym, R * 1.5):
        paint("ivory", blob(cxm, cym, circ(R * 1.04)), 2); ring(cxm, cym, R * .9, R * .17 * LET, 12, "red", 3); ring(cxm, cym, R * .62, R * .13 * LET, 10, "green", 3, inward=True); block(cxm, cym, R * .2 * LET, "indigo", 4)
        nf = LOBE or 8
        for k in range(nf): th = -PI / 2 + 2 * PI * k / nf; rose(cxm + R * 1.33 * math.cos(th), cym + R * 1.33 * math.sin(th), R * .22, fl[k % len(fl)], 3)
    for k, (px, py, a0) in enumerate(((fx0, fy0, 0), (fx1, fy0, 90), (fx1, fy1, 180), (fx0, fy1, 270))):
        with group(px, py, fw * .3):
            wcurve(arc(px, py, fw * .31, a0 + 6, a0 + 84), fw * .038 * LET, "green", 2); wcurve(arc(px, py, fw * .21, a0 + 8, a0 + 82), fw * .034 * LET, "rose", 2)
            th = math.radians(a0 + 45); rose(px + fw * .1 * math.cos(th), py + fw * .1 * math.sin(th), fw * .058, fl[k % len(fl)], 3)
    for sy in (-1, 1):
        if fh / 2 - R * 1.6 > R * .9: rose(cxm, cym + sy * (R * 1.6 + (fh / 2 - R * 1.6) / 2), R * .3, fl[(sy + 1) // 2], 3)
    borders(SPEC)

# ================================================================ the court and the great carpets (1.5): complex designs, every line of them the word
def kufic_band(ground, c, capk=0.5, pitch=0.56):
    """the border of the Holbein and Lotto carpets, the 'kufic' that only looks like writing. here it is writing: the word
    runs round, every other letter standing on the inner edge and every other hanging from the outer one, turned over, so
    their strokes reach past each other in the middle of the band as the knotted script does"""
    def draw(x0, y0, x1, y1, t, lv):
        frame(ground, x0, y0, x1, y1, t, lv); p = t * pitch * max(1.0, LET); cells, corners = sides(x0, y0, x1, y1, t, p); nh = whole(x1 - x0 - 2 * t, p)
        for q, (x, y, w, h, i) in enumerate(cells):
            cap = min(t * capk * LET, max(w, h) * 1.05 * CAP / WMAX); o = t * 0.13 * (1 if i % 2 else -1); cx, cy = x + w / 2, y + h / 2
            if q < 2 * nh: paint(c, glyph(wl(i), cx, cy + o, cap, 1.0, PI if i % 2 else 0.0), lv + 2)
            else: paint(c, glyph(wl(i), cx + o, cy, cap, 1.0, PI / 2 if i % 2 else -PI / 2), lv + 2)
        for x, y, w, h in corners: rose(x + w / 2, y + h / 2, t * .42, c, lv + 2)
    return draw
def crab_band(ground, cols, star="gold"):
    """the crab border (kharchang) of the Persian court carpets: two stems wave along the band and cross each other, and
    where they cross sits a flame palmette. here each stem is the word, a word to every bow, and each palmette a star of the word"""
    def draw(x0, y0, x1, y1, t, lv):
        frame(ground, x0, y0, x1, y1, t, lv); amp = t * 0.27
        def run(a0, a1, c, horiz):
            L = a1 - a0; nw = max(2, round(L / (t * 1.55))); per = L / nw
            for k in range(nw):
                for s in (1, -1):
                    sg = s * (1 if k % 2 else -1)
                    pts = [(a0 + per * (k + u), c + sg * amp * math.sin(PI * u)) for u in np.linspace(.1, .9, 14)]
                    wcurve([(p[0], p[1]) if horiz else (p[1], p[0]) for p in pts], t * .2 * LET, cols[(k + (s > 0)) % len(cols)], lv + 1, nw=1)
            for k in range(nw + 1):
                m = a0 + k * per
                if a0 + t * .3 < m < a1 - t * .3: rose(*((m, c) if horiz else (c, m)), t * .2, star, lv + 2)
        run(x0 + t, x1 - t, y0 + t / 2, True); run(x0 + t, x1 - t, y1 - t / 2, True); run(y0 + t, y1 - t, x0 + t / 2, False); run(y0 + t, y1 - t, x1 - t / 2, False)
        for x, y in ((x0, y0), (x1 - t, y0), (x0, y1 - t), (x1 - t, y1 - t)): rose(x + t / 2, y + t / 2, t * .4, star, lv + 2)
    return draw
def meander(a0, a1, c, h, horiz=True, flip=1):
    """the Chinese fret, the key that runs on and turns in on itself (the cloud-and-thunder line): its path through a band of
    height h about the line c, from a0 to a1. every unit: up the side, over, down, back in, out along the foot"""
    n = max(2, round((a1 - a0) / (h * 0.95))); uw = (a1 - a0) / n; out = []
    unit = [(0, 0), (0, 1), (.75, 1), (.75, .25), (.25, .25), (.25, 0)]
    for k in range(n):
        for (ux, uy) in unit: out.append((a0 + (k + ux) * uw, c + flip * (uy - .5) * h))
    out.append((a1, c - flip * .5 * h))
    return out if horiz else [(y, x) for x, y in out]
def fret_band(ground, c, star=None):
    """the wide border of the Ningxia carpets: the fret all the way round, and the word set along every turn of it"""
    def draw(x0, y0, x1, y1, t, lv):
        frame(ground, x0, y0, x1, y1, t, lv); h = t * .66; cap = h * .15 * LET
        for a0, a1, cc, horiz, fl in ((x0 + t, x1 - t, y0 + t / 2, True, 1), (x0 + t, x1 - t, y1 - t / 2, True, -1), (y0 + t, y1 - t, x0 + t / 2, False, 1), (y0 + t, y1 - t, x1 - t / 2, False, -1)):
            wcurve(meander(a0, a1, cc, h, horiz, fl), cap, c, lv + 1, gap=.03, space=.12)          # the word along every turn of the key, close, so the key is one line
        for x, y in ((x0, y0), (x1 - t, y0), (x0, y1 - t), (x1 - t, y1 - t)): rose(x + t / 2, y + t / 2, t * .4, star or c, lv + 1)
    return draw
def t_ardabil():
    """the Ardabil carpet of 1539, the shrine carpet of Shah Tahmasp: a sixteen-lobed medallion with a ring of sixteen pendants,
    a letter in each, so the ring reads the word; two mosque lamps hang from it, one above and one below, on chains of the word;
    quarter medallions in the corners; the whole field a scroll of vines, every vine the word; the signed panel at its head"""
    SPEC = plain_spec(cartouche_band("wine", [("indigo", "gold"), ("gold", "indigo"), ("red", "ivory")], "gold", ("gold", "indigo"), ("gold", "red")), 92, ln="gold", g1=("indigo", "gold"), g2=("red", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("indigo", 121, fy0, fy1), round(fh / 18)); lattice(fb, 44, None, "blue", 1)
    R = min(fw * .3, fh * .2) * min(MOT, 1.15); vc = turn(["gold", "sky", "rose", "ivory"])
    # the vines: scrolls of the word, one about every knot of a net, turning one way and the other in turn
    nq = max(2, round(4 * REP)); pq = fw / nq; nr = max(2, round(fh / pq))
    for j in range(nr + 1):
        for i in range(nq + 1):
            sx_, sy_ = fx0 + i * pq + (pq / 2 if j % 2 else 0), fy0 + j * fh / nr
            if math.hypot(sx_ - cxm, (sy_ - cym) * .8) < R * 1.45: continue
            d = 1 if (i + j) % 2 else -1; Rs = pq * .36
            pts = [(sx_ + Rs * (1 - .72 * u) * math.cos(d * 2 * PI * 1.25 * u + j), sy_ + Rs * (1 - .72 * u) * math.sin(d * 2 * PI * 1.25 * u + j)) for u in np.linspace(0, 1, 60)]
            with group(sx_, sy_, Rs):
                wcurve(pts, pq * .06 * LET, vc[(i + j) % 2], 2, gap=.04, space=.35); rose(sx_, sy_, Rs * .22, vc[2 + (i + j) % 2], 3)
    def medallion(cx, cy, k, quad=False):
        LB = LOBE or 16
        paint("gold", blob(cx, cy, lobes(R * k, LB, .1)), 5); paint("ivory", blob(cx, cy, lobes(R * k - 5, LB, .1)), 6); paint("gold", blob(cx, cy, lobes(R * k - 11, LB, .1)), 7)
        ring(cx, cy, R * k * .8, R * k * .13 * LET, 12, "red", 8, quad=quad)
        paint("red", blob(cx, cy, lobes(R * k * .62, LB, .08)), 8); ring(cx, cy, R * k * .47, R * k * .11 * LET, 8, "ivory", 9, inward=True, quad=quad)
        paint("indigo", blob(cx, cy, star(R * k * .33, 8, .18)), 9); heart(cx, cy, R * k * .26, "gold", 10)
        npd = N * max(1, round(16 / N))                     # the pendants, a letter in each: the ring of them reads the word
        for q in range(npd):
            th = -PI / 2 + 2 * PI * (q + .5) / npd; px, py = cx + R * k * 1.12 * math.cos(th), cy + R * k * 1.12 * math.sin(th); ang = th + PI / 2
            sz = R * k * min(.2, PI * 1.05 / npd)
            paint("gold", turned(blob(px, py, oval(sz * .62, sz, 2.2), 96, 2), px, py, ang), 4); paint(("red", "indigo")[q % 2], turned(blob(px, py, oval(sz * .62 - 3, sz - 3, 2.2), 96, 2), px, py, ang), 5)
            paint("ivory", glyph(wl(npd - 1 - q), px, py, sz * .82 * LET, 1.0, ang), 6)
    medallion(cxm, cym, 1.0)
    for qx, qy in ((fx0, fy0), (fx1, fy0), (fx0, fy1), (fx1, fy1)): medallion(qx, qy, .62, quad=True)
    LP = [(0, .34), (.08, .3), (.14, .16), (.3, .14), (.44, .28), (.62, .5), (.78, .46), (.9, .26), (.97, .2), (1, .3)]
    for sgn in (-1, 1):                                     # the two lamps: a chain of the word, then the lamp, its foot away from the medallion
        y0_ = cym + sgn * (R * 1.36); room = fh / 2 - R * 1.36 - 24
        Hl = min(room / 1.5, R * (.78 if sgn > 0 else .64)); ch_ = Hl * .45
        if Hl < 46: continue
        top = y0_ + sgn * ch_; foot = top + sgn * Hl; mid = (top + foot) / 2
        with group(cxm, mid, Hl * .6):
            for dx in (-.16, .16):
                wcurve([(cxm + dx * Hl * .2, y0_), (cxm + dx * Hl, top)], ch_ * .24 * LET, "gold", 4, nw=1)
            shape = [(cxm + w * Hl * .62, top + sgn * v * Hl) for v, w in LP] + [(cxm - w * Hl * .62, top + sgn * v * Hl) for v, w in reversed(LP)]
            paint("gold", polyp(shape), 4); paint("red", polyp(_about(shape, cxm, mid + sgn * Hl * .05, .9)), 5)
            block(cxm, top + sgn * Hl * .62, Hl * .17 * LET, "ivory", 6); rose(cxm, top + sgn * Hl * .2, Hl * .08, "gold", 6)
    A, B = min(fw * .3, 260), 30; py = fy0 + 52                # the signed panel at the head of the field: the word, whole
    if py - B > fy0 and cym - R * 1.36 - (min((fh / 2 - R * 1.36 - 24) / 1.5, R * .64)) * 1.45 > py + B + 16:
        paint("gold", blob(cxm, py, oval(A + 4, B + 4, 2.6), 160, 3), 6); paint("ivory", blob(cxm, py, oval(A, B, 2.6), 160, 3), 7); wc = fitcap(2 * A * .78, B * 1.1, .1)
        for ch, px, py_ in word_row(cxm - A, cxm + A, py, wc, .1): paint("indigo", glyph(ch, px, py_, wc), 8)
    borders(SPEC)

def t_minakhani():
    """the Mina Khani of Varamin: a lattice of stems over the whole field, two lattices in one; where its stems meet a great
    white flower, and in the middle of every lozenge they make a small flower. every stem is the word, bowed; every flower
    is the word turned out from a heart"""
    SPEC = plain_spec(main_band("red", ["ivory", "gold", "sky"], ("indigo", "gold"), capk=.56, pitch=.98), 84, g1=("indigo", "gold"), g2=("red", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("navy", 131, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~blue", 1, la=.7)
    nx_ = max(2, round(4 * REP)); p = fw / nx_; ny_ = max(2, round(fh / p)); q = fh / ny_; sc_ = turn(["sky", "green", "gold"]); sm = turn(["gold", "rose", "sky", "ivory"])
    node = lambda i, j: (fx0 + i * p, fy0 + j * q)
    for j in range(-1, ny_ + 2):
        for i in range(-1, nx_ + 2):
            if (i + j) % 2: continue
            for di, dj in ((1, 1), (-1, 1)):
                a_, b_ = node(i, j), node(i + di, j + dj); mx, my = (a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2; L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
                if not (fx0 - p * .3 < mx < fx1 + p * .3 and fy0 - q * .3 < my < fy1 + q * .3): continue
                nxv, nyv = -(b_[1] - a_[1]) / L, (b_[0] - a_[0]) / L; bw = L * .09 * (1 if (i // 2 + j) % 2 else -1)
                pts = [(a_[0] + (b_[0] - a_[0]) * u + nxv * bw * math.sin(PI * u), a_[1] + (b_[1] - a_[1]) * u + nyv * bw * math.sin(PI * u)) for u in np.linspace(.13, .87, 16)]
                wband(pts, p * .075, sc_[(i + j) // 2 % len(sc_)], 2, None) if SHAPED else wcurve(pts, p * .06 * LET, sc_[(i + j) // 2 % len(sc_)], 2, gap=.04, space=.3)
    for j in range(-1, ny_ + 2):
        for i in range(-1, nx_ + 2):
            x, y = node(i, j)
            if not (fx0 - p * .5 < x < fx1 + p * .5 and fy0 - q * .5 < y < fy1 + q * .5): continue
            if (i + j) % 2 == 0:
                Rb = min(p, q) * .25 * min(MOT, 1.2)
                with group(x, y, Rb):
                    paint("ivory", blob(x, y, lobes(Rb, LOBE or 8, .18), 96, 2), 3); paint("red", blob(x, y, lobes(Rb * .52, 8, .2), 96, 2), 4)
                    ring(x, y, Rb * .76, Rb * .2 * LET, 1, "red", 4); rose(x, y, Rb * .42, "ivory", 5)
            else: rose(x, y, min(p, q) * .13 * min(MOT, 1.2), sm[(i + j * 3) % len(sm)], 3)
    borders(SPEC)

def t_harshang():
    """the Harshang, the crab design of Bidjar and the Caucasus: palmettes over the whole field in staggered rows, and from
    every palmette four bent legs reach to its neighbours like a crab's; where two legs meet, a small flame palmette.
    each leg is the word bent along it, each palmette holds a star of the word"""
    SPEC = plain_spec(crab_band("indigo", ["sky", "rose"], "gold"), 86, g1=("red", "gold"), g2=("indigo", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("red", 141, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~navy", 1)
    nx_ = max(1, round(2.5 * REP)); px = fw / nx_; py = px * .62; ny_ = max(2, int(fh / py / 2) + 2); R = px * .17 * min(MOT, 1.2)
    legc = turn(["sky", "gold", "green", "ivory"]); pal = turn([("indigo", "gold"), ("ivory", "red"), ("green", "ivory")])
    for j in range(-ny_, ny_ + 1):
        for i in range(-nx_, nx_ + 1):
            x, y = cxm + (i + (.5 if j % 2 else 0)) * px, cym + j * py
            if not (fx0 - px * .5 < x < fx1 + px * .5 and fy0 - py < y < fy1 + py): continue
            fill_, lcx = pal[(i + j) % len(pal)]
            with group(x, y, R * 2):
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        tx, ty = x + sx * px * .25, y + sy * py * .5; L = math.hypot(tx - x, ty - y); nxv, nyv = -(ty - y) / L * sx * sy, (tx - x) / L * sx * sy
                        pts = [(x + (tx - x) * u + nxv * L * .22 * math.sin(PI * u), y + (ty - y) * u + nyv * L * .22 * math.sin(PI * u)) for u in np.linspace(.36, .9, 14)]
                        wcurve(pts, R * .34 * LET, legc[(i + j + (sx > 0)) % len(legc)], 2, nw=1)
                paint("gold", blob(x, y, times(ogee(R, LOBE or 8, .22), oval(1.0, 1.2, 2.0)), 96, 2), 3); paint(fill_, blob(x, y, times(ogee(R - 5, LOBE or 8, .22), oval(1.0, 1.2, 2.0)), 96, 2), 4)
                rose(x, y, R * .68, lcx, 5)
            for sx in (-1, 1): rose(x + sx * px * .25, y + py * .5, R * .36, "gold", 3)
    borders(SPEC)

def t_holbein():
    """the small-pattern Holbein carpet of western Anatolia, as painted in the Renaissance: rows of octagons, each tied to the
    next by a strap of the word, and between them staggered rows of small lozenges, all without end; a kufic border, which
    here is the word itself"""
    SPEC = [("line", 4, "indigo"), ("micro", 16, "gold", "red"), ("line", 3, "indigo"), ("main", 80, kufic_band("indigo", "gold")), ("line", 3, "indigo"), ("micro", 16, "green", "gold"), ("line", 3, "gold")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(pick("red", "cherry", "wine"), 151, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~wine", 1)
    nx_ = max(2, round(3 * REP)); p = fw / nx_; ny_ = max(2, round(fh / p)); q = fh / ny_; R = min(p, q) * .3 * min(MOT, 1.2); oc = turn(["green", "indigo"])
    for j in range(ny_):
        for i in range(nx_):
            x, y = fx0 + (i + .5) * p, fy0 + (j + .5) * q
            with group(x, y, R):
                paint("gold", blob(x, y, poly(R, 8, PI / 8), 64, 2), 2); paint(oc[(i + j) % 2], blob(x, y, poly(R - 6, 8, PI / 8), 64, 2), 3)
                ring(x, y, R * .7, R * .2 * LET, 8 if SHAPED else 1, "gold", 4); rose(x, y, R * .44, "ivory" if SHAPED else "red", 4)
            if i < nx_ - 1: wcurve([(x + R * 1.02, y), (x + p - R * 1.02, y)], min(q * .1, (p - 2 * R) * .22) * LET, "gold", 2, nw=1)
            if j < ny_ - 1: wcurve([(x, y + R * 1.02), (x, y + q - R * 1.02)], min(p * .1, (q - 2 * R) * .22) * LET, "gold", 2, nw=1)
    for j in range(ny_ + 1):
        for i in range(nx_ + 1):
            x, y = fx0 + i * p, fy0 + j * q
            if 0 < i < nx_ and 0 < j < ny_:
                d = min(p, q) * .2
                with group(x, y, d): wpoly([(x, y - d), (x + d, y), (x, y + d), (x - d, y)], d * .3 * LET, "ivory", 2); rose(x, y, d * .42, "gold", 3)
    borders(SPEC)

def t_lotto():
    """the Lotto carpet of Ushak, named for the painter who drew it: a yellow arabesque on red, a lattice of crosses made of
    pointed leaves and of small lozenges, every line of it outlined in dark blue. here every leaf is the word bowed into it,
    every lozenge the word along its sides; a kufic border, white on blue-green"""
    SPEC = [("line", 4, "indigo"), ("micro", 16, "red", "gold"), ("line", 3, "indigo"), ("main", 80, kufic_band("teal", "ivory")), ("line", 3, "indigo"), ("micro", 16, "indigo", "gold"), ("line", 3, "gold")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(pick("red", "cherry", "wine"), 161, fy0, fy1), round(fh / 18))
    nx_ = max(1, round(2 * REP)); p = fw / nx_; ny_ = max(2, round(fh / p * 2)); q = fh / ny_ * 2; ln = ("indigo", 2.2); cap = p * .052 * LET
    for j in range(-1, int(2 * fh / q) + 2):
        for i in range(-1, nx_ + 2):
            x, y = fx0 + (i + (.5 if j % 2 else 0)) * p, fy0 + j * q / 2
            if not (fx0 - p * .4 < x < fx1 + p * .4 and fy0 - q * .4 < y < fy1 + q * .4): continue
            with group(x, y, p * .4):
                for a in (0, 90, 180, 270):             # the cross: four pointed leaves, each two bows of the word
                    ra = math.radians(a); ux, uy = math.cos(ra), math.sin(ra); vx, vy = -uy, ux; L = p * .4
                    for s in (1, -1):
                        pts = [(x + ux * L * u + vx * s * L * .2 * math.sin(PI * u), y + uy * L * u + vy * s * L * .2 * math.sin(PI * u)) for u in np.linspace(.16, .96, 14)]
                        wcurve(pts, cap, "gold", 3, nw=1, line=ln)
                rose(x, y, p * .085, "gold", 3, line=ln)
            m = p * .17; mx, my = x + p * .5, y
            with group(mx, my, m):                       # the lozenge between two crosses
                wpoly([(mx, my - m), (mx + m, my), (mx, my + m), (mx - m, my)], m * .26 * LET, "gold", 3, line=ln)
                paint("gold", glyph(wl(i + j), mx, my, m * .55 * LET), 3)
    borders(SPEC)

def t_compartment():
    """the star-and-cartouche carpet of the Ottoman and Safavid courts: the field cut into compartments, great eight-pointed
    stars and long cartouches in turn, staggered, on a ground of the small word. every star holds the word round a star of
    it; every cartouche has the word written whole across it"""
    SPEC = plain_spec(cartouche_band("indigo", [("ivory", "red"), ("gold", "indigo")], "gold", ("gold", "red"), ("gold", "red")), 88, ln="gold", g1=("red", "gold"), g2=("indigo", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("green", 171, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~navy", 1)
    nx_ = max(1, round(2 * REP)); p = fw / nx_; q = p * .55; nj = int(fh / q / 2) + 2; sf = turn([("red", "ivory"), ("indigo", "gold")]); cf = turn([("ivory", "red"), ("gold", "indigo")])
    for j in range(-nj, nj + 1):
        for i in range(-nx_, nx_ + 1):
            x, y = cxm + (i + (.5 if j % 2 else 0)) * p, cym + j * q
            if not (fx0 - p * .5 < x < fx1 + p * .5 and fy0 - q < y < fy1 + q): continue
            if (j % 2 == 0) == (True):
                Rs = min(p * .36, q * .92) * min(MOT, 1.15); f_, l_ = sf[(i + j // 2) % 2]
                with group(x, y, Rs):
                    paint("gold", blob(x, y, star2(Rs, 4), 96, 2), 2); paint(f_, blob(x, y, star2(Rs - 6, 4), 96, 2), 3)
                    ring(x, y, Rs * .6, Rs * .17 * LET, 8 if SHAPED else 1, l_, 4); heart(x, y, Rs * .38, "gold", 4)
            else:
                A, B = p * .3, q * .32; f_, l_ = cf[(i + j) % 2]
                with group(x, y, A):
                    nib = lambda th: 1 + 0.22 * np.abs(np.cos(th)) ** 12
                    paint("gold", blob(x, y, times(oval(A + 5, B + 5, 2.6), nib), 160, 3), 2); paint(f_, blob(x, y, times(oval(A, B, 2.6), nib), 160, 3), 3)
                    wc = fitcap(2 * A * .74, B * 1.05 * LET, .1)
                    for ch, cx_, cy_ in word_row(x - A, x + A, y, wc, .1): paint(l_, glyph(ch, cx_, cy_, wc), 4)
    borders(SPEC)

def t_vase():
    """the vase carpet of Kerman: a carpet with an up and a down. rows of vases, staggered, and from every vase three stems
    spring, the middle one to a great palmette, the two others bending out to flowers; the stems of one row reach the vases
    of the next, so the field is a lattice of stems. every stem is the word, every flower the word turned out from a heart"""
    SPEC = plain_spec(main_band("indigo", ["gold", "ivory", "rose"], ("red", "ivory"), capk=.56, pitch=.98), 84, ln="gold", g1=("red", "gold"), g2=("indigo", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("red", 181, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~wine", 1)
    nx_ = max(1, round(3 * REP)); p = fw / nx_; rh = p * 1.05; nr = int(fh / rh) + 2; Hv = rh * .3; vc = turn([("indigo", "gold"), ("ivory", "red"), ("green", "ivory")]); fl = turn(["gold", "ivory", "sky", "rose"])
    VP = [(0, .3), (.07, .24), (.18, .3), (.42, .5), (.66, .46), (.86, .22), (.95, .2), (1, .3)]
    for r in range(nr):
        base = fy1 - 14 - r * rh                             # rows from the foot up
        for i in range(-1, nx_ + 1):
            x = fx0 + (i + (.5 if r % 2 else 0) + .5) * p
            if not (fx0 - p * .5 < x < fx1 + p * .5): continue
            top = base - Hv; vf, vl = vc[(i + r) % len(vc)]
            with group(x, base - rh * .45, rh * .45):
                shape = [(x + w * Hv * .9, top + v * Hv) for v, w in VP] + [(x - w * Hv * .9, top + v * Hv) for v, w in reversed(VP)]
                paint("gold", polyp(shape), 3); paint(vf, polyp(_about(shape, x, top + Hv * .55, .86)), 4); paint(vl, glyph(wl(i + r), x, top + Hv * .55, Hv * .42 * LET), 5)
                ty = top - rh * .5; wcurve([(x, top - 4), (x, ty + rh * .12)], p * .06 * LET, "gold", 2, gap=.04, space=.3)
                Rp = rh * .17 * min(MOT, 1.2)
                paint("gold", blob(x, ty, times(ogee(Rp, LOBE or 8, .25), oval(1.0, 1.25, 2.0)), 96, 2), 3); paint(vf, blob(x, ty, times(ogee(Rp - 5, LOBE or 8, .25), oval(1.0, 1.25, 2.0)), 96, 2), 4); rose(x, ty, Rp * .64, vl, 5)
                for s in (1, -1):
                    ex, ey = x + s * p * .5, top - rh * .62
                    pts = [(x + (ex - x) * u ** .7, top - 2 + (ey - top) * u ** 1.5) for u in np.linspace(.08, .92, 16)]
                    wcurve(pts, p * .05 * LET, ("green", "sky")[(i + r) % 2], 2, gap=.04, space=.3); rose(x + s * p * .3, top - rh * .2, rh * .07, fl[(i + r + (s > 0)) % len(fl)], 3)
    for r in range(nr):
        for i in range(-1, nx_ + 1):
            x = fx0 + (i + (0 if r % 2 else .5)) * p; y = fy1 - 14 - r * rh - rh * .66
            if fx0 < x < fx1 and fy0 < y < fy1: rose(x, y, rh * .1, fl[(i + r) % len(fl)], 3)
    borders(SPEC)

def t_chelaberd():
    """the Chelaberd, the 'eagle' Kazak of Karabagh: great medallions one above the other, each a white sunburst cut by a red
    cross; out of it rays go every way. here every ray is the word, read out from the heart, the cross holds the word as a
    block, and stars of the word stand about the field"""
    SPEC = [("line", 4, "indigo"), ("micro", 16, "ivory", "red"), ("line", 3, "indigo"), ("main", 76, main_band("ivory", ["red", "indigo", "green"], ("red", "ivory"), capk=.56, pitch=.96)), ("line", 3, "indigo"), ("micro", 16, "indigo", "gold"), ("line", 3, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(pick("red", "wine", "cherry"), 191, fy0, fy1), round(fh / 18))
    n = max(1, round(fh / (fw * 1.05) * REP)); R = min(fw * .44, fh / n * .44) * min(MOT, 1.12); rc = turn(["indigo", "red", "green", "gold"]); st = turn(["gold", "ivory", "sky", "green"])
    for k in range(n):
        cy = fy0 + fh * (k + .5) / n
        with group(cxm, cy, R):
            paint("indigo", blob(cxm, cy, star(R, 16, .16), 160, 3), 2); paint("ivory", blob(cxm, cy, star(R - 7, 16, .16), 160, 3), 3)
            nr_ = 16
            for q in range(nr_):
                th = -PI / 2 + 2 * PI * q / nr_; r0, r1 = R * .42, R * (.84 if q % 2 else .9)
                wcurve([(cxm + r0 * math.cos(th), cy + r0 * math.sin(th)), (cxm + r1 * math.cos(th), cy + r1 * math.sin(th))], R * .085 * LET, rc[q % len(rc)], 4, nw=1)
            a, b = R * .34, R * .12
            cross = [(cxm - b, cy - a), (cxm + b, cy - a), (cxm + b, cy - b), (cxm + a, cy - b), (cxm + a, cy + b), (cxm + b, cy + b), (cxm + b, cy + a), (cxm - b, cy + a), (cxm - b, cy + b), (cxm - a, cy + b), (cxm - a, cy - b), (cxm - b, cy - b)]
            paint("red", blob(cxm, cy, poly(R * .4, 8, PI / 8), 64, 2), 4); paint("indigo", polyp(cross), 5); block(cxm, cy, b * 1.0 * LET, "ivory", 6)
            for q in range(4):
                th = -PI / 4 + PI / 2 * q; rose(cxm + R * .3 * math.cos(th), cy + R * .3 * math.sin(th), R * .07, "gold", 6)
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = cxm + sx * (fw / 2 - fw * .07), cy + sy * fh / n * .36
                if fy0 + 20 < y < fy1 - 20: rose(x, y, fw * .055 * min(MOT, 1.2), st[(k + (sx > 0) + 2 * (sy > 0)) % len(st)], 2)
    borders(SPEC)

def t_ningxia():
    """the Ningxia carpet of the Chinese west: an apricot field, one round medallion of indigo and blue, a fret in every corner
    and flowers thrown about; the wide border the fret, the key pattern, running on. here the medallion is the word in rings,
    the frets are the word set along every turn of the key, the flowers are the word turned out from a heart"""
    SPEC = [("line", 4, "navy"), ("micro", 15, "sky", "navy"), ("line", 3, "navy"), ("main", 82, fret_band("navy", "gold", "sky")), ("line", 3, "navy"), ("micro", 15, "gold", "navy"), ("line", 3, "navy")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("amber", 201, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~gold", 1, la=.5)
    R = min(fw, fh) * .27 * min(MOT, 1.15)
    with group(cxm, cym, R):
        paint("navy", blob(cxm, cym, circ(R)), 2); paint("sky", blob(cxm, cym, circ(R - 6)), 3); ring(cxm, cym, R * .84, R * .15 * LET, 12, "navy", 4)
        paint("navy", blob(cxm, cym, circ(R * .66)), 4); ring(cxm, cym, R * .53, R * .13 * LET, 8, "gold", 5, inward=True)
        paint("gold", blob(cxm, cym, lobes(R * .36, LOBE or 8, .15)), 5); heart(cxm, cym, R * .3, "navy", 6)
        for k in range(8):
            th = -PI / 2 + PI / 8 + PI / 4 * k; rose(cxm + R * 1.17 * math.cos(th), cym + R * 1.17 * math.sin(th), R * .12, ("navy", "sky")[k % 2], 3)
    h = min(fw, fh) * .1; L = min(fw, fh) * .32; cap = h * .15 * LET
    for (cx_, cy_, sx, sy) in ((fx0, fy0, 1, 1), (fx1, fy0, -1, 1), (fx0, fy1, 1, -1), (fx1, fy1, -1, -1)):          # the fret in every corner, an L of the key
        a = cx_ + sx * 10; b = cy_ + sy * (10 + h / 2)
        P = meander(min(a, a + sx * L), max(a, a + sx * L), b, h, True, sy)
        wcurve(P, cap, "navy", 2, gap=.03, space=.12)
        a2 = cy_ + sy * (10 + h); b2 = cx_ + sx * (10 + h / 2)
        P = meander(min(a2, a2 + sy * (L - h)), max(a2, a2 + sy * (L - h)), b2, h, False, sx)
        wcurve(P, cap, "navy", 2, gap=.03, space=.12)
    fl = turn(["navy", "sky", "red", "navy"]); rng_ = np.random.default_rng(SEED * 7 + 3); k_ = 0
    for t_ in range(80):
        x, y = fx0 + fw * (.08 + .84 * rng_.random()), fy0 + fh * (.08 + .84 * rng_.random()); r = min(fw, fh) * .045
        ex_, ey_ = min(x - fx0, fx1 - x), min(y - fy0, fy1 - y)          # not on the medallion, nor on the frets in the corners
        if math.hypot(x - cxm, y - cym) < R * 1.45 or (ex_ < L + 2 * r and ey_ < h * 1.6 + 2 * r) or (ey_ < L + 2 * r and ex_ < h * 1.6 + 2 * r): continue
        rose(x, y, r * min(MOT, 1.2), fl[k_ % len(fl)], 2); k_ += 1
        if k_ >= max(4, round(10 * REP)): break
    borders(SPEC)

def t_bidmajnun():
    """the bid majnun of Bidjar, the 'mad willow': rows of trees, a willow weeping and a cypress standing, in turn, flowering
    bushes between, a carpet with an up and a down. the willow's trunk and every branch that hangs from it are the word; the
    cypress is a flame of green with the word up its middle; the bushes are stars of the word"""
    SPEC = plain_spec(main_band("red", ["ivory", "gold", "sky"], ("indigo", "gold"), capk=.56, pitch=.98), 82, g1=("indigo", "gold"), g2=("red", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("cream", 211, fy0, fy1), round(fh / 18)); lattice(fb, 44, None, "~gold", 1, la=.35)
    nx_ = max(2, round(3 * REP)); p = fw / nx_; rh = p * 1.15; nr = max(1, round(fh / rh)); rh = fh / nr; trunk, leafc = pick("wine", "indigo"), turn(["green", "teal", "olive"])
    CY = [(0, 0), (.15, .32), (.35, .5), (.6, .46), (.85, .3), (1, .22)]
    for r in range(nr):
        foot = fy1 - r * rh - rh * .06; hgt = rh * .84
        for i in range(nx_):
            x = fx0 + (i + .5) * p; kind = (i + r) % 2
            with group(x, foot - hgt / 2, hgt / 2):
                if kind == 0:                                         # the willow
                    topy = foot - hgt * .86; wcurve([(x, foot), (x, topy)], p * .085 * LET, trunk, 2, gap=.04, space=.3)
                    for s in (1, -1):
                        for k in range(4):
                            sx0 = x + s * p * .02; sy0 = topy + k * hgt * .08; ex = x + s * p * (.16 + .085 * k); ey = sy0 + hgt * (.4 + .08 * k)
                            pts = [(sx0 + (ex - sx0) * u ** .55, sy0 - hgt * .12 * math.sin(PI * u * .8) + (ey - sy0) * u ** 2.2) for u in np.linspace(0, 1, 16)]
                            wcurve(pts, p * .05 * LET, leafc[k % len(leafc)], 3, gap=.04, space=.3)
                    rose(x, topy - p * .07, p * .07, "red", 3)
                else:                                                 # the cypress
                    H_ = hgt * .95; W_ = p * .2; top = foot - H_
                    shape = [(x, top)] + [(x + w * W_, top + v * H_) for v, w in CY[1:]] + [(x - w * W_, top + v * H_) for v, w in reversed(CY[1:])]
                    paint(leafc[0], polyp(shape), 2); wcurve([(x, top + H_ * .12), (x, foot - H_ * .04)], W_ * .34 * LET, "gold", 3, gap=.04, space=.3)
            rose(x + p * .5, foot - hgt * .12, p * .075 * min(MOT, 1.2), ("red", "indigo", "rose")[(i + r) % 3], 3) if i < nx_ - 1 else None
        paint(trunk, rect(fx0, foot + rh * .02, fx1, foot + rh * .02 + 3), 1) if r > 0 else None
    borders(SPEC)

# ================================================================ symbols made of letters, and typographic carpets (1.6)
def _sp(cx, cy, R, pts, rot=0.0):
    c, s = math.cos(rot), math.sin(rot); return [(cx + (x * c - y * s) * R, cy + (x * s + y * c) * R) for x, y in pts]
def _spiral(x0, y0, r0, r1, a0, turns, d, n=40): return [(x0 + (r0 + (r1 - r0) * t) * math.cos(a0 + d * 2 * PI * turns * t), y0 + (r0 + (r1 - r0) * t) * math.sin(a0 + d * 2 * PI * turns * t)) for t in np.linspace(0, 1, n)]
def _bow(p, q, b, n=14):
    """the path from p to q bent by b (a share of its length) to its left"""
    L = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0; nx_, ny_ = -(q[1] - p[1]) / L, (q[0] - p[0]) / L
    return [(p[0] + (q[0] - p[0]) * u + nx_ * b * L * math.sin(PI * u), p[1] + (q[1] - p[1]) * u + ny_ * b * L * math.sin(PI * u)) for u in np.linspace(0, 1, n)]
def _w(pts, R, c, lv, k=.13, nw=None): return wcurve(pts, R * k * LET, c, lv, nw=nw, gap=.04, space=.35)
def _ln(cx, cy, R, a, b, c, lv, k=.13, bend=0.0, rot=0.0):
    p, q = _sp(cx, cy, R, [a, b], rot); _w(_bow(p, q, bend) if bend else [p, q], R, c, lv, k)

def thin_eye(cx, cy, R, c, c2, lv, rot=0.0):
    """göz, the eye: a lozenge in a lozenge, a star of the word for the pupil; it turns the evil eye back"""
    wpoly(_sp(cx, cy, R, [(0, -.72), (1, 0), (0, .72), (-1, 0)], rot), R * .15 * LET, c, lv); wpoly(_sp(cx, cy, R, [(0, -.42), (.58, 0), (0, .42), (-.58, 0)], rot), R * .1 * LET, c2, lv); rose(cx, cy, R * .24, c, lv + 1)
def thin_elibelinde(cx, cy, R, c, c2, lv, rot=0.0):
    """elibelinde, hands on hips: the mother, a head, arms bent to the waist, a wide skirt"""
    hx, hy = _sp(cx, cy, R, [(0, -.72)], rot)[0]; rose(hx, hy, R * .22, c2, lv + 1)
    _ln(cx, cy, R, (-.48, -.42), (.48, -.42), c, lv, .12, rot=rot)
    for s in (1, -1): _ln(cx, cy, R, (s * .48, -.42), (s * .78, 0), c, lv, .12, rot=rot); _ln(cx, cy, R, (s * .78, 0), (s * .22, .08), c, lv, .12, rot=rot)
    wpoly(_sp(cx, cy, R, [(0, .02), (.6, .9), (-.6, .9)], rot), R * .12 * LET, c, lv)
def thin_ramhorn(cx, cy, R, c, c2, lv, rot=0.0):
    """koçboynuzu, the ram's horn: strength; a stem, and from both its ends two horns curling out"""
    _ln(cx, cy, R, (0, -.85), (0, .85), c, lv, .13, rot=rot)
    for sy in (-1, 1):
        for sx in (-1, 1):
            pts = [(sx * (.0 + .5 * t ** .8) + sx * .32 * math.sin(PI * 1.6 * t) * t, sy * (.55 - .7 * t + .38 * (1 - math.cos(PI * 1.6 * t)) * t)) for t in np.linspace(0, 1, 30)]
            _w(_sp(cx, cy, R, pts, rot), R, c2, lv, .11)
def thin_scorpion(cx, cy, R, c, c2, lv, rot=0.0):
    """akrep, the scorpion: a body, two claws, legs, a tail that curls up; it keeps the scorpion away"""
    _ln(cx, cy, R, (0, -.55), (0, .35), c, lv, .13, rot=rot)
    for s in (1, -1):
        _ln(cx, cy, R, (0, -.55), (s * .62, -.78), c2, lv, .1, bend=s * .3, rot=rot)
        for k in range(3): yk = -.3 + k * .24; _ln(cx, cy, R, (0, yk), (s * .62, yk + .16), c, lv, .09, rot=rot)
    tail = [(.28 * math.sin(PI * 1.5 * t), .35 + .55 * t - .25 * t * t) for t in np.linspace(0, 1, 18)]; _w(_sp(cx, cy, R, tail, rot), R, c2, lv, .1)
def thin_amulet(cx, cy, R, c, c2, lv, rot=0.0):
    """muska, the amulet: a triangle that holds a charm, three pendants hanging from it"""
    wpoly(_sp(cx, cy, R, [(0, -.85), (.82, .38), (-.82, .38)], rot), R * .14 * LET, c, lv)
    for x in (-.5, 0, .5): _ln(cx, cy, R, (x, .4), (x, .82), c2, lv, .09, rot=rot); px, py = _sp(cx, cy, R, [(x, .9)], rot)[0]; rose(px, py, R * .1, c2, lv + 1)
    px, py = _sp(cx, cy, R, [(0, .05)], rot)[0]; rose(px, py, R * .2, c2, lv + 1)
def thin_wolftrack(cx, cy, R, c, c2, lv, rot=0.0):
    """kurt izi, the wolf's track: a pad and four claws; it keeps the wolf from the flock"""
    rose(cx, cy, R * .3, c, lv + 1)
    for a in (45, 135, 225, 315):
        r_ = math.radians(a); ux, uy = math.cos(r_), math.sin(r_); _ln(cx, cy, R, (ux * .4, uy * .4), (ux * .9, uy * .9), c2, lv, .11, bend=.25, rot=rot)
def thin_burdock(cx, cy, R, c, c2, lv, rot=0.0):
    """pıtrak, the burdock: a burr that clings, a cross with a flower at every end; plenty"""
    rose(cx, cy, R * .22, c, lv + 1)
    for a in (0, 90, 180, 270):
        r_ = math.radians(a); ux, uy = math.cos(r_), math.sin(r_); _ln(cx, cy, R, (ux * .28, uy * .28), (ux * .74, uy * .74), c, lv, .12, rot=rot)
        px, py = _sp(cx, cy, R, [(ux * .86, uy * .86)], rot)[0]; rose(px, py, R * .14, c2, lv + 1)
def thin_hamsa(cx, cy, R, c, c2, lv, rot=0.0):
    """the hamsa, the hand: five fingers, each a word standing up, the two outer ones turned out like thumbs; a palm that is
    the word bowed under them; an eye in the palm"""
    for x, top in ((-.34, -.86), (0, -1.0), (.34, -.86)): _ln(cx, cy, R, (x, .08), (x, top), c, lv, .15, rot=rot)
    for s in (1, -1): _ln(cx, cy, R, (s * .6, .02), (s * .95, -.5), c, lv, .14, bend=s * .12, rot=rot)
    _w(_sp(cx, cy, R, _bow((.62, .08), (-.62, .08), -.55, 24), rot), R, c, lv, .14)
    ex, ey = _sp(cx, cy, R, [(0, .3)], rot)[0]; s_eye(ex, ey, R * .3, c2, c, lv + 1, rot)
def thin_pomegranate(cx, cy, R, c, c2, lv, rot=0.0):
    """nar, the pomegranate: a round fruit of the word, a crown of three, seeds at its heart; fertility"""
    px, py = _sp(cx, cy, R, [(0, .15)], rot)[0]; ring(px, py, R * .62, R * .2 * LET, 8, c, lv); rose(px, py, R * .32, c2, lv + 1)
    for x, y in ((-.34, -.95), (0, -1.02), (.34, -.95)): _ln(cx, cy, R, (0, -.45), (x, y), c2, lv, .13, rot=rot)
def thin_bird(cx, cy, R, c, c2, lv, rot=0.0):
    """kuş, the bird: a body bowed, a wing, a fanned tail, a star for the head; joy, the soul"""
    _w(_sp(cx, cy, R, _bow((-.8, .15), (.48, -.05), -.32), rot), R, c, lv, .17)
    _w(_sp(cx, cy, R, _bow((-.35, .02), (.28, -.1), .7), rot), R, c2, lv, .14)
    for y in (-.3, .15, .55): _ln(cx, cy, R, (-.8, .15), (-1.05, y), c, lv, .11, rot=rot)
    hx, hy = _sp(cx, cy, R, [(.64, -.2)], rot)[0]; rose(hx, hy, R * .17, c2, lv + 1)
def thin_fish(cx, cy, R, c, c2, lv, rot=0.0):
    """balık, the fish: two bows of the word that meet, a tail, an eye"""
    _w(_sp(cx, cy, R, _bow((-.55, 0), (.75, 0), .32), rot), R, c, lv, .12); _w(_sp(cx, cy, R, _bow((-.55, 0), (.75, 0), -.32), rot), R, c, lv, .12)
    for y in (-.42, .42): _ln(cx, cy, R, (-.55, 0), (-.98, y), c2, lv, .09, rot=rot)
    ex, ey = _sp(cx, cy, R, [(.42, -.06)], rot)[0]; rose(ex, ey, R * .11, c2, lv + 1)
def thin_snake(cx, cy, R, c, c2, lv, rot=0.0):
    """yılan, the snake: the word waving, a star for the head; it guards"""
    _w(_sp(cx, cy, R, [(-1 + 1.8 * t, .34 * math.sin(PI * 2 * t)) for t in np.linspace(0, 1, 40)], rot), R, c, lv, .12)
    hx, hy = _sp(cx, cy, R, [(.88, 0)], rot)[0]; rose(hx, hy, R * .14, c2, lv + 1)
def thin_hook(cx, cy, R, c, c2, lv, rot=0.0):
    """çengel, the hook: two hooks back to back; protection"""
    for s in (1, -1): _w(_sp(cx, cy, R, _spiral(s * .3, -s * .3, .05, .5, (PI if s > 0 else 0), .8, 1), rot), R, (c, c2)[s > 0], lv, .11)
    _ln(cx, cy, R, (-.3, .3), (.3, -.3), c, lv, .1, rot=rot)
def thin_tree(cx, cy, R, c, c2, lv, rot=0.0):
    """hayat ağacı, the tree of life: a trunk and three pairs of boughs reaching up, a flower at the top"""
    _ln(cx, cy, R, (0, .92), (0, -.62), c, lv, .13, rot=rot)
    for k, y in enumerate((.45, .05, -.32)):
        for s in (1, -1): _ln(cx, cy, R, (0, y), (s * (.82 - .18 * k), y - .42), c2, lv, .1, bend=-s * .15, rot=rot)
    tx, ty = _sp(cx, cy, R, [(0, -.8)], rot)[0]; rose(tx, ty, R * .18, c2, lv + 1)
def thin_water(cx, cy, R, c, c2, lv, rot=0.0):
    """su yolu, the water's way: two lines that zigzag together; life, plenty"""
    for k, (y, cc) in enumerate(((-.3, c), (.3, c2))): _w(_sp(cx, cy, R, [(-1 + .5 * i, y + (.3 if i % 2 else -.3)) for i in range(5)], rot), R, cc, lv, .11)
def thin_star(cx, cy, R, c, c2, lv, rot=0.0):
    """yıldız, the star: eight points, the word along every side, a star of the word at its heart; happiness"""
    pts = [((.95 if i % 2 == 0 else .52) * math.cos(-PI / 2 + i * PI / 8 + rot), (.95 if i % 2 == 0 else .52) * math.sin(-PI / 2 + i * PI / 8 + rot)) for i in range(16)]
    wpoly(_sp(cx, cy, R, pts), R * .085 * LET, c, lv); rose(cx, cy, R * .34, c2, lv + 1)
def thin_comb(cx, cy, R, c, c2, lv, rot=0.0):
    """tarak, the comb: a back and five teeth; a wish to marry, a birth"""
    _ln(cx, cy, R, (-.85, -.45), (.85, -.45), c, lv, .13, rot=rot)
    for x in (-.8, -.4, 0, .4, .8): _ln(cx, cy, R, (x, -.4), (x, .85), c2, lv, .1, rot=rot)
def thin_earring(cx, cy, R, c, c2, lv, rot=0.0):
    """küpe, the earring: a ring, a drop, three threads; the daughter who will marry"""
    rx, ry = _sp(cx, cy, R, [(0, -.72)], rot)[0]; rose(rx, ry, R * .2, c2, lv + 1)
    wpoly(_sp(cx, cy, R, [(0, -.45), (.45, .1), (0, .6), (-.45, .1)], rot), R * .1 * LET, c, lv)
    for x in (-.25, 0, .25): _ln(cx, cy, R, (x, .62), (x * 1.6, .98), c2, lv, .08, rot=rot)

# the eighteen signs, each filled by the word: the letters bend until they are the sign (2.0)
def _bd(cx, cy, R, pts, w, c, lv, rot=0.0, nw=1): wband(_sp(cx, cy, R, pts, rot), (lambda t: w(t) * R) if callable(w) else w * R, c, lv, nw)
def _ro(cx, cy, R, x, y, r, c, lv, rot=0.0): px, py = _sp(cx, cy, R, [(x, y)], rot)[0]; rose(px, py, r * R, c, lv)
def _sh(cx, cy, R, pts, c, lv, rows=None, split=None): wshape(_sp(cx, cy, R, pts), c, lv, rows, split=split)
_arc = lambda x, y, r, a0, a1, n=24: [(x + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), y + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
_lens = lambda m, e=.12: (lambda t: e + (m - e) * np.sin(PI * np.asarray(t)) ** .8)
def s_eye(cx, cy, R, c, c2, lv, rot=0.0):
    """göz, the eye: two lids that are the word, bowed to each other, and a star of the word for the pupil; it turns the evil eye back"""
    for s in (1, -1): _bd(cx, cy, R, [(1.0 - 2.0 * u, -s * .62 * math.sin(PI * u) ** .9) for u in np.linspace(0, 1, 40)], _lens(.36), c, lv, rot)
    rose(cx, cy, R * .4, c2, lv + 1)
def s_elibelinde(cx, cy, R, c, c2, lv, rot=0.0):
    """elibelinde, hands on hips: the mother. a head, two arms bent to the waist, a wide skirt filled by the word"""
    _ro(cx, cy, R, 0, -.74, .26, c2, lv + 1, rot); k = math.cos(rot)
    for s in (1, -1): _bd(cx, cy, R, [(s * .06, -.4), (s * .5, -.42), (s * .84, -.12), (s * .74, .14), (s * .3, .1)], .24, c2, lv, rot)
    _sh(cx, cy, R, [(x * k, y * k) for x, y in ((-.2, -.18), (.2, -.18), (.9, .95), (-.9, .95))], c, lv)
def s_ramhorn(cx, cy, R, c, c2, lv, rot=0.0):
    """koçboynuzu, the ram's horn: strength. a stem, and from both its ends two horns that narrow as they curl"""
    _bd(cx, cy, R, [(0, -.62), (0, .62)], .26, c, lv, rot)
    for sy in (-1, 1):
        for sx in (-1, 1): _bd(cx, cy, R, [(sx * (.15 + .4 + (.42 - .3 * t) * math.cos(PI + PI * 1.75 * t)), sy * (.56 + (.42 - .3 * t) * -math.sin(PI + PI * 1.75 * t) * -1)) for t in np.linspace(0, 1, 40)], lambda t: .3 - .17 * np.asarray(t), c2, lv, rot)
def s_scorpion(cx, cy, R, c, c2, lv, rot=0.0):
    """akrep, the scorpion: a body, two claws, six legs, a tail that curls up; it keeps the scorpion away"""
    _sh(cx, cy, R, [(x, y - .12 * math.cos(rot)) for x, y in oval_pts(0, 0, .3, .46, 40)], c, lv)
    for s in (1, -1):
        _bd(cx, cy, R, [(s * .16, -.5), (s * .5, -.56), (s * .72, -.78), (s * .5, -.98)], lambda t: .14 + .12 * np.sin(PI * np.asarray(t)), c2, lv, rot)
        for k in range(3): y = -.3 + k * .24; _bd(cx, cy, R, [(s * .34, y), (s * .66, y - .06), (s * .92, y + .16)], .13, c, lv, rot)
    _bd(cx, cy, R, [(0, .4), (.06, .66), (.3, .86), (.56, .72), (.5, .46)], lambda t: .26 - .13 * np.asarray(t), c2, lv, rot)
def s_amulet(cx, cy, R, c, c2, lv, rot=0.0):
    """muska, the amulet: a triangle filled by the word, three pendants hanging from it"""
    k = math.cos(rot); _sh(cx, cy, R, [(x * k, y * k) for x, y in ((-.1, -.95), (.1, -.95), (.98, .36), (-.98, .36))], c, lv)
    for x in (-.62, 0, .62): _ro(cx, cy, R, x, .68, .25, c2, lv + 1, rot)
def s_wolftrack(cx, cy, R, c, c2, lv, rot=0.0):
    """kurt izi, the wolf's track: a pad and four claws; it keeps the wolf from the flock"""
    rose(cx, cy, R * .42, c, lv + 1)
    for a in (45, 135, 225, 315): r_ = math.radians(a); ux, uy = math.cos(r_), math.sin(r_); _bd(cx, cy, R, [(ux * .42, uy * .42), (ux * 1.16, uy * 1.16)], taper(.3, .42, .1, .3), c2, lv, rot)
def s_burdock(cx, cy, R, c, c2, lv, rot=0.0):
    """pıtrak, the burdock: a burr that clings, four arms with a flower at every end; plenty"""
    rose(cx, cy, R * .28, c2, lv + 1)
    for a in (0, 90, 180, 270): r_ = math.radians(a); ux, uy = math.cos(r_), math.sin(r_); _bd(cx, cy, R, [(ux * .26, uy * .26), (ux * .98, uy * .98)], lambda t: .16 + .28 * np.asarray(t), c, lv, rot)
    for a in (45, 135, 225, 315): r_ = math.radians(a); _ro(cx, cy, R, .66 * math.cos(r_), .66 * math.sin(r_), .24, c2, lv + 1, rot)
def s_hamsa(cx, cy, R, c, c2, lv, rot=0.0):
    """the hamsa, the hand: a palm filled by the word, five fingers, each the word read down from its tip; it keeps from harm"""
    for x, top, w in ((-.37, -.86, .3), (0, -1.02, .32), (.37, -.86, .3)): _bd(cx, cy, R, [(x, top), (x, -.02)], lambda t, w=w: w * (.62 + .38 * np.minimum(1, np.asarray(t) * 6)), c, lv, rot)
    for s in (1, -1): _bd(cx, cy, R, [(s * 1.02, -.42), (s * .98, -.1), (s * .84, .18), (s * .62, .42)], lambda t: .2 + .12 * np.asarray(t), c, lv, rot)
    k = math.cos(rot); _sh(cx, cy, R, [(x * k, y * k) for x, y in [(-.54, .05), (.54, .05)] + [(.54 * math.cos(a), .34 + .68 * math.sin(a)) for a in np.linspace(0, PI, 24)]], c2, lv)
def s_pomegranate(cx, cy, R, c, c2, lv, rot=0.0):
    """nar, the pomegranate: a round fruit filled by the word, a crown of three leaves; fertility"""
    _sh(cx, cy, R, oval_pts(0, .22, .78, .74), c, lv)
    for x in (-.34, 0, .34): _bd(cx, cy, R, [(x * 1.25, -1.02), (x * .55, -.52)], taper(.08, .3, .22, .6), c2, lv, rot)
def s_bird(cx, cy, R, c, c2, lv, rot=0.0):
    """kuş, the bird: the word is its body, from the head to a tail that fans out; another word is the raised wing; joy, the soul"""
    f = -1 if abs(rot) > 1 else 1; body = [(1.0, -.5), (.82, -.58), (.6, -.42), (.46, -.1), (.16, .2), (-.3, .3), (-.72, .16), (-1.04, -.1)]
    wband(_smooth([(cx + f * x * R, cy + y * R) for x, y in body]), lambda t: R * np.interp(np.asarray(t) if f > 0 else np.asarray(t), [0, .1, .24, .34, .55, .78, 1], [.05, .3, .3, .42, .62, .34, .74]), c, lv, 1)
    wband(_smooth([(cx + f * x * R, cy + y * R) for x, y in ((.2, -.14), (-.06, -.46), (-.42, -.72), (-.8, -.8))]), lambda t: R * taper(.3, .46, .08, .35)(t), c2, lv + 1, 1)
def s_fish(cx, cy, R, c, c2, lv, rot=0.0):
    """balık, the fish: one word is the whole fish, its first letter the head and its last the tail"""
    _bd(cx, cy, R, [(1.0, 0), (.4, 0), (-.4, 0), (-1.0, 0)], lambda t: np.interp(t, [0, .12, .34, .58, .76, 1], [.16, .62, .92, .62, .24, .98]), c, lv, rot)
def s_snake(cx, cy, R, c, c2, lv, rot=0.0):
    """yılan, the snake: two words winding, broad at the head and fine at the tail; it guards"""
    _bd(cx, cy, R, [(1.0 - 2.0 * t, .42 * math.sin(PI * 2.5 * t)) for t in np.linspace(0, 1, 60)], lambda t: .36 - .24 * np.asarray(t), c, lv, rot, 2)
def s_hook(cx, cy, R, c, c2, lv, rot=0.0):
    """çengel, the hook: two hooks back to back, narrowing as they turn in; protection"""
    for s, cc in ((1, c), (-1, c2)): _bd(cx, cy, R, [(s * (.42 + (.5 - .28 * t) * math.cos(PI + PI * 1.9 * t)), s * (.02 + (.62 - .34 * t) * math.sin(PI + PI * 1.9 * t) + .0)) for t in np.linspace(0, 1, 44)], lambda t: .36 - .18 * np.asarray(t), cc, lv, rot)
def s_tree(cx, cy, R, c, c2, lv, rot=0.0):
    """hayat ağacı, the tree of life: a trunk and three pairs of leafed boughs reaching up, a flower at the top"""
    _bd(cx, cy, R, [(0, -.62), (0, 1.0)], lambda t: .14 + .16 * np.asarray(t), c, lv, rot)
    for k, y in enumerate((.6, .2, -.18)):
        for s in (1, -1): _bd(cx, cy, R, _bow((s * .1, y), (s * (.94 - .2 * k), y - .46), s * .18), taper(.12, .32, .08, .55), c2, lv, rot)
    _ro(cx, cy, R, 0, -.8, .24, c2, lv + 1, rot)
def s_water(cx, cy, R, c, c2, lv, rot=0.0):
    """su yolu, the water's way: two lines that wind together; life, plenty"""
    for y, cc in ((-.34, c), (.34, c2)): _bd(cx, cy, R, [(1 - 2 * t, y + .2 * math.sin(PI * 4 * t)) for t in np.linspace(0, 1, 60)], .34, cc, lv, rot)
def s_star(cx, cy, R, c, c2, lv, rot=0.0):
    """yıldız, the star: eight lozenges round a heart, each the word read outward; happiness"""
    for q in range(8): a = rot + q * PI / 4; wband([(cx + R * .2 * math.cos(a), cy + R * .2 * math.sin(a)), (cx + R * math.cos(a), cy + R * math.sin(a))], lambda t: R * np.interp(t, [0, .5, 1], [.1, .44, .06]), (c, c2)[q % 2], lv, 1)
def s_comb(cx, cy, R, c, c2, lv, rot=0.0):
    """tarak, the comb: a back and five teeth; a wish to marry, a birth"""
    _bd(cx, cy, R, [(.95, -.6), (-.95, -.6)], .5, c, lv, rot)
    for x in (-.78, -.39, 0, .39, .78): _bd(cx, cy, R, [(x, -.28), (x, .95)], lambda t: .3 - .12 * np.asarray(t), c2, lv, rot)
def s_earring(cx, cy, R, c, c2, lv, rot=0.0):
    """küpe, the earring: a ring, a drop filled by the word, three threads; the daughter who will marry"""
    k = math.cos(rot); _ro(cx, cy, R, 0, -.78, .24, c2, lv + 1, rot); _sh(cx, cy, R, [(x * k, y * k) for x, y in ((-.08, -.54), (.08, -.54), (.62, .12), (.36, .5), (-.36, .5), (-.62, .12))], c, lv)
    for x in (-.4, 0, .4): _bd(cx, cy, R, [(x * .7, .54), (x * 1.3, 1.04)], .18, c2, lv, rot)
def _smooth(pts, n=12):
    """a soft line through points (Catmull-Rom)"""
    P = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for a, b, c_, d in zip(P, P[1:], P[2:], P[3:]):
        for t in np.linspace(0, 1, n, endpoint=False): out.append(tuple(.5 * (2 * b[k] + (c_[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c_[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c_[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [tuple(pts[-1])]

LSYMS = [("eye", s_eye, "עין"), ("elibelinde", s_elibelinde, "ידיים במותניים"), ("ramhorn", s_ramhorn, "קרן איל"), ("scorpion", s_scorpion, "עקרב"),
         ("amulet", s_amulet, "קמע"), ("wolftrack", s_wolftrack, "עקבת זאב"), ("burdock", s_burdock, "קוצן"), ("hamsa", s_hamsa, "חמסה"),
         ("pomegranate", s_pomegranate, "רימון"), ("bird", s_bird, "ציפור"), ("fish", s_fish, "דג"), ("snake", s_snake, "נחש"),
         ("hook", s_hook, "וו"), ("tree", s_tree, "עץ"), ("water", s_water, "מים"), ("star", s_star, "כוכב"), ("comb", s_comb, "מסרק"), ("earring", s_earring, "עגיל")]
LSYM = {k: (lambda *a, k=k, f=f, **kw: (f if SHAPED else globals()["thin_" + k])(*a, **kw)) for k, f, _ in LSYMS}
def symbol(name, cx, cy, R, c, c2=None, lv=2, rot=0.0):
    """one of the symbols of the kilims, drawn only with the word: every line of it whole words, every dot a star of the word"""
    with group(cx, cy, R): LSYM[name](cx, cy, R, c, c2 or c, lv, rot)

def letter_paths(ch, cx, cy, cap):
    """the outline of a letter where glyph() would set it: its closed paths"""
    k = cap / CAP; return [[(cx + x * k, cy + (y + lift(ch)) * k) for x, y in sp] for sp in subpaths(ch)]
def inside(px, py, polys):
    """even-odd: which of the points (arrays) lie inside the closed paths"""
    ins = np.zeros(np.shape(px), bool)
    for P in polys:
        P = np.asarray(P); x1, y1 = P[:, 0], P[:, 1]; x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
        for a, b, c_, d in zip(x1, y1, x2, y2):
            if b == d: continue
            hit = ((b > py) != (d > py)) & (px < a + (py - b) * (c_ - a) / (d - b)); ins ^= hit
    return ins
def big_word(b, cap_max, rows=None):
    """where the letters of the word stand when it is set as large as a box takes: [(letter, x, y)], and the size"""
    x0, y0, x1, y1 = b; rows = rows or word_rows(); nr = len(rows); out = []; k = 0
    cap = min(cap_max, (y1 - y0) / nr * .86, min((x1 - x0) * .96 / (sum(gw(c, 1) for c in WORDL[i0:i0 + n]) + .08 * (n - 1)) for i0, n in zip([sum(rows[:r]) for r in range(nr)], rows)))
    for r, n in enumerate(rows):
        seg = WORDL[k:k + n]; cy = y0 + (y1 - y0) * (r + .5) / nr; tot = sum(gw(c, cap) for c in seg) + .08 * cap * (n - 1); px = (x0 + x1) / 2 + tot / 2
        for c in seg: w = gw(c, cap); out.append((c, px - w / 2, cy)); px -= w + .08 * cap
        k += n
    return out, cap
def text_fill(b, nx, colfn, lv, fill=.74, ratio=1.14):
    """the box set with the small word in rows; colfn(x, y) of every letter's middle (arrays) gives its colour or None"""
    x0, y0, x1, y1 = b; nx = max(N, N * round(nx / N)); ny, cw, chh, cells = grid(b, nx, max(1, round((y1 - y0) / ((x1 - x0) / nx * ratio))))
    X = np.array([c[2] + cw / 2 for c in cells]); Y = np.array([c[3] + chh / 2 for c in cells]); cols = colfn(X, Y)
    for (i, j, x, y, ch), c in zip(cells, cols):
        if c is None: continue
        if isinstance(c, tuple): paint(c[0], cl(ch, x, y, cw, chh, fill), lv, c[1])
        else: paint(c, cl(ch, x, y, cw, chh, fill), lv)

def t_symbols():
    """the symbol sheet: the signs of the Anatolian kilims, each in its own compartment, as a weaver keeps them. every sign is
    drawn only with the word: the eye, the mother with hands on hips, the ram's horn, the scorpion, the amulet, the wolf's
    track, the burdock, the hand, the pomegranate, the bird, the fish, the snake, the hook, the tree, the water, the star,
    the comb and the earring"""
    SPEC = [("line", 4, "indigo"), ("micro", 16, "red", "gold"), ("line", 3, "indigo"), ("main", 70, rose_band("ivory", ["red", "indigo", "green"])), ("line", 3, "indigo"), ("micro", 16, "indigo", "gold"), ("line", 3, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); paint("ivory", rect(*fb), 0)
    n = len(LSYMS); nc = max(3, round(4 * REP ** .5)); nr = max(1, math.ceil(n / nc)); cw, chh = fw / nc, fh / nr
    G = turn([("red", "ivory", "gold"), ("indigo", "gold", "ivory"), ("green", "ivory", "gold"), ("cream", "red", "indigo"), ("wine", "gold", "sky"), ("teal", "ivory", "gold")])
    for q in range(nc * nr):
        r, i = divmod(q, nc); x0, y0 = fx1 - (i + 1) * cw, fy0 + r * chh; gc, c1, c2 = G[(r * 2 + i) % len(G)]
        paint(gc, rect(x0 + 3, y0 + 3, x0 + cw - 3, y0 + chh - 3), 1); frame("gold" if gc != "cream" else "indigo", x0 + 8, y0 + 8, x0 + cw - 8, y0 + chh - 8, 2.4, 2)
        symbol(LSYMS[q % n][0], x0 + cw / 2, y0 + chh / 2, min(cw, chh) * .36 * min(MOT, 1.2), c1, c2, 3)
    borders(SPEC)

def t_anatolia():
    """the kilim of Anatolia: bands across, and in every band one of its signs over and over, so the bands are sentences of
    signs: the mother, the ram's horn, the eye, the scorpion, the amulet, the burdock. between the bands, rules of the word"""
    SPEC = [("line", 5, "indigo"), ("micro", 17, "red", "ivory"), ("line", 4, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); order = turn(["elibelinde", "ramhorn", "eye", "scorpion", "amulet", "burdock", "wolftrack", "hook", "star"])
    nb = max(3, round(6 * REP * fh / 1100)); bh = fh / nb; pal = turn([("red", "ivory", "gold"), ("indigo", "gold", "rose"), ("ivory", "red", "indigo"), ("green", "ivory", "gold"), ("gold", "indigo", "red"), ("wine", "sky", "ivory")])
    for k in range(nb):
        y = fy0 + k * bh; gc, c1, c2 = pal[k % len(pal)]; paint(gc, rect(fx0, y, fx1, y + bh, 1.0, 10), 0, rad(cxm, y + bh / 2, fw * .62, 1.0, .82))
        R = bh * .36 * min(MOT, 1.2); m = max(2, int(fw / (R * 2.5))); sym = order[k % len(order)]
        for i in range(m): symbol(sym, fx0 + fw * (i + .5) / m, y + bh / 2, R, c1, c2, 2, rot=0.0 if (i % 2 == 0 or sym in ("eye", "star", "burdock", "wolftrack")) else PI)
        if k: wcurve([(fx1 - 8, y), (fx0 + 8, y)], min(9.0, bh * .08) * LET, "indigo" if gc != "indigo" else "gold", 1, gap=.05, space=.4)
    borders(SPEC)

def t_hamsa():
    """the amulet carpet: hands in staggered rows, each with an eye in its palm, the word drawn round every finger; eyes
    between them and a border of eyes. turquoise and indigo, the colours that turn the eye back"""
    def eyes(x0, y0, x1, y1, t, lv):
        frame("indigo", x0, y0, x1, y1, t, lv); cells, corners = sides(x0, y0, x1, y1, t, t * 1.3)
        for x, y, w, h, i in cells: s_eye(x + w / 2, y + h / 2, min(w, h) * .44, ("sky", "gold")[i % 2], "ivory", lv + 1)
        for x, y, w, h in corners: rose(x + w / 2, y + h / 2, t * .4, "gold", lv + 1)
    SPEC = plain_spec(eyes, 74, ln="gold", g1=("indigo", "sky"), g2=("sky", "indigo"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(pick("teal", "sky", "indigo"), 221, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~blue", 1, la=.5)
    nx_ = max(1, round(2 * REP)); p = fw / nx_; q = p * .86; nr = max(1, round(fh / q)); q = fh / nr; hc = turn(["ivory", "gold", "indigo", "red"])
    for r in range(nr):
        for i in range(nx_ + 1):
            x = fx0 + (i + (.5 if r % 2 == 0 else 0)) * p; y = fy0 + (r + .5) * q
            if fx0 + p * .3 < x < fx1 - p * .3: symbol("hamsa", x, y, min(p, q) * .44 * min(MOT, 1.1), hc[(i + r) % 2], hc[2 + (i + r) % 2], 2)
            ex = x + p * .5
            if not SHAPED and fx0 + p * .2 < ex < fx1 - p * .2: LSYM["eye"](ex, y, p * .13, "gold", "ivory", 2)
    borders(SPEC)

def t_pomegranate():
    """the pomegranate carpet of Khotan: trees grow from vases at the foot, each a stem of the word winding up, heavy with
    pomegranates to both sides; a fret border"""
    SPEC = [("line", 4, "navy"), ("micro", 15, "gold", "navy"), ("line", 3, "navy"), ("main", 78, fret_band("navy", "gold", "red")), ("line", 3, "navy"), ("micro", 15, "red", "gold"), ("line", 3, "navy")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); fc = pick("amber", "red", "indigo"); ground(fb, tone(fc, 231, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~wine" if fc != "indigo" else "~blue", 1, la=.5)
    nt = max(1, round(3 * REP)); p = fw / nt; fruit = turn(["red", "wine", "rose"]) if fc != "red" else turn(["gold", "ivory", "sky"]); stem = "navy" if fc != "indigo" else "gold"
    VP = [(0, .3), (.07, .24), (.18, .3), (.42, .5), (.66, .46), (.86, .22), (.95, .2), (1, .3)]
    for i in range(nt):
        x = fx0 + (i + .5) * p; Hv = min(p * .5, fh * .12); top = fy1 - 12 - Hv
        shape = [(x + w * Hv * .9, top + v * Hv) for v, w in VP] + [(x - w * Hv * .9, top + v * Hv) for v, w in reversed(VP)]
        paint("gold", polyp(shape), 2); paint("navy" if fc != "indigo" else "red", polyp(_about(shape, x, top + Hv * .55, .86)), 3); rose(x, top + Hv * .56, Hv * .2, "gold", 4)
        ys = np.linspace(top - 4, fy0 + 30, 60); path = [(x + p * .12 * math.sin((top - y) / (p * .55) * PI), y) for y in ys]; wcurve(path, p * .06 * LET, stem, 2, gap=.04, space=.3)
        nf = max(2, int((top - fy0) / (p * .55))); R = min(p * .24, (top - fy0) / nf * .5) * min(MOT, 1.2)
        for k in range(nf):
            y = top - (k + .6) * (top - fy0 - 20) / nf; s = 1 if k % 2 else -1; px0 = x + p * .12 * math.sin((top - y) / (p * .55) * PI)
            wcurve([(px0, y), (px0 + s * p * .2, y - R * .3)], R * .2 * LET, stem, 2, nw=1); symbol("pomegranate", px0 + s * p * .27, y - R * .55, R, fruit[k % len(fruit)], "gold", 3)
    borders(SPEC)

def t_birdushak():
    """the 'bird' Ushak: a white ground and a lattice of leaves that read as birds. here they are birds: one word is a bird's
    body from head to tail, another its wing; two by two they face each other over a star of the word, row over row without end"""
    SPEC = plain_spec(cartouche_band("red", [("ivory", "indigo"), ("indigo", "gold")], "gold", ("gold", "indigo"), ("gold", "red")), 84, g1=("indigo", "gold"), g2=("red", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone("cream", 241, fy0, fy1), round(fh / 18)); lattice(fb, 44, None, "~gold", 1, la=.3)
    nr = max(2, round(fh / (fw * .27) * REP ** .5)); q = fh / nr; bc = turn([("red", "indigo"), ("indigo", "red"), ("green", "wine")]); R = min(q * .56, fw * .121) * min(MOT, 1.1)
    for j in range(nr):
        y = fy0 + (j + .5) * q; c1, c2 = bc[j % len(bc)]
        for side in (-1, 1):
            x = cxm + side * fw * .255
            for s in (1, -1): symbol("bird", x - s * R * 1.13, y + R * .12, R * .9, c1 if s * side > 0 else c2, "gold" if c1 != "gold" else "red", 2, 0.0 if s > 0 else PI)          # two birds face to face
            rose(x, y + R * .5, R * .2, c2, 3)
        if not SHAPED: rose(cxm, y, R * .3, c2, 2)
    borders(SPEC)

def t_micrography():
    """the micrography carpet page of the Hebrew Bibles, where the scribe drew carpets with writing too small to read: the
    word large across the middle, every letter drawn only by the small word running round its outline, its inside written
    over faintly; round it rings of the small word, and a frame of it"""
    SPEC = [("line", 4, "wine"), ("micro", 14, "cream", "wine"), ("line", 3, "wine"), ("main", 56, rose_band("cream", ["wine", "indigo", "gold"])), ("line", 3, "wine"), ("micro", 14, "cream", "indigo"), ("line", 3, "wine")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); paint(tone("cream", 251, fy0, fy1), rect(*fb), 0)
    ink, ink2 = pick("indigo", "wine", "navy"), pick("wine", "indigo", "green")
    for k in range(int(min(fw, fh) / 2 / 26)):                                            # rings of the small word, round and round to the edge
        r = 20 + k * 26
        if r < min(fw, fh) / 2 - 8: ring(cxm, cym, r, 11 * LET, max(1, int(2 * PI * r / (11 * (WSUM + .4)))), ("~" + ink) if k % 2 else ("~" + ink2), 1)
    for x, y in ((fx0, fy0), (fx1, fy0), (fx0, fy1), (fx1, fy1)):
        for k in range(4): wcurve(arc(x, y, 60 + 22 * k, 0, 360, 60), 10 * LET, ink2, 2, gap=.04, space=.3)
    box_ = (fx0 + fw * .07, cym - fh * .24, fx1 - fw * .07, cym + fh * .24); places, cap = big_word(box_, fh * .4 * LET)
    polys = []
    for ch, x, y in places: polys += letter_paths(ch, x, y, cap)
    pad = 12; paint("cream", rect(box_[0] - pad, box_[1] - pad, box_[2] + pad, box_[3] + pad), 2); frame(ink, box_[0] - pad, box_[1] - pad, box_[2] + pad, box_[3] + pad, 2.2, 3)
    text_fill(box_, 60 * DENS, lambda X, Y: [((ink2, .5) if v else None) for v in inside(X, Y, polys)], 3)
    m = max(7.0, cap * .055) * LET
    for P in polys: wcurve(list(P) + [P[0]], m, ink, 4, gap=.03, space=.25)                # every outline written round with the small word
    borders(SPEC)

def t_giant():
    """the word, large: the word as big as the field takes, and every great letter made of the small word, rows of it in
    the letter's colour, as a carpet is made of knots; round them the same small word, tone on tone"""
    SPEC = plain_spec(main_band("indigo", ["gold", "ivory", "rose"], ("red", "ivory"), capk=.56, pitch=.98), 76, g1=("red", "gold"), g2=("indigo", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); fc = pick("red", "indigo", "green"); ground(fb, tone(fc, 261, fy0, fy1), round(fh / 18))
    rows_ = [N] if N <= 2 else [math.ceil(N / 2), N - math.ceil(N / 2)] if N <= 6 else [math.ceil(N / 3), math.ceil(N / 3), N - 2 * math.ceil(N / 3)]
    places, cap = big_word((fx0 + 10, fy0 + 10, fx1 - 10, fy1 - 10), fh * .9 * LET, rows_)
    which = []
    for q, (ch, x, y) in enumerate(places): which.append(letter_paths(ch, x, y, cap))
    cols = turn(["gold", "ivory", "sky", "rose"]) if fc != "indigo" else turn(["gold", "ivory", "red", "sky"])
    def colfn(X, Y):
        out = np.full(np.shape(X), None, object)
        for q, P in enumerate(which): out[inside(X, Y, P)] = cols[q % len(cols)]
        return [c if c is not None else ("~" + ("navy" if fc != "indigo" else "blue"), .55) for c in out]
    text_fill((fx0 + 4, fy0 + 4, fx1 - 4, fy1 - 4), 64 * DENS, colfn, 2, fill=.8)
    for q, P in enumerate(which):                                                          # and every great letter written round its outline, so its edge is sharp
        for path in P: wcurve(list(path) + [path[0]], max(7.0, cap * .035) * LET, cols[q % len(cols)], 3, gap=.03, space=.25)
    borders(SPEC)

def t_kufic():
    """square kufic: the field cut into square tiles, and in every tile the word goes round squares inside squares, a side
    to a word, turning as the square kufic of the mosque walls turns; the word as a block at the heart"""
    SPEC = [("line", 4, "indigo"), ("micro", 16, "gold", "indigo"), ("line", 3, "indigo"), ("main", 74, kufic_band("indigo", "gold")), ("line", 3, "indigo"), ("micro", 16, "sky", "indigo"), ("line", 3, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); paint("indigo", rect(*fb), 0)
    nx_ = max(1, round(2 * REP)); s = fw / nx_; ny_ = max(1, round(fh / s)); sy = fh / ny_; pal = turn([("sky", "indigo", "gold"), ("gold", "indigo", "red"), ("ivory", "red", "indigo"), ("red", "gold", "ivory")])
    for j in range(ny_):
        for i in range(nx_):
            x0, y0 = fx0 + i * s, fy0 + j * sy; cx, cy = x0 + s / 2, y0 + sy / 2; gc, c1, c2 = pal[(i + j) % len(pal)]; h = min(s, sy) / 2 - 8
            paint(gc, rect(x0 + 4, y0 + 4, x0 + s - 4, y0 + sy - 4), 1)
            with group(cx, cy, h):
                k = 0; hk = h * .9
                while hk > h * .3:
                    rot = (k % 2) * PI / 4 * 0; sq = [(cx - hk, cy - hk), (cx + hk, cy - hk), (cx + hk, cy + hk), (cx - hk, cy + hk)]
                    wpoly(sq, hk * .2 * LET, (c1, c2)[k % 2], 2); k += 1; hk -= h * .24
                block(cx, cy, hk * .9 * LET, c1, 2)
    borders(SPEC)

def t_spiral():
    """the spiral: one line of the word winding out from the middle of the field to its edges, a colour to every turn; in
    the four corners smaller spirals turning the other way, and the signs of the kilims between"""
    SPEC = plain_spec(crab_band("indigo", ["gold", "sky"], "rose"), 74, g1=("red", "gold"), g2=("indigo", "ivory"))
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(pick("red", "wine", "indigo"), 271, fy0, fy1), round(fh / 18))
    cols = turn(["gold", "ivory", "sky", "rose", "green"]); R = min(fw, fh) * .47; gap = 34 * max(LET, .8); turns = max(2, int(R / gap))
    rose(cxm, cym, 26, cols[0], 3)
    for k in range(turns):
        pts = [(cxm + (34 + gap * (k + t)) * math.cos(-PI / 2 + 2 * PI * t), cym + (34 + gap * (k + t)) * math.sin(-PI / 2 + 2 * PI * t)) for t in np.linspace(0, 1, 90)]
        wband(pts, gap * .78, cols[k % len(cols)], 2, None) if SHAPED else wcurve(pts, gap * .5 * LET, cols[k % len(cols)], 2, gap=.04, space=.3)
    rc = min(fw, fh) * .16; syms = turn(["eye", "star", "burdock", "wolftrack"])
    for q, (x, y) in enumerate(((fx0, fy0), (fx1, fy0), (fx1, fy1), (fx0, fy1))):
        x2, y2 = x + (rc if x == fx0 else -rc) * .9, y + (rc if y == fy0 else -rc) * .9
        symbol(syms[q % len(syms)], x2, y2, rc * .72 * min(MOT, 1.2), cols[(q + 1) % len(cols)], cols[(q + 2) % len(cols)], 4)
    borders(SPEC)

def t_crescendo():
    """the crescendo: rows of the word across the field, small at the top and bottom and growing to the middle, where one row
    is the word as large as it goes, so the type itself swells like a medallion; a colour to every row"""
    SPEC = [("line", 5, "indigo"), ("micro", 17, "gold", "indigo"), ("line", 4, "indigo")]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); fc = pick("ivory", "indigo", "red"); paint(fc, rect(*fb), 0)
    pal = turn(["red", "indigo", "gold", "green", "wine", "sky"] if fc == "ivory" else ["gold", "ivory", "sky", "rose", "amber"]); pal = [c for c in pal if c != fc]
    sizes = []; s = 10.0
    while sum(sizes) * 2 < fh * .95 and len(sizes) < 60: sizes.append(s); s *= 1.0 + .16 * max(REP, .5)
    half = sizes[:-1]; rows = half[::-1] + [sizes[-1]] + half if len(sizes) > 1 else sizes; k_ = fh / (sum(rows) * 1.25)
    y = fy0 + (fh - sum(rows) * 1.25 * k_) / 2
    for q, h in enumerate(rows):
        h *= k_; cap = h * LET; per = max(1, int((fw - 20) / (cap * (WSUM + .4)))); yc = y + h * 1.25 / 2
        wcurve([(fx1 - 10, yc), (fx0 + 10, yc)], cap, pal[q % len(pal)], 2, gap=.06, space=.4); y += h * 1.25
    borders(SPEC)

# ================================================================ the carpet grammar (1.7): a carpet is a field type, a unit, a border and a palette
GRAMMAR_CHOICES = {
    "layout": [("auto", "Dice", "The dice chooses"), ("centred", "Centred", "A great unit in the middle, quarters of it in the corners, pendants above and below"),
               ("lattice", "Lattice", "Lines of the word cross the whole field; a unit where they meet, a small one in every lozenge"),
               ("compartment", "Compartments", "The field cut into framed cells, a unit in each, the grounds in turn"),
               ("repeat", "Endless repeat", "Units in staggered rows without end, cut by the border where they fall"),
               ("directional", "Up and down", "Rows of units standing on stems of the word, from the foot up")],
    "unit": [("auto", "Dice", "The dice chooses"), ("medallion", "Lobed medallion", "A lobed ground, the word in a ring, a star of it at the heart"),
             ("octagon", "Octagon", "An eight-sided ground, the word round it, a star at the heart"), ("star", "Eight-pointed star", "A star ground, the word in a ring"),
             ("lozenge", "Lozenge", "The word along four sides, the word as a block inside"), ("cartouche", "Cartouche", "A long cartouche, the word written whole across it"),
             ("rose", "Star of the word", "The word turned out from a heart, nothing else"), ("symbol", "Symbol", "One of the eighteen signs, drawn with the word")],
    "border": [("auto", "Dice", "The dice chooses"), ("kufic", "Kufic", "The word, letters standing and hanging in turn"), ("crab", "Crab", "Two waving stems of the word, a star at every crossing"),
               ("fret", "Fret", "The Chinese key, the word along every turn"), ("cartouche", "Cartouches", "The word whole in long cartouches"),
               ("letters", "Large letters", "The word all the way round, a letter to a step"), ("stars", "Stars", "Stars of the word one after another")],
    "symbol": [("auto", "Dice", "The dice chooses")] + [(k, k.capitalize(), "") for k, _, _ in LSYMS],
    "palette": [("auto", "Dice", "The dice chooses"), ("madder", "Madder", "Madder red field, indigo border"), ("indigo", "Indigo", "Indigo field, red border"),
                ("ivory", "Ivory", "Pale wool field, red and indigo"), ("apricot", "Apricot", "Apricot field, navy and sky"), ("green", "Green", "Green field, red border"),
                ("wine", "Wine", "Deep wine field, gold and teal")],
}
GRAM_DEFAULT = {k: "auto" for k in GRAMMAR_CHOICES}; GRAM = dict(GRAM_DEFAULT); GRAM_USED = {}
GPAL = {"madder": ("red", "indigo", ["gold", "ivory", "sky", "rose"]), "indigo": ("indigo", "red", ["gold", "ivory", "rose", "sky"]), "ivory": ("cream", "red", ["red", "indigo", "green", "gold"]),
        "apricot": ("amber", "navy", ["navy", "sky", "red", "ivory"]), "green": ("green", "red", ["gold", "ivory", "rose", "red"]), "wine": ("wine", "teal", ["gold", "sky", "ivory", "rose"])}
def gram(key):
    """the grammar's choice for one slot: as set in the panel, or thrown by the dice (seed 0 = the first)"""
    v = GRAM.get(key, "auto")
    return v if v != "auto" else pick(*[c[0] for c in GRAMMAR_CHOICES[key][1:]])
def heart(cx, cy, R, c, lv):
    """the middle of a medallion: the word filling a circle when there is room to read it, a star of it when there is not"""
    if SHAPED and R > 30: wshape(oval_pts(cx, cy, R * .92, R * .92), c, lv)
    else: rose(cx, cy, R, c, lv)
def g_unit(kind, sym, cx, cy, R, c1, c2, fill, lv=3, rot=0.0):
    """one unit of the grammar, about (cx, cy) inside R"""
    with group(cx, cy, R):
        if kind == "medallion":
            paint("gold", blob(cx, cy, lobes(R, LOBE or 12, .1), 128, 2), lv); paint(fill, blob(cx, cy, lobes(R - 5, LOBE or 12, .1), 128, 2), lv + 1)
            ring(cx, cy, R * .74, R * .17 * LET, 8, c1, lv + 2); heart(cx, cy, R * .42, c2, lv + 2)
        elif kind == "octagon":
            paint("gold", blob(cx, cy, poly(R, 8, PI / 8), 64, 2), lv); paint(fill, blob(cx, cy, poly(R - 5, 8, PI / 8), 64, 2), lv + 1)
            ring(cx, cy, R * .68, R * .18 * LET, 8, c1, lv + 2); heart(cx, cy, R * .38, c2, lv + 2)
        elif kind == "star":
            paint("gold", blob(cx, cy, star2(R, 4), 96, 2), lv); paint(fill, blob(cx, cy, star2(R - 6, 4), 96, 2), lv + 1)
            ring(cx, cy, R * .58, R * .16 * LET, 8, c1, lv + 2); heart(cx, cy, R * .32, c2, lv + 2)
        elif kind == "lozenge":
            wpoly([(cx, cy - R), (cx + R * .8, cy), (cx, cy + R), (cx - R * .8, cy)], R * .2 * LET, c1, lv); block(cx, cy, R * .3 * LET, c2, lv)
        elif kind == "cartouche":
            A, B = R, R * .42; nib = lambda th: 1 + 0.22 * np.abs(np.cos(th)) ** 12
            paint("gold", blob(cx, cy, times(oval(A + 5, B + 5, 2.6), nib), 160, 3), lv); paint(fill, blob(cx, cy, times(oval(A, B, 2.6), nib), 160, 3), lv + 1)
            wc = fitcap(2 * A * .74, B * 1.05 * LET, .1)
            for ch, x_, y_ in word_row(cx - A, cx + A, cy, wc, .1): paint(c1, glyph(ch, x_, y_, wc), lv + 2)
        elif kind == "rose": rose(cx, cy, R, c1, lv)
        else: LSYM[sym](cx, cy, R, c1, c2, lv, rot)
def g_border(kind, bg, c1, c2):
    return {"kufic": lambda: kufic_band(bg, c1), "crab": lambda: crab_band(bg, [c1, c2], "gold"), "fret": lambda: fret_band(bg, c1, c2),
            "cartouche": lambda: cartouche_band(bg, [(c1, bg if bg not in (c1, "ivory") else "indigo"), ("ivory", bg)], "gold", ("gold", bg), ("gold", c1)),
            "letters": lambda: main_band(bg, [c1, c2, "ivory"], ("gold", bg), capk=.56, pitch=.98), "stars": lambda: rose_band(bg, [c1, c2, "ivory"])}[kind]()
def t_grammar():
    """the carpet grammar: not a carpet but the way carpets are made. a field type (centred, lattice, compartments, endless
    repeat, up and down), a unit (medallion, octagon, star, lozenge, cartouche, a star of the word, or one of the eighteen
    symbols), a border (kufic, crab, fret, cartouches, large letters, stars) and a palette; each set in the panel or thrown by
    the dice, so the seed throws the structure itself. every line is the word"""
    layout, unit, bord, sym, pal = gram("layout"), gram("unit"), gram("border"), gram("symbol"), gram("palette")
    GRAM_USED.clear(); GRAM_USED.update(layout=layout, unit=unit, border=bord, symbol=sym, palette=pal)          # what was chosen, for the panel and the tests
    fc, bc, acc = GPAL[pal]; acc = turn(acc); c1, c2 = acc[0], acc[1]; fill = bc if bc != fc else "indigo"; lc_ = lc(fc)
    SPEC = [("line", 4, bc), ("micro", 15, acc[2] if acc[2] != bc else "gold", bc), ("line", 3, "gold"), ("main", 78, g_border(bord, bc, acc[0] if acc[0] != bc else "gold", acc[1] if acc[1] != bc else "ivory")),
            ("line", 3, "gold"), ("micro", 15, bc, acc[3] if acc[3] != bc else "gold"), ("line", 3, bc)]
    fb, fx0, fy0, fx1, fy1, cxm, cym, fw, fh = _fb(SPEC); ground(fb, tone(fc, 281, fy0, fy1), round(fh / 18)); lattice(fb, 40, None, "~" + ("navy" if fc != "indigo" else "blue"), 1, la=.5)
    U = lambda x, y, R, k=0, rot=0.0: g_unit(unit, sym, x, y, R, acc[k % 2] if acc[k % 2] != fc else lc_, acc[(k + 1) % 2] if acc[(k + 1) % 2] != fc else lc_, fill if k % 2 == 0 else (acc[2] if acc[2] != fc else "ivory"), 3, rot)
    if layout == "centred":
        R = min(fw, fh) * .3 * min(MOT, 1.15); U(cxm, cym, R)
        for x, y in ((fx0, fy0), (fx1, fy0), (fx0, fy1), (fx1, fy1)): U(x, y, R * .62, 1)
        for sy in (-1, 1):
            py = cym + sy * (R * 1.35 + R * .3)
            if abs(py - cym) + R * .3 < fh / 2 - 10: wcurve([(cxm, cym + sy * R * 1.02), (cxm, py - sy * R * .3)], R * .1 * LET, c2, 2, nw=1); U(cxm, py, R * .28, 1)
        for sx in (-1, 1):
            for sy in (-1, 1): rose(cxm + sx * fw * .34, cym + sy * fh * .2, fw * .05, acc[2] if acc[2] != fc else "ivory", 2)
    elif layout == "lattice":
        nx_ = max(2, round(3 * REP)); p = fw / nx_; ny_ = max(2, round(fh / p)); q = fh / ny_; bend_ = pick(0.0, .09, .14)
        node = lambda i, j: (fx0 + i * p, fy0 + j * q)
        for j in range(-1, ny_ + 2):
            for i in range(-1, nx_ + 2):
                if (i + j) % 2: continue
                for di in (1, -1):
                    a_, b_ = node(i, j), node(i + di, j + 1); mx, my = (a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2
                    if fx0 - p * .3 < mx < fx1 + p * .3 and fy0 - q * .3 < my < fy1 + q * .3:
                        pts = _bow(a_, b_, bend_ * (1 if (i // 2 + j) % 2 else -1), 16)[2:-2]; wcurve(pts, p * .06 * LET, c1, 2, gap=.04, space=.3)
        for j in range(-1, ny_ + 2):
            for i in range(-1, nx_ + 2):
                x, y = node(i, j)
                if fx0 - p * .5 < x < fx1 + p * .5 and fy0 - q * .5 < y < fy1 + q * .5:
                    if (i + j) % 2 == 0: U(x, y, min(p, q) * .26 * min(MOT, 1.2), (i + j) // 2)
                    else: rose(x, y, min(p, q) * .13, c2, 3)
    elif layout == "compartment":
        nc = max(2, round(3 * REP ** .5)); cw = fw / nc; nr = max(1, round(fh / cw)); chh = fh / nr; grounds = [fill, fc if fc != "cream" else "ivory", acc[2] if acc[2] not in (fc,) else "wine"]
        for r in range(nr):
            for i in range(nc):
                x0, y0 = fx1 - (i + 1) * cw, fy0 + r * chh; k = (r + i) % 2
                paint(grounds[(r + i) % 3], rect(x0 + 3, y0 + 3, x0 + cw - 3, y0 + chh - 3), 1); frame("gold", x0 + 8, y0 + 8, x0 + cw - 8, y0 + chh - 8, 2.4, 2)
                g_unit(unit, sym, x0 + cw / 2, y0 + chh / 2, min(cw, chh) * .34 * min(MOT, 1.2), lc(grounds[(r + i) % 3]), "gold", grounds[(r + i + 1) % 3], 3)
    elif layout == "repeat":
        nx_ = max(1, round(2.5 * REP)); p = fw / nx_; q = p * .82; nj = int(fh / q / 2) + 2
        for j in range(-nj, nj + 1):
            for i in range(-nx_, nx_ + 1):
                x, y = cxm + (i + (.5 if j % 2 else 0)) * p, cym + j * q
                if fx0 - p * .5 < x < fx1 + p * .5 and fy0 - q < y < fy1 + q:
                    U(x, y, p * .3 * min(MOT, 1.2), i + j); rose(x + p * .5, y, p * .07, c2, 2)
    else:                                                                                  # up and down: rows on stems, from the foot up
        nx_ = max(2, round(3 * REP)); p = fw / nx_; rh = p * 1.15; nr = max(1, round(fh / rh)); rh = fh / nr
        for r in range(nr):
            foot = fy1 - r * rh - rh * .08
            for i in range(nx_):
                x = fx0 + (i + (.5 if r % 2 == 0 else .5)) * p; R = min(p, rh) * .27 * min(MOT, 1.2); top = foot - rh * .84 + R
                wcurve([(x, foot), (x, top + R * 1.05)], p * .06 * LET, c2, 2, nw=1)
                for s in (1, -1): wcurve(_bow((x, foot - rh * .25), (x + s * p * .3, foot - rh * .45), s * .2, 12), p * .05 * LET, c1, 2, nw=1)
                U(x, top, R, i + r)
            if r: paint(bc, rect(fx0, foot + rh * .06, fx1, foot + rh * .06 + 3), 1)
    borders(SPEC)

CARPETS = [("kashan", "Kashan · medallion", "The city carpet: a round lobed medallion, the word running round it in rings, quarter medallions in the corners", t_kashan, "קאשאן"),
           ("bagh", "Bagh · gardens", "The garden carpet: a garden for every letter; water channels full of the word meet in pools", t_bagh, "גן"),
           ("mihrab", "Mihrab · prayer rug", "A stepped niche, a hanging lamp, columns of the word, an inscription panel", t_mihrab, "מחראב"),
           ("boteh", "Boteh · paisley rows", "Rows of boteh, a letter in each, so every row is the word", t_boteh, "בותה"),
           ("turkmen", "Turkmen · guls", "Rows of quartered guls; every gul holds the word as a block", t_turkmen, "טורקמני"),
           ("kilim", "Kilim · bands", "Flat-woven bands of stepped lozenges, a letter in each lozenge", t_kilim, "קילים"),
           ("suzani", "Suzani · flowers", "Embroidered round flowers on pale cloth, the word in rings; a border of small flowers", t_suzani, "סוזאני"),
           ("mamluk", "Mamluk · wheel", "Red, green and light blue: one great wheel of stars and rings", t_mamluk, "ממלוכי"),
           ("kazak", "Kazak · two medallions", "Two great toothed medallions, half the word in each", t_kazak, "קזאק"),
           ("isfahan", "Isfahan · arabesque", "Vines that coil over a dark field; on every vine flowers that hold the word in order", t_isfahan, "אספהאן"),
           ("heriz", "Heriz · angular medallion", "One great medallion cut in straight lines, ivory spandrels in the corners", t_heriz, "הריז"),
           ("tree", "Tree of life", "A trunk and boughs; a flower with a letter on every bough, so each side reads the word from the top", t_tree, "עץ החיים"),
           ("khesti", "Khesti · tiles", "Square compartments, a letter in each, every row the word; each frames its letter its own way", t_khesti, "משבצות"),
           ("ushak", "Ushak · stars", "Great pointed stars in a pattern without end that the border cuts; every whole star holds the word", t_ushak, "אושאק"),
           ("sampler", "Sampler · motif sheet", "The weaver's sheet of motifs, every motif the word set in an old figure: flower, eye, chain, wheel, star, lamp, four flowers", t_sampler, "מדגם מוטיבים"),
           ("caucasus", "Caucasus · three medallions", "Flat-woven ends, a border that is the word, three hooked medallions with the whole word in each, a field woven with the word", t_caucasus, "קווקזי"),
           ("balkan", "Balkan kilim · panels", "A crenellated border; a column of framed panels down the middle, one letter in each, read from the top", t_balkan, "קילים בלקני"),
           ("moroccan", "Moroccan · lozenges", "Rows of lozenges ringed with chevrons, a letter in each; the word large in a band across the middle", t_moroccan, "מרוקאי"),
           ("gabbeh", "Gabbeh · open field", "The nomad's plain carpet: one deep colour, a few lozenges drawn by the word, small stars of the word", t_gabbeh, "גאבה"),
           ("herati", "Herati · fish", "A net of lozenges without end, each drawn by the word; stars where they meet, the word bent into four fish round each", t_herati, "הראטי"),
           ("pazyryk", "Pazyryk · processions", "The oldest carpet: border inside border, processions of stars and of the word round a small field of squares", t_pazyryk, "פזיריק"),
           ("qashqai", "Qashqai · six sides", "A six-sided field outlined by the word, a lozenge medallion, stars in the corners", t_qashqai, "קשקאי"),
           ("saf", "Saf · many niches", "A row of prayer niches, every arch the word running over it, a letter under each: the niches read the word", t_saf, "סף"),
           ("beni", "Beni Ourain · net", "Ivory wool and a loose dark net of lozenges, every line the word; no border", t_beni, "בני אוראין"),
           ("jajim", "Jajim · stripes", "Bands across, each its own colour and height, the word large in every band", t_jajim, "ג׳אג׳ים"),
           ("navajo", "Navajo · stepped lozenges", "The field set letter by letter; the stepped lozenges are only the colours of the letters", t_navajo, "נאוואחו"),
           ("tiger", "Tiger · Tibet", "A tiger's pelt: every stripe is the word set along it", t_tiger, "נמר"),
           ("aubusson", "Aubusson · wreath", "A pale ground, a round wreath that is the word, flowers of the word about it, sprays in the corners", t_aubusson, "אובוסון"),
           ("ardabil", "Ardabil · lamps", "The shrine carpet of 1539: a sixteen-lobed medallion ringed by pendants that read the word, two lamps hung on chains of the word, a field of scrolling vines", t_ardabil, "ארדביל"),
           ("minakhani", "Mina Khani · two lattices", "A lattice of bowed stems, each the word; a great white flower where they meet, a small one in every lozenge", t_minakhani, "מינא חאני"),
           ("harshang", "Harshang · crabs", "Palmettes in staggered rows, four bent legs of the word reaching from each; a crab border of two waving stems", t_harshang, "חרשנג"),
           ("holbein", "Holbein · octagons", "Rows of octagons tied by straps of the word, small lozenges between; a kufic border that is the word itself", t_holbein, "הולביין"),
           ("lotto", "Lotto · arabesque", "A yellow arabesque on red outlined in blue: crosses of pointed leaves, each leaf the word, and lozenges between", t_lotto, "לוטו"),
           ("compartment", "Star and cartouche", "The field cut into compartments: eight-pointed stars and cartouches in turn, the word written whole across each cartouche", t_compartment, "כוכב וקרטוש"),
           ("vase", "Vase · Kerman", "Rows of vases from the foot up, three stems of the word from each, a palmette and flowers; the stems make the lattice", t_vase, "אגרטל"),
           ("chelaberd", "Chelaberd · eagle Kazak", "Great white sunbursts one above the other, every ray the word, a cross at the heart holding the word", t_chelaberd, "צ׳לברד"),
           ("ningxia", "Ningxia · fret", "An apricot field, a round medallion of the word in rings, a fret in every corner; the border a fret with the word along every turn", t_ningxia, "נינגשיה"),
           ("bidmajnun", "Bid majnun · willows", "Rows of weeping willows and cypresses in turn, every branch the word, stars of the word between", t_bidmajnun, "ערבה בוכייה"),
           ("symbols", "Symbol sheet", "The signs of the Anatolian kilims, one to a compartment, every one drawn only with the word: eye, mother, ram's horn, scorpion, amulet, hand, pomegranate, bird, fish and more", t_symbols, "דף סמלים"),
           ("anatolia", "Anatolian kilim · signs", "Bands across, each a sentence of one sign repeated: the mother, the ram's horn, the eye, the scorpion, the amulet", t_anatolia, "קילים אנטולי"),
           ("hamsa", "Hamsa · amulets", "Hands in staggered rows, the word round every finger and an eye in each palm; a border of eyes", t_hamsa, "חמסה"),
           ("pomegranate", "Pomegranate · Khotan", "Trees from vases, a stem of the word winding up, pomegranates of the word to both sides; a fret border", t_pomegranate, "רימונים"),
           ("birdushak", "Bird Ushak", "A white ground, birds of the word two by two facing each other round a star, a lattice without end", t_birdushak, "אושאק ציפורים"),
           ("micrography", "Micrography · carpet page", "The scribe's carpet page: the word large, every letter drawn only by the small word round its outline; rings of the small word", t_micrography, "מיקרוגרפיה"),
           ("giant", "The word, large", "The word as big as the field, every great letter made of rows of the small word in its colour", t_giant, "המילה בגדול"),
           ("kufic", "Square kufic", "Square tiles, the word round squares inside squares, a side to a word; a kufic border", t_kufic, "כופי מרובע"),
           ("spiral", "Spiral", "One line of the word winding out from the middle, a colour to every turn; signs in the corners", t_spiral, "ספירלה"),
           ("crescendo", "Crescendo", "Rows of the word growing from the edges to the middle, where it is as large as it goes", t_crescendo, "קרשנדו"),
           ("grammar", "Grammar · generated", "Not one carpet but the way carpets are made: a field type, a unit, a border and a palette, set below or thrown by the dice", t_grammar, "דקדוק"),
           ("compose", "Composer · from parts", "Your own carpet put together from parts: border, ground, centre, field pattern, corners, pendants", t_compose, "מרכיב")]
WAYS = [("classic", "Classic", "Madder red and indigo, as designed", {}),
        ("night", "Night", "Red and indigo change places", {"red": "indigo", "indigo": "red", "wine": "navy", "cherry": "indigo"}),
        ("garden", "Garden", "Green takes the place of red", {"red": "green", "green": "red", "wine": "green", "cherry": "green"}),
        ("wine", "Wine", "Deep wine and teal, amber for gold", {"red": "wine", "indigo": "teal", "gold": "amber", "cherry": "wine", "green": "indigo"}),
        ("sea", "Sea", "Teal and plum", {"red": "teal", "indigo": "plum", "teal": "red", "wine": "teal", "cherry": "teal", "green": "navy"})]
FORMATS = {"post": 1350.0, "a3": 1080.0 * 420 / 297, "story": 1920.0}          # design height for a width of 1080; "custom" takes height=
DEFAULTS = dict(border=1.0, guards=2, motif=1.0, letters=1.0, repeat=1.0, outline=1.0, lobes=0, margin=26.0, fringe=49.0, height=1350.0, inks=None, paper=None, knots=0, wool=False, hand=0.5, parts=None, knot_shape="cut", knot_gap=0.06, pile=0.2, wool_depth=1.0, wear=0.0, fade=0.0, chart=False, pure=True, gram=None, typescale=True, shaped=True, fillup=1.0, fibre=0.7)
LIMITS = dict(fibre=(0.0, 1.0), fillup=(0.0, 2.0), border=(0.5, 1.5), guards=(0, 2), motif=(0.6, 1.3), letters=(0.6, 1.3), repeat=(0.5, 3.0), outline=(0.0, 2.5), lobes=(0, 32), margin=(0.0, 140.0), fringe=(0.0, 140.0), knots=(0, 640), hand=(0.0, 1.0), knot_gap=(0.0, 0.45), pile=(0.0, 0.5), wool_depth=(0.0, 1.0), wear=(0.0, 1.0), fade=(0.0, 1.0),
              height=(1350.0, 2400.0), dens=(0.6, 1.6), abr=(0.0, 1.5))
MINLEN, MAXLEN = 2, 10

def check_word(word):
    """why a word cannot be used, or None"""
    word = (word or "").strip().upper()
    if not MINLEN <= len(word) <= MAXLEN: return f"The word must have {MINLEN} to {MAXLEN} letters"
    bad = [c for c in word if c not in PATHS]
    if bad: return "Not in the Haim font: " + " ".join(bad)
    if len({latin(c) for c in word}) > 1: return "One script to a word: Hebrew letters, or Latin letters and figures"
    return None
def make(name="kashan", word="אגאב", fmt="post", seed=0, way="classic", dens=1.0, abr=1.0, **kw):
    """lay out one carpet (nothing touches the scene yet). seed 0 and the default proportions = the carpet exactly as designed;
    any other seed = one throw of the dice. kw: the proportions in DEFAULTS, each kept inside LIMITS"""
    global W, H, X0, X1, Y0, Y1, WORDL, N, WMAX, WSUM, STORY, SEED, DENS, ABR, ROLE, LV, RNG, CHART, FIELD, PURE, BORD, GUARDS, MOT, LET, REP, OUTL, LOBE, MARGIN, FRINGE, INKLIN, PAPERLIN, KNOTS, WOOL, HAND, PARTS, KSHAPE, KGAP, PILE, WDEPTH, WEAR, FADE, GRAM, TYPESC, SHAPED, FILLUP, FIBRE
    word = (word or "").strip().upper(); err = check_word(word)
    if err: raise ValueError(err)
    unknown = set(kw) - set(DEFAULTS)
    if unknown: raise ValueError("Unknown setting: " + ", ".join(sorted(unknown)))
    P = dict(DEFAULTS); P.update(kw); cl_ = lambda k, v: min(max(v, LIMITS[k][0]), LIMITS[k][1])
    fn = {c[0]: c[3] for c in CARPETS}[name]
    BORD, MOT, LET, REP, OUTL = (cl_(k, float(P[k])) for k in ("border", "motif", "letters", "repeat", "outline"))
    PARTS = dict(PART_DEFAULT)
    for k, v in (P["parts"] or {}).items():
        if k not in PART_CHOICES or v not in [c[0] for c in PART_CHOICES[k]]: raise ValueError(f"Unknown part: {k} = {v}")
        PARTS[k] = v
    if P["knot_shape"] not in ("cut", "round", "square"): raise ValueError("Unknown knot shape: " + str(P["knot_shape"]))
    KSHAPE = P["knot_shape"]; KGAP, PILE, WDEPTH, WEAR, FADE = (cl_(k, float(P[k])) for k in ("knot_gap", "pile", "wool_depth", "wear", "fade"))
    KNOTS, WOOL, HAND = int(cl_("knots", P["knots"])), bool(P["wool"]), cl_("hand", float(P["hand"]))
    PURE = bool(P["pure"]); TYPESC = bool(P["typescale"]); WCAPS.clear(); SHAPED = bool(P["shaped"]) and PURE; FILLUP = cl_("fillup", float(P["fillup"])); FIBRE = cl_("fibre", float(P["fibre"]))
    GRAM = dict(GRAM_DEFAULT)
    for k, v in (P["gram"] or {}).items():
        if k not in GRAMMAR_CHOICES or v not in [c[0] for c in GRAMMAR_CHOICES[k]]: raise ValueError(f"Unknown grammar choice: {k} = {v}")
        GRAM[k] = v
    CHART = bool(P["chart"]) and not P["knots"]                                  # the chart is drawn flat
    if 0 < KNOTS < 120: KNOTS = 120
    GUARDS, LOBE, MARGIN, FRINGE = int(cl_("guards", P["guards"])), int(cl_("lobes", P["lobes"])), cl_("margin", float(P["margin"])), cl_("fringe", float(P["fringe"]))
    if LOBE and LOBE < 4: LOBE = 4
    W, H = 1080, FORMATS[fmt] if fmt in FORMATS else cl_("height", float(P["height"]))
    X0, X1 = MARGIN, W - MARGIN; Y0 = max(MARGIN, FRINGE + 19 if FRINGE >= 4 else 0.0); Y1 = H - Y0; STORY = H > 1700
    WORDL = word.strip(); N = len(WORDL); WMAX = max(gw(c, CAP) for c in WORDL); WSUM = sum(gw(c, 1.0) for c in WORDL)
    USED.clear(); SEED, DENS, ABR = int(seed), cl_("dens", float(dens)), cl_("abr", float(abr)); ROLE = dict({w[0]: w[3] for w in WAYS}[way]); RNG = np.random.default_rng(SEED); LV = {}; REG.clear(); GRP.clear(); CTX.clear(); GLYPH.clear()
    INKLIN = {k: (tuple(P["inks"][k])[:3] + (1.0,) if P["inks"] and k in P["inks"] else lin(v)) for k, v in INK.items()}
    PAPERLIN = tuple(P["paper"])[:3] + (1.0,) if P["paper"] else lin(PAPER)
    NAME[0] = name; MARK[0] = 0; GRIDS.clear(); FIELD = None; fn()
    if CHART: draw_chart()
    if latin(WORDL[0]): turn_over()
    return LV
def throw(rng, carpet=None, way=None, proportions=False, parts=True):
    """one throw of the dice, as settings for make(): always a seed; a carpet and colours unless given; proportions if asked, kept to ranges that hold together"""
    s = dict(name=carpet or CARPETS[int(rng.integers(len(CARPETS)))][0], way=way or WAYS[int(rng.integers(len(WAYS)))][0], seed=int(rng.integers(1, 99999)))
    if s["name"] == "compose" and parts:
        s["parts"] = {k: v[int(rng.integers(len(v)))][0] for k, v in PART_CHOICES.items()}
        if s["parts"]["centre"] == "none" and s["parts"]["field"] == "none": s["parts"]["field"] = "rosettes"          # an empty field is no carpet
    if proportions:
        s.update(border=round(float(rng.uniform(0.75, 1.2)), 2), guards=int(rng.choice([2, 2, 1])), motif=round(float(rng.uniform(0.8, 1.1)), 2), letters=round(float(rng.uniform(0.85, 1.1)), 2),
                 repeat=float(rng.choice([1.0, 1.0, 2.0, 0.75])), outline=round(float(rng.uniform(0.6, 1.5)), 2), fringe=float(rng.choice([49.0, 49.0, 75.0, 0.0])),
                 dens=round(float(rng.uniform(0.8, 1.3)), 2), abr=round(float(rng.uniform(0.4, 1.4)), 2))
    return s

LETTER_MOVES = [("still", "Still", "The letters stay where they are"), ("wave", "Wave", "Every letter rises and falls along its own up, the wave running across the carpet"),
                ("pulse", "Pulse", "Every letter grows and shrinks"), ("spin", "Spin", "Every letter turns once round in its place over the loop, neighbours the other way"),
                ("swing", "Swing", "Every letter rocks to and fro about its middle")]
MOTIF_MOVES = [("still", "Still", "The motifs stay where they are"), ("turn", "Turn", "Medallions, rosettes and wheels turn once round over the loop; their rings of letters turn the other way"),
               ("pulse", "Pulse", "Every motif grows and shrinks about its middle"), ("swing", "Swing", "Every motif rocks to and fro about its middle"),
               ("bob", "Bob", "Every motif rises and falls")]
RIPPLES = [("together", "Together", "Everything moves at once"), ("centre", "From the centre", "The motion starts in the middle of the carpet and runs out to the edges"),
           ("right", "Right to left", "The motion runs as the word reads, from the right"), ("down", "Top to bottom", "The motion runs down the carpet"),
           ("scatter", "Scattered", "Every element starts at its own moment")]
LIVING = dict(letters="still", lamt=1.0, motifs="still", mamt=1.0, ripple="right", beats=1, frames=96, volume=0.0, view="front")
VIEWS = [("front", "Front", "The camera stays as for the flat print, straight on, the whole sheet in the frame; the depth shows as walls falling to the lower right"),
         ("tilted", "Tilted", "The camera leans (Tilt) and the carpet turns (Turn): the depth seen in perspective")]
SHEAR = (-0.42, 0.42)          # front view: for every metre a point lies below the top of its piece, it moves this far (x, y): the walls fall to the lower right of the sheet
def shear():
    """how far the walls lean in the front view, per metre below the top. only the volume itself leans (not the small
    stacking of the layers), so the depth seen is Volume x steps"""
    if LIVING["view"] != "front" or LIVING["volume"] <= 0: return 0.0, 0.0
    k = LIVING["volume"] / (LIVING["volume"] + 6.0); return SHEAR[0] * k, SHEAR[1] * k
def living(**kw):
    """set how the pattern moves and how much volume it has (kept until changed)"""
    for k, v in kw.items():
        if k not in LIVING: raise ValueError(f"unknown living setting {k}")
        LIVING[k] = v
def moving(): return LIVING["letters"] != "still" or LIVING["motifs"] != "still"
def living_on(): return moving() or LIVING["volume"] > 0
def rank(lv): return float(lv - BL if lv >= BL else lv)          # how many steps up a level stands (borders rise from the same floor as the field)
def _phase(x, y):
    m = LIVING["ripple"]
    if m == "centre": return np.hypot(x - W / 2, y - H / 2) / math.hypot(W / 2, H / 2)
    if m == "right": return (W - x) / W
    if m == "down": return y / H
    if m == "scatter": return (np.sin(x * 12.9898 + y * 78.233) * 43758.5453) % 1.0
    return np.zeros_like(x)
def _dir(x, y): return np.where((np.round(x / 41.0) + np.round(y / 41.0)) % 2 == 0, 1.0, -1.0)          # neighbours turn opposite ways
def _attrs(me, pieces, lv, cols=None):
    """write on every point of a mesh what element it belongs to (see REG): the moving pattern reads these"""
    n = sum(len(v) for v, f, a in pieces if len(v)); k = np.zeros(n, np.float32); C = np.zeros((n, 3), np.float32); G = np.zeros((n, 3), np.float32); U = np.zeros((n, 3), np.float32)
    ing, sz, gs, rd, gd, ph, pg = (np.zeros(n, np.float32) for _ in range(7)); col = np.ones((n, 4), np.float32); o = 0
    for q, (v, f, a) in enumerate(pieces):
        if len(v) == 0: continue
        e = slice(o, o + len(v)); o += len(v); m = REG.get(id(v))
        if cols is not None: col[e, :3] = cols[q]
        if m is None: C[e, 0], C[e, 1] = v[:, 0].mean() * UNIT, -v[:, 1].mean() * UNIT; G[e] = C[e]; continue
        _, kind, cx, cy, gx, gy, in_g, ux, uy, size, gsize, rnd, gdir = m
        k[e] = kind; C[e] = (cx * UNIT, -cy * UNIT, 0); G[e] = (gx * UNIT, -gy * UNIT, 0); U[e] = (ux, -uy, 0); ing[e] = in_g; sz[e] = size * UNIT; gs[e] = gsize * UNIT
        rd[e] = 1.0 if (rnd or kind == 1) else 0.0; gd[e] = gdir * float(_dir(np.array(gx), np.array(gy))); ph[e] = float(_phase(np.array(cx), np.array(cy))); pg[e] = float(_phase(np.array(gx), np.array(gy)))
    def put(name, arr, typ):
        at = me.attributes.new(name, typ, "POINT"); at.data.foreach_set("vector" if typ == "FLOAT_VECTOR" else "color" if typ == "FLOAT_COLOR" else "value", arr.ravel())
    put("hc_k", k, "FLOAT"); put("hc_c", C, "FLOAT_VECTOR"); put("hc_g", G, "FLOAT_VECTOR"); put("hc_u", U, "FLOAT_VECTOR"); put("hc_in", ing, "FLOAT"); put("hc_s", sz, "FLOAT")
    put("hc_gs", gs, "FLOAT"); put("hc_rd", rd, "FLOAT"); put("hc_dir", gd, "FLOAT"); put("hc_ph", ph, "FLOAT"); put("hc_pg", pg, "FLOAT")
    put("hc_lv", np.full(n, rank(lv) if lv is not None else 0.0, np.float32), "FLOAT")
    put("hc_fd", np.full(n, 1.0 if lv is not None and 0 < lv < BL else 0.0, np.float32), "FLOAT")          # a field level: its walls stay inside the field
    if cols is not None: put("hc_col", col, "FLOAT_COLOR")
LIVING_INPUTS = [("Frames", "NodeSocketFloat"), ("Beats", "NodeSocketFloat"), ("Letter wave", "NodeSocketFloat"), ("Letter pulse", "NodeSocketFloat"), ("Letter spin", "NodeSocketFloat"),
                 ("Letter swing", "NodeSocketFloat"), ("Motif turn", "NodeSocketFloat"), ("Motif pulse", "NodeSocketFloat"), ("Motif swing", "NodeSocketFloat"), ("Motif bob", "NodeSocketFloat"),
                 ("Spread", "NodeSocketFloat"), ("Volume", "NodeSocketFloat"), ("Base", "NodeSocketFloat"), ("Walls", "NodeSocketFloat"), ("Shear X", "NodeSocketFloat"), ("Shear Y", "NodeSocketFloat"),
                 ("Field left", "NodeSocketFloat"), ("Field right", "NodeSocketFloat"), ("Field bottom", "NodeSocketFloat"), ("Field top", "NodeSocketFloat")]
LIVING_VER = 7
def living_group():
    """the geometry nodes of the moving pattern, one group shared by every layer. in order: an element's group turns, grows or
    bobs about the group's centre (a medallion with its rings); then a letter turns, grows or rises about its own centre, along
    its own up; then every level stands on its step (paper layers get walls down to the floor). all from the frame number"""
    ng = bpy.data.node_groups.get("HC_living")
    if ng is not None and ng.get("hc_ver") == LIVING_VER: return ng
    if ng is not None: bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new("HC_living", "GeometryNodeTree"); ng["hc_ver"] = LIVING_VER; N_ = ng.nodes.new; L = ng.links.new
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for nm, typ in LIVING_INPUTS: ng.interface.new_socket(nm, in_out="INPUT", socket_type=typ)
    gi = N_("NodeGroupInput"); go = N_("NodeGroupOutput"); I = {nm: gi.outputs[nm] for nm, _ in LIVING_INPUTS}
    def M(op, a, b=None):
        n = N_("ShaderNodeMath"); n.operation = op
        for q, x in enumerate((a, b)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[q].default_value = x
            else: L(x, n.inputs[q])
        return n.outputs[0]
    def V(op, a, b=None, sc=None):
        n = N_("ShaderNodeVectorMath"); n.operation = op
        for q, x in enumerate((a, b)):
            if x is None: continue
            if isinstance(x, tuple): n.inputs[q].default_value = x
            else: L(x, n.inputs[q])
        if sc is not None:
            if isinstance(sc, (int, float)): n.inputs["Scale"].default_value = sc
            else: L(sc, n.inputs["Scale"])
        return n.outputs[0]
    def A(name, vec=False):
        n = N_("GeometryNodeInputNamedAttribute"); n.data_type = "FLOAT_VECTOR" if vec else "FLOAT"; n.inputs["Name"].default_value = name; return n.outputs["Attribute"]
    def ROT(v, centre, ang):
        n = N_("ShaderNodeVectorRotate"); n.rotation_type = "Z_AXIS"; L(v, n.inputs["Vector"])
        if centre is not None: L(centre, n.inputs["Center"])
        L(ang, n.inputs["Angle"]); return n.outputs[0]
    def XYZ(x=None, y=None, z=None):
        n = N_("ShaderNodeCombineXYZ")
        for q, c in enumerate((x, y, z)):
            if c is not None: L(c, n.inputs[q])
        return n.outputs[0]
    st = N_("GeometryNodeInputSceneTime"); pos = N_("GeometryNodeInputPosition").outputs[0]
    t = M("DIVIDE", M("SUBTRACT", st.outputs["Frame"], 1.0), M("MAXIMUM", I["Frames"], 1.0))
    base = M("MULTIPLY", M("MULTIPLY", t, I["Beats"]), 2 * PI)                                            # 0 .. 2π·beats over the loop
    Cc, Gc, Uu = A("hc_c", True), A("hc_g", True), A("hc_u", True)
    k, ing, sz, gs, rd, dr, ph, pg, lvr = (A(x) for x in ("hc_k", "hc_in", "hc_s", "hc_gs", "hc_rd", "hc_dir", "hc_ph", "hc_pg", "hc_lv"))
    # the group: turn, swing, pulse, bob about the group's centre
    sg = M("SINE", M("SUBTRACT", base, M("MULTIPLY", M("MULTIPLY", I["Spread"], pg), 2 * PI)))
    angG = M("MULTIPLY", ing, M("MULTIPLY", rd, M("ADD", M("MULTIPLY", M("MULTIPLY", I["Motif turn"], base), dr), M("MULTIPLY", M("MULTIPLY", I["Motif swing"], 0.45), sg))))
    scG = M("ADD", 1.0, M("MULTIPLY", ing, M("MULTIPLY", M("MULTIPLY", I["Motif pulse"], 0.14), sg)))
    bobG = XYZ(None, M("MULTIPLY", ing, M("MULTIPLY", M("MULTIPLY", I["Motif bob"], 0.16), M("MULTIPLY", gs, sg))))
    def grp(P): return V("ADD", ROT(V("ADD", Gc, V("SCALE", V("SUBTRACT", P, Gc), None, scG)), Gc, angG), bobG)
    P1, C1 = grp(pos), grp(Cc); U1 = ROT(Uu, None, angG)
    # the letter: spin, swing, pulse, wave about its own centre, along its own up
    isL = M("MULTIPLY", M("GREATER_THAN", k, 0.5), M("LESS_THAN", k, 1.5))
    sl = M("SINE", M("SUBTRACT", base, M("MULTIPLY", M("MULTIPLY", I["Spread"], ph), 2 * PI)))
    angL = M("MULTIPLY", isL, M("ADD", M("MULTIPLY", M("MULTIPLY", I["Letter spin"], base), dr), M("MULTIPLY", M("MULTIPLY", I["Letter swing"], 0.45), sl)))
    scL = M("ADD", 1.0, M("MULTIPLY", isL, M("MULTIPLY", M("MULTIPLY", I["Letter pulse"], 0.22), sl)))
    bobL = M("MULTIPLY", isL, M("MULTIPLY", M("MULTIPLY", I["Letter wave"], 0.32), M("MULTIPLY", sz, sl)))
    P2 = V("ADD", ROT(V("ADD", C1, V("SCALE", V("SUBTRACT", P1, C1), None, scL)), C1, angL), V("SCALE", U1, None, bobL))
    # volume: every level on its step; paper layers become solids down to the floor
    lift = M("MULTIPLY", lvr, M("MULTIPLY", I["Volume"], UNIT))
    top = N_("GeometryNodeSetPosition"); L(gi.outputs["Geometry"], top.inputs["Geometry"]); L(V("ADD", P2, XYZ(None, None, lift)), top.inputs["Position"])
    up = M("GREATER_THAN", lift, 1e-6)                                                                   # only what stands up gets walls; the rest stays where it lies
    flat = N_("GeometryNodeSetPosition"); L(gi.outputs["Geometry"], flat.inputs["Geometry"]); L(V("ADD", P2, XYZ(None, None, M("MULTIPLY", up, M("MULTIPLY", I["Base"], -1.0)))), flat.inputs["Position"])
    ex = N_("GeometryNodeExtrudeMesh"); ex.mode = "FACES"; L(flat.outputs["Geometry"], ex.inputs["Mesh"]); L(up, ex.inputs["Selection"])
    upv = N_("FunctionNodeInputVector"); upv.vector = (0.0, 0.0, 1.0); L(upv.outputs[0], ex.inputs["Offset"])          # straight up, linked: left empty, Offset is the face normal, which points down for a piece drawn clockwise
    L(M("ADD", I["Base"], lift), ex.inputs["Offset Scale"]); ex.inputs["Individual"].default_value = False
    sw = N_("GeometryNodeSwitch"); sw.input_type = "GEOMETRY"; L(M("MULTIPLY", M("GREATER_THAN", I["Walls"], 0.5), M("GREATER_THAN", I["Volume"], 1e-6)), sw.inputs["Switch"])
    L(top.outputs["Geometry"], sw.inputs["False"]); L(ex.outputs["Mesh"], sw.inputs["True"])
    # front view: every point moves by how far it lies below the top of its own piece, so tops stay where the print has them
    # and the walls lean out to one side, seen by a camera that looks straight down
    zpos = N_("ShaderNodeSeparateXYZ"); L(N_("GeometryNodeInputPosition").outputs[0], zpos.inputs[0]); below = M("SUBTRACT", zpos.outputs[2], lift)
    sh = N_("GeometryNodeSetPosition"); L(sw.outputs[0], sh.inputs["Geometry"]); L(XYZ(M("MULTIPLY", below, I["Shear X"]), M("MULTIPLY", below, I["Shear Y"])), sh.inputs["Offset"])
    # a wall of the field that leans past the edge of the field is held at the edge: the border lies over the field like a frame
    fp = N_("ShaderNodeSeparateXYZ"); L(N_("GeometryNodeInputPosition").outputs[0], fp.inputs[0])
    cx_ = M("MINIMUM", M("MAXIMUM", fp.outputs[0], I["Field left"]), I["Field right"]); cy_ = M("MINIMUM", M("MAXIMUM", fp.outputs[1], I["Field bottom"]), I["Field top"])
    cl_ = N_("GeometryNodeSetPosition"); L(sh.outputs["Geometry"], cl_.inputs["Geometry"]); L(M("MULTIPLY", M("GREATER_THAN", A("hc_fd"), 0.5), M("GREATER_THAN", M("ABSOLUTE", I["Shear X"]), 1e-9)), cl_.inputs["Selection"])          # only when walls lean: without volume the field runs under the border as printed
    L(XYZ(cx_, cy_, fp.outputs[2]), cl_.inputs["Position"]); L(cl_.outputs["Geometry"], go.inputs["Geometry"])
    return ng
def _socket_ids(ng): return {it.name: it.identifier for it in ng.interface.items_tree if getattr(it, "in_out", "") == "INPUT"}
def living_values():
    lt, mt, a, b = LIVING["letters"], LIVING["motifs"], float(LIVING["lamt"]), float(LIVING["mamt"])
    sx, sy = shear(); fx0, fy0, fx1, fy1 = FIELD or (0, 0, W, H)
    return {"Shear X": sx, "Shear Y": sy, "Field left": fx0 * UNIT, "Field right": fx1 * UNIT, "Field bottom": -fy1 * UNIT, "Field top": -fy0 * UNIT, "Frames": float(LIVING["frames"]), "Beats": float(max(1, int(LIVING["beats"]))), "Letter wave": a * (lt == "wave"), "Letter pulse": a * (lt == "pulse"),
            "Letter spin": 1.0 * (lt == "spin"), "Letter swing": a * (lt == "swing"), "Motif turn": 1.0 * (mt == "turn"), "Motif pulse": b * (mt == "pulse"),
            "Motif swing": b * (mt == "swing"), "Motif bob": b * (mt == "bob"), "Spread": 0.0 if LIVING["ripple"] == "together" else 1.0, "Volume": float(LIVING["volume"])}
def living_apply(coll):
    """put the current settings on every moving layer, without building anything again"""
    vals = living_values(); n = 0
    for ob in coll.objects:
        mod = ob.modifiers.get("HC_living") if ob.type == "MESH" else None
        if mod is None: continue
        ids = _socket_ids(mod.node_group)
        for nm, v in vals.items(): mod[ids[nm]] = v
        ob.update_tag(); n += 1
    return n
def living_add(ob, base, walls):
    ng = living_group(); mod = ob.modifiers.new("HC_living", "NODES"); mod.node_group = ng; ids = _socket_ids(ng); vals = living_values()
    if KNOTS: vals.update({"Volume": 0.0, "Shear X": 0.0, "Shear Y": 0.0})          # the knotted look reads the print flat from above; its knots get the volume
    for nm, v in vals.items(): mod[ids[nm]] = v
    mod[ids["Base"]] = float(base); mod[ids["Walls"]] = 1.0 if walls else 0.0; return mod
def _nodes(m): m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return nt
def ink_material(ink):
    """one ink: a transparent sheet. how much ink there is at each point is a value stored on the mesh ("ink")"""
    name = "HC_" + ink; m = bpy.data.materials.get(name) or bpy.data.materials.new(name); nt = _nodes(m); Nn = nt.nodes.new; L = nt.links.new
    out = Nn("ShaderNodeOutputMaterial"); tr = Nn("ShaderNodeBsdfTransparent"); at = Nn("ShaderNodeAttribute"); at.attribute_name = "ink"; at.attribute_type = "GEOMETRY"
    mix = Nn("ShaderNodeMix"); mix.name = "HC_mix"; mix.data_type = "RGBA"; mix.inputs[6].default_value = (1, 1, 1, 1); mix.inputs[7].default_value = INKLIN[ink]
    L(at.outputs["Fac"], mix.inputs[0]); L(mix.outputs[2], tr.inputs["Color"]); L(tr.outputs["BSDF"], out.inputs["Surface"])
    m.diffuse_color = INKLIN[ink]
    try: m.surface_render_method = "BLENDED"; m.use_backface_culling = False       # so the overprint also shows in an EEVEE viewport
    except Exception: pass
    return m
FIBRE = 0.7        # how much the wool itself shows in a knotted carpet: the two loops of every knot, its fibres, the nap brushed lighter and darker
def wool_material():
    """a clear sheet over the knots that only darkens: every knot's two loops of yarn, the fibres lying down the pile, and the
    slow light and dark of a nap that was walked on. it reads the knots' own places (the sheet's uv), so it sways with them"""
    m = bpy.data.materials.get("HC_wool") or bpy.data.materials.new("HC_wool"); nt = _nodes(m); Nn = nt.nodes.new; L = nt.links.new
    def M(op, a, b=None, clamp=False):
        n = Nn("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L(v, n.inputs[i])
        return n.outputs[0]
    uv = Nn("ShaderNodeAttribute"); uv.attribute_name = "knot"; uv.attribute_type = "GEOMETRY"; sp = Nn("ShaderNodeSeparateXYZ"); L(uv.outputs["Vector"], sp.inputs[0]); u, v = sp.outputs[0], sp.outputs[1]
    def noise(sx, sy, det, rough=.55):
        cb = Nn("ShaderNodeCombineXYZ"); L(M("MULTIPLY", u, sx), cb.inputs[0]); L(M("MULTIPLY", v, sy), cb.inputs[1]); n = Nn("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = det; n.inputs["Roughness"].default_value = rough; L(cb.outputs[0], n.inputs["Vector"]); return n.outputs["Fac"] if "Fac" in n.outputs else n.outputs[0]
    lean = M("ADD", M("MULTIPLY", u, 2.0), M("MULTIPLY", M("SUBTRACT", noise(.9, .9, 1.0), .5), .9))          # the yarn is not ruled: every loop wanders a little
    loop = M("POWER", M("ABSOLUTE", M("SINE", M("MULTIPLY", lean, PI))), .55); row = M("POWER", M("ABSOLUTE", M("SINE", M("MULTIPLY", v, PI))), .4)
    body = M("MULTIPLY", loop, M("ADD", M("MULTIPLY", row, .7), .3)); fib = noise(9.0, 1.7, 3.0, .7); nap = noise(.035, .05, 2.0)
    dark = M("ADD", M("ADD", M("MULTIPLY", M("SUBTRACT", 1.0, body), .42), M("MULTIPLY", fib, .34)), M("MULTIPLY", M("SUBTRACT", nap, .3, True), .42)); val = M("SUBTRACT", 1.0, M("MULTIPLY", dark, FIBRE * .85), True)
    cb = Nn("ShaderNodeCombineColor"); L(val, cb.inputs[0]); L(M("POWER", val, 1.04), cb.inputs[1]); L(M("POWER", val, 1.12), cb.inputs[2])
    tr = Nn("ShaderNodeBsdfTransparent"); out = Nn("ShaderNodeOutputMaterial"); L(cb.outputs[0], tr.inputs["Color"]); L(tr.outputs["BSDF"], out.inputs["Surface"])
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    return m
def wool_sheet(coll, kx, ky, warp, z):
    nx, ny = max(2, int((X1 - X0) / 14)), max(2, int((Y1 - Y0) / 14)); gx, gy = np.meshgrid(np.linspace(X0, X1, nx + 1), np.linspace(Y0, Y1, ny + 1)); px, py = warp(gx.copy(), gy.copy()); me = bpy.data.meshes.new("HC_wool")
    co = np.stack([px.ravel() * UNIT, -py.ravel() * UNIT, np.zeros(px.size)], 1); idx = np.arange(px.size).reshape(px.shape); f = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); me.from_pydata(co.tolist(), [], f.tolist())
    at = me.attributes.new("knot", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", np.stack([gx.ravel() / kx, gy.ravel() / ky, np.zeros(gx.size)], 1).astype(np.float32).ravel()); me.materials.append(wool_material())
    ob = bpy.data.objects.new("HC_wool", me); ob.location = (0, 0, LIFT + z * UNIT); coll.objects.link(ob); return ob
def flat_material(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); em.name = "HC_em"; em.inputs["Color"].default_value = color
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"]); m.diffuse_color = color; return m
def paper_material():
    m = flat_material("HC_paper", PAPERLIN); nt = m.node_tree; Nn = nt.nodes.new; L = nt.links.new; out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    geo = Nn("ShaderNodeNewGeometry"); at = Nn("ShaderNodeAttribute"); at.attribute_name = "hc_col"; at.attribute_type = "GEOMETRY"
    sep = Nn("ShaderNodeSeparateXYZ"); L(geo.outputs["Normal"], sep.inputs[0]); wall = Nn("ShaderNodeMath"); wall.operation = "LESS_THAN"; wall.inputs[1].default_value = 0.5
    ab = Nn("ShaderNodeMath"); ab.operation = "ABSOLUTE"; L(sep.outputs[2], ab.inputs[0]); L(ab.outputs[0], wall.inputs[0])
    dot = Nn("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; L(geo.outputs["Normal"], dot.inputs[0]); dot.inputs[1].default_value = (-0.55, 0.83, 0.0)          # light from the top left of the sheet
    sh = Nn("ShaderNodeMapRange"); sh.inputs["From Min"].default_value = -1.0; sh.inputs["From Max"].default_value = 1.0; sh.inputs["To Min"].default_value = 0.5; sh.inputs["To Max"].default_value = 0.95
    L(dot.outputs["Value"], sh.inputs["Value"]); mul = Nn("ShaderNodeVectorMath"); mul.operation = "SCALE"; L(at.outputs["Color"], mul.inputs[0]); L(sh.outputs["Result"], mul.inputs["Scale"])
    em2 = Nn("ShaderNodeEmission"); em2.name = "HC_wall"; L(mul.outputs[0], em2.inputs["Color"]); mix = Nn("ShaderNodeMixShader"); L(wall.outputs[0], mix.inputs[0])
    L(nt.nodes["HC_em"].outputs[0], mix.inputs[1]); L(em2.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"]); return m
def recolour(inks=None, paper=None):
    """change the inks or the paper of a carpet that is already built, without building it again"""
    for k, c in (inks or {}).items():
        m = bpy.data.materials.get("HC_" + k); c = tuple(c)[:3] + (1.0,); INKLIN[k] = c
        if m and m.node_tree and "HC_mix" in m.node_tree.nodes: m.node_tree.nodes["HC_mix"].inputs[7].default_value = c; m.diffuse_color = c
    if paper is not None:
        m = bpy.data.materials.get("HC_paper"); c = tuple(paper)[:3] + (1.0,)
        if m and m.node_tree and "HC_em" in m.node_tree.nodes: m.node_tree.nodes["HC_em"].inputs["Color"].default_value = c; m.diffuse_color = c
def mesh_object(coll, name, pieces, z, mat, ox=0.0, oy=0.0, lv=None, cols=None):
    V, F, A, off = [], [], [], 0
    for v, f, a in pieces:
        if len(v) == 0: continue
        V.append(v); F += [tuple(i + off for i in face) for face in f]; off += len(v)
        A.append(np.clip(a(v[:, 0], v[:, 1]), 0, 1) if callable(a) else np.full(len(v), a))
    if not V: return None
    V = np.concatenate(V); A = np.concatenate(A).astype(np.float32)
    me = bpy.data.meshes.new(name); me.from_pydata([(x * UNIT, -y * UNIT, 0.0) for x, y in V], [], F)
    at = me.attributes.new("ink", "FLOAT", "POINT"); at.data.foreach_set("value", A)
    if lv is not None: _attrs(me, pieces, lv, cols)
    me.materials.append(mat); ob = bpy.data.objects.new(name, me); ob.location = (ox * UNIT, -oy * UNIT, LIFT + z * UNIT); coll.objects.link(ob); return ob
def clear(coll):
    """take away only what this add-on put in its own collection"""
    for ob in list(coll.objects):
        data = ob.data; bpy.data.objects.remove(ob, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and data.users == 0: bpy.data.meshes.remove(data)
        elif isinstance(data, bpy.types.Camera) and data.users == 0: bpy.data.cameras.remove(data)
        elif isinstance(data, bpy.types.Light) and data.users == 0: bpy.data.lights.remove(data)
    for ng in [g for g in bpy.data.node_groups if g.name.startswith("HC_motion") and g.users == 0]: bpy.data.node_groups.remove(ng)
    for ob in list(bpy.data.objects):                                                       # an empty pivot left from the last build
        if ob.name.startswith("HC_pivot") and ob.type == "EMPTY" and not ob.users_collection: bpy.data.objects.remove(ob)
def _volume_levels():
    """with volume every level stands on its step, so what the borders hid of the field must not stand up through them:
    field pieces that run under the borders are cut at the edge of the field (and so stay still)"""
    FX0, FY0, FX1, FY1 = FIELD or (0, 0, W, H); out = {}
    for lv, d in LV.items():
        if lv == 0 or lv >= BL: out[lv] = d; continue
        e = 0.8 * lv; fx0, fy0, fx1, fy1 = FX0 + e, FY0 + e, FX1 - e, FY1 - e; nd = {}
        cut = {}
        for key, pieces in d.items():
            keep = []
            for v, f, a in pieces:
                if len(v) == 0: continue
                x0, y0 = v.min(0); x1, y1 = v.max(0)
                if x1 <= fx0 or x0 >= fx1 or y1 <= fy0 or y0 >= fy1: continue
                if x0 < fx0 or x1 > fx1 or y0 < fy0 or y1 > fy1:
                    if id(v) not in cut: cut[id(v)] = clip((v, f, 1.0), fx0, fy0, fx1, fy1)          # one cut per piece, shared by its paper and inks
                    cv, cf, _ = cut[id(v)]
                    if len(cv): keep.append((cv, cf, a))
                else: keep.append((v, f, a))
            if keep: nd[key] = keep
        if nd: out[lv] = nd
    return out
def _wall_colours(d):
    """the colour every paper piece of a level shows: the paper through the inks printed on it at that level"""
    if "paper" not in d: return None
    inks = {}
    for key, pieces in d.items():
        if key == "paper": continue
        for v, f, a in pieces:
            if len(v) == 0: continue
            amt = float(np.clip(np.mean(a(v[:, 0], v[:, 1])), 0, 1)) if callable(a) else float(a); inks.setdefault(id(v), []).append((key, amt))
    out = []
    for v, f, a in d["paper"]:
        c = np.array(PAPERLIN[:3], float)
        for key, amt in inks.get(id(v), []): c = c * (1 - amt * (1 - np.array(INKLIN[key][:3])))
        out.append(c)
    return out
def to_volume(scene, coll, tilt=0.6, turn=0.0, frames=0):
    """the flat or knotted carpet with volume seen from an angle: everything is hung on a pivot, the camera leans; a floor of
    paper under it. nothing is built again"""
    from mathutils import Matrix
    pivot = bpy.data.objects.new("HC_pivot", None); pivot.location = (W / 2 * UNIT, -H / 2 * UNIT, LIFT); coll.objects.link(pivot)
    pinv = Matrix.Translation(pivot.location).inverted()                  # the pivot's place, as its matrix is not worked out until the scene updates
    for ob in list(coll.objects):
        if ob is pivot or ob.type == "CAMERA": continue
        ob.parent = pivot; ob.matrix_parent_inverse = pinv
    top = max([rank(lv) for lv in LV] + [0.0]) * (LIVING["volume"] + 6.0) * UNIT
    pivot["hc_w"], pivot["hc_h"], pivot["hc_top"] = W * UNIT, H * UNIT, top
    fl = mesh_object(coll, "HC_floor", [rect(W / 2 - 40000, H / 2 - 40000, W / 2 + 40000, H / 2 + 40000)], -1.0, paper_material()); fl.parent = pivot; fl.matrix_parent_inverse = pinv
    cam = next(o for o in coll.objects if o.type == "CAMERA"); pose(scene, cam, pivot, tilt, turn, frames); cam.data.clip_end = 1000.0; return pivot
def camera(coll, cx, cy, span, name="HC_camera"):
    cam = bpy.data.cameras.new(name); cam.type = "ORTHO"; cam.ortho_scale = span * UNIT; cam.clip_start = 0.1; cam.clip_end = 5.2
    co = bpy.data.objects.new(name, cam); co.location = (cx * UNIT, -cy * UNIT, LIFT + 5.0); coll.objects.link(co); return co
def to_scene(coll, ox=0.0, oy=0.0, tag="", wipe=True, cam=True, bleed=40.0):
    """turn the laid-out carpet into meshes in a collection: per level one paper and up to four inks.
    returns how many objects, and the camera (None if cam is False)"""
    if wipe: clear(coll)
    pm = paper_material(); names = list(INK); mats = {k: ink_material(k) for k in names}; n = 1
    mesh_object(coll, "HC_paper" + tag, [rect(-bleed, -bleed, W + bleed, H + bleed)], 0.0, pm, ox, oy)
    live = living_on() and not tag; vol = LIVING["volume"] > 0 and not tag; levels = _volume_levels() if vol else LV
    for lv in sorted(levels):
        cols = _wall_colours(levels[lv]) if vol else None
        zl = 6.0 * (rank(lv) if vol else lv)          # with volume a level stands as high as its step: the borders do not float over the field (they no longer overlap it)
        for key, pieces in levels[lv].items():
            if key == "paper": z = zl; ob = mesh_object(coll, f"HC_paper_{lv:02d}{tag}", [(v, f, 1.0) for v, f, a in pieces], z, pm, ox, oy, lv, cols)
            else: z = zl + 1 + names.index(key); ob = mesh_object(coll, f"HC_{key}_{lv:02d}{tag}", pieces, z, mats[key], ox, oy, lv)
            if ob is not None and live: living_add(ob, z * UNIT, key == "paper")
            n += ob is not None
    co = camera(coll, ox + W / 2, oy + H / 2, max(W, H)) if cam else None
    if co is not None: co["hc_aspect"] = H / W            # the shape of this sheet, so a later render does not depend on what was laid out since
    return n + (co is not None), co
def render_setup(scene, cam, width_px=2160, samples=24, aspect=None):
    """the settings the carpet needs: Cycles, light passing straight through the inks, colours left as they are"""
    scene.camera = cam; scene.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
        for d in pr.devices: d.use = True
        scene.cycles.device = "GPU"
    except Exception: pass
    scene.cycles.samples = samples; scene.cycles.use_adaptive_sampling = False; scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0; scene.cycles.transparent_max_bounces = 64
    scene.render.resolution_x, scene.render.resolution_y = int(width_px), round(width_px * (aspect or H / W)); scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"; scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0; scene.view_settings.gamma = 1.0

# ================================================================ knots: the carpet as a carpet is made, knot by knot
def plates(scene, coll, nx, ny, smooth=False):
    """how much of each ink lies at the middle of every knot. the flat carpet (already in coll) is rendered at one sample
    per knot, the inks as pure filters so that each can be read back on its own. returns {ink: array (ny, nx) in 0..1}"""
    r = scene.render; ims = r.image_settings; cy = scene.cycles; names = list(INK)
    keep = (r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, ims.file_format, ims.color_mode, ims.color_depth, cy.samples, cy.pixel_filter_type, cy.filter_width, scene.camera)
    cam = next(o for o in coll.objects if o.type == "CAMERA"); mine = {o.name for o in coll.objects}
    others = [o for o in scene.objects if o.name not in mine and not o.hide_render]          # nothing else in the scene may get into the plates
    for o in others: o.hide_render = True
    render_setup(scene, cam, nx, samples=16 if smooth else 1, aspect=ny / nx); cy.pixel_filter_type = "GAUSSIAN"; cy.filter_width = 1.5 if smooth else 0.01
    try: ims.media_type = "IMAGE"
    except Exception: pass
    ims.file_format = "OPEN_EXR"; ims.color_mode = "RGB"; ims.color_depth = "16" if smooth else "32"
    pm = bpy.data.materials["HC_paper"]; pm.node_tree.nodes["HC_em"].inputs["Color"].default_value = (1, 1, 1, 1); out = {}
    def mix(ink): return bpy.data.materials["HC_" + ink].node_tree.nodes["HC_mix"].inputs[7]
    try:
        for n, group in enumerate((names[:3], names[3:])):
            for k, ink in enumerate(group): mix(ink).default_value = tuple(0.0 if c == k else 1.0 for c in range(3)) + (1.0,)
            for ob in coll.objects:
                if ob.type == "MESH" and not ob.name.startswith("HC_paper"): ob.hide_render = ob.name.split("_")[1] not in group
            path = os.path.join(bpy.app.tempdir, f"hc_plate_{n}.exr"); r.filepath = path; bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(path); buf = np.empty(nx * ny * 4, np.float32); img.pixels.foreach_get(buf); bpy.data.images.remove(img); a = buf.reshape(ny, nx, 4)[::-1]
            for k, ink in enumerate(group): out[ink] = np.clip(1.0 - a[:, :, k], 0.0, 1.0)
        if LIVING["volume"] > 0:                       # how many steps up the top of the carpet stands at every knot
            hm = bpy.data.materials.get("HC_height") or bpy.data.materials.new("HC_height"); nt = _nodes(hm); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "hc_lv"
            dv = nt.nodes.new("ShaderNodeMath"); dv.operation = "DIVIDE"; dv.inputs[1].default_value = 32.0; nt.links.new(at.outputs["Fac"], dv.inputs[0])
            em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(dv.outputs[0], em.inputs["Color"]); o_ = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], o_.inputs["Surface"])
            swapped = []
            for ob in coll.objects:
                if ob.type != "MESH": continue
                if ob.name.startswith("HC_paper"): swapped.append((ob, ob.data.materials[0])); ob.data.materials[0] = hm; ob.hide_render = False
                else: ob.hide_render = True
            try:
                path = os.path.join(bpy.app.tempdir, "hc_plate_h.exr"); r.filepath = path; bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(path); buf = np.empty(nx * ny * 4, np.float32); img.pixels.foreach_get(buf); bpy.data.images.remove(img)
                out["height"] = np.round(buf.reshape(ny, nx, 4)[::-1][:, :, 0] * 32.0)
            finally:
                for ob, m in swapped: ob.data.materials[0] = m
    finally:
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, ims.file_format, ims.color_mode, ims.color_depth, cy.samples, cy.pixel_filter_type, cy.filter_width, scene.camera = keep
        for ink in names: ink_material(ink)
        paper_material()
        for ob in coll.objects: ob.hide_render = False
        for o in others: o.hide_render = False
    return out
def fast_mesh(coll, name, co, sides, ink, z, mat):
    """a mesh of many small faces, all with `sides` corners, straight from arrays"""
    n = len(co) // sides; me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.loops.add(len(co)); me.loops.foreach_set("vertex_index", np.arange(len(co), dtype=np.int32)); me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(n, dtype=np.int32) * sides); me.polygons.foreach_set("loop_total", np.full(n, sides, np.int32)); me.update()
    at = me.attributes.new("ink", "FLOAT", "POINT"); at.data.foreach_set("value", np.clip(ink, 0, 1).astype(np.float32).ravel())
    me.materials.append(mat); ob = bpy.data.objects.new(name, me); ob.location = (0, 0, LIFT + z * UNIT); coll.objects.link(ob); return ob
THREAD = [("yellow", .34), ("pink", .17), ("blue", .2)]                     # undyed wool, for the fringe
def knot_walls(coll, D, hk, kx, ky, warp):
    """a knotted carpet with volume: under every raised knot a square of foundation at its height, and a wall wherever two
    neighbouring knots stand at different heights, in the colour of the higher one (its wool), shaded by the paper material"""
    ny, nx = hk.shape; col = np.ones((ny, nx, 3)) * np.array(PAPERLIN[:3]); k_ = knot_ink()
    for ink in INK: col = col * (1 - np.clip(D[ink], 0, 1)[:, :, None] * k_ * (1 - np.array(INKLIN[ink][:3])))
    V, C = [], []
    jj, ii = np.nonzero(hk > 1e-6); x0, y0, x1, y1 = ii * kx, jj * ky, (ii + 1) * kx, (jj + 1) * ky; h = hk[jj, ii] - 0.0005
    for xa, ya in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): V.append((xa, ya, h))
    tops = len(jj); C.append(np.repeat(np.ones((1, 3)) * np.array(PAPERLIN[:3]), tops, 0))
    walls = []
    for dj, di in ((0, 1), (1, 0)):                                   # the edge to the right and the edge below every knot
        a = hk[:ny - dj, :nx - di]; b = hk[dj:, di:]; j_, i_ = np.nonzero(np.abs(a - b) > 1e-6); lo = np.minimum(a, b)[j_, i_]; hi = np.maximum(a, b)[j_, i_]
        up = np.where((a >= b)[j_, i_][:, None], col[:ny - dj, :nx - di][j_, i_], col[dj:, di:][j_, i_])
        if di: ex0, ey0, ex1, ey1 = (i_ + 1) * kx, j_ * ky, (i_ + 1) * kx, (j_ + 1) * ky
        else: ex0, ey0, ex1, ey1 = i_ * kx, (j_ + 1) * ky, (i_ + 1) * kx, (j_ + 1) * ky
        walls.append((ex0, ey0, ex1, ey1, lo, hi, up))
    for ex0, ey0, ex1, ey1, lo, hi, up in walls: V.append((ex0, ey0, lo)); V.append((ex1, ey1, lo)); V.append((ex1, ey1, hi)); V.append((ex0, ey0, hi)); C.append(up)
    nq = tops + sum(len(w[0]) for w in walls)
    if nq == 0: return None
    # gather: corner k of every quad, in quad order (tops first, then the walls of each direction)
    X = np.concatenate([np.stack([v[0] for v in V[q * 4:q * 4 + 4]], 1) for q in range(1 + len(walls))], 0); Y = np.concatenate([np.stack([v[1] for v in V[q * 4:q * 4 + 4]], 1) for q in range(1 + len(walls))], 0)
    Z = np.concatenate([np.stack([np.broadcast_to(v[2], v[0].shape) for v in V[q * 4:q * 4 + 4]], 1) for q in range(1 + len(walls))], 0)
    T = np.concatenate([np.broadcast_to(h[:, None], (tops, 4))] + [np.broadcast_to(w[5][:, None], (len(w[5]), 4)) for w in walls], 0)          # the top of the knot each wall falls from
    X, Y = warp(X.astype(float), Y.astype(float)); sx, sy = shear(); co = np.stack([X * UNIT + sx * (Z - T), -Y * UNIT + sy * (Z - T), Z], 2).reshape(-1, 3)
    ob = fast_mesh(coll, "HC_knot_walls", co, 4, np.zeros(len(co)), 0.0, paper_material())
    cl = np.repeat(np.concatenate(C, 0), 4, 0); cc = np.ones((len(cl), 4), np.float32); cc[:, :3] = cl
    at = ob.data.attributes.new("hc_col", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", cc.ravel()); return ob
def _smooth_noise(rng, ny, nx, gy, gx):
    """a field of soft patches, 0..1: random values on a coarse grid, blended between"""
    G = rng.random((gy + 1, gx + 1)); ys = np.linspace(0, gy, ny); xs = np.linspace(0, gx, nx)
    rows = np.array([np.interp(xs, np.arange(gx + 1), G[j]) for j in range(gy + 1)]); return np.array([np.interp(ys, np.arange(gy + 1), rows[:, i]) for i in range(nx)]).T
def knot_inks(D, inside):
    """how much of every ink every knot carries, as it is tied: only inside the carpet; bare places get a faint tint (ivory is
    wool too); worn patches lose their pile and show the warp; the sun fades the colours towards one side.
    D is changed in place and returned"""
    ny, nx = inside.shape; names = list(INK)
    WORN[:] = []
    for k in names: D[k] = D[k] * inside
    bare = inside & (sum(D.values()) < 0.05); D["yellow"] = np.where(bare, 0.085, D["yellow"]); D["pink"] = np.where(bare, 0.03, D["pink"])
    if WEAR > 0:
        rng = np.random.default_rng(9100 + SEED); yy, xx = np.mgrid[0:ny, 0:nx]
        mid = 1 - np.clip(np.hypot((xx / nx - .5) * 1.6, (yy / ny - .5) * 1.2), 0, 1)                    # people walk in the middle
        f = _smooth_noise(rng, ny, nx, 7, 5) * .55 + _smooth_noise(rng, ny, nx, 23, 17) * .25 + mid * .45 + rng.normal(0, .035, (ny, nx))     # frayed, knot by knot
        m = np.clip((f - (1.18 - 0.75 * WEAR)) / 0.22, 0, 1) * inside                                    # 0 = whole pile, 1 = worn to the warp
        for k in names: D[k] = D[k] * (1 - .5 * m) + .4 * m * dict(THREAD).get(k, 0.0)                    # the pattern stays, faint; the warp shows through
        WORN[:] = [m]
    if FADE > 0:
        rng = np.random.default_rng(9200 + SEED); a = rng.uniform(0, 2 * PI); yy, xx = np.mgrid[0:ny, 0:nx]
        g = np.clip(.5 + ((xx / nx - .5) * math.cos(a) + (yy / ny - .5) * math.sin(a)), 0, 1); f = FADE * (.35 + .65 * g)
        for k, r in (("pink", .6), ("yellow", .45), ("aqua", .5), ("blue", .3)): D[k] = D[k] * (1 - r * f)          # reds go first, indigo holds
    return D
WORN = []                                  # the worn field of the carpet tied last, knot by knot (to_knots thins those knots)
def knot_ink(): return 1.0 - 0.5 * PILE          # the ink a knot carries on average; 0.9 at the default pile, measured (tools/measure_pens.py)
def knot_warp(hand=None):
    """the sway of a knotted carpet: its sides and ends are not ruled. the same function places the knots, the pile map and the plot"""
    hand = HAND if hand is None else hand; rng = np.random.default_rng(4242 + SEED); A = 5.0 * hand; ph = rng.uniform(0, 2 * PI, 6)
    def warp(x, y):
        return (x + A * (0.6 * np.sin(2 * PI * y / H * 1.3 + ph[0]) + 0.4 * np.sin(2 * PI * y / H * 3.1 + ph[1])),
                y + 0.7 * A * (0.6 * np.sin(2 * PI * x / W * 1.1 + ph[2]) + 0.4 * np.sin(2 * PI * x / W * 2.7 + ph[3])))
    return warp, rng
def knot_dims(g=None):
    """every shape covers the same part of its cell at the same gap: 1 - gap^2, the cut knot's own area (two corner
    triangles of gap x gap / 2). square: inset each side; round: radius of the eight-sided knot (its area is 2*sqrt(2)*r^2)"""
    g = KGAP if g is None else g; area = 1.0 - g * g
    return (1.0 - math.sqrt(area)) / 2.0, math.sqrt(area / (2.0 * math.sqrt(2.0)))
def knot_face(x0, y0, kx, ky):
    """the corners of every knot (arrays of the knots' top-left corners), and the ink every corner carries: less at the top"""
    g = KGAP
    if KSHAPE == "square":
        i = knot_dims(g)[0]; px = np.stack([x0 + i * kx, x0 + (1 - i) * kx, x0 + (1 - i) * kx, x0 + i * kx], 1); py = np.stack([y0 + i * ky, y0 + i * ky, y0 + (1 - i) * ky, y0 + (1 - i) * ky], 1)
    elif KSHAPE == "round":
        r = knot_dims(g)[1]; a = np.linspace(-PI / 2, 3 * PI / 2, 9)[:-1] + PI / 8          # same area as a cut knot, so a little past its cell at the sides
        px = x0[:, None] + kx * (.5 + r * np.cos(a))[None, :]; py = y0[:, None] + ky * (.5 + r * np.sin(a))[None, :]
    else:
        c = g; px = np.stack([x0 + c * kx, x0 + (1 - c) * kx, x0 + kx, x0 + kx, x0, x0], 1); py = np.stack([y0, y0, y0 + c * ky, y0 + ky, y0 + ky, y0 + c * ky], 1)
    t = (py - y0[:, None]) / ky; return px, py, 1 - PILE * np.clip(1 - t / .55, 0, 1)
def to_knots(scene, coll, nx=None, hand=None):
    """after to_scene(): read the flat carpet knot by knot, take the flat layers away, and tie it again: one knot for
    every place, in the inks that lie there. a knot is a small face with its two top corners cut (the paper between
    knots shows as flecks) and a little less ink at its top than at its foot (the rows of the pile). ivory is wool too,
    so bare places inside the carpet get a faint tint. the edges sway as the hand allows, and the fringe is threads.
    returns how many objects, and the camera"""
    nx = int(nx or KNOTS); hand = HAND if hand is None else hand; ny = round(nx * H / W); D = plates(scene, coll, nx, ny); clear(coll); Hk = D.pop("height", None)
    kx, ky = W / nx, H / ny; names = list(INK); mats = {k: ink_material(k) for k in names}
    cxs = (np.arange(nx) + .5) * kx; cys = (np.arange(ny) + .5) * ky; inside = ((cys >= Y0) & (cys <= Y1))[:, None] & ((cxs >= X0) & (cxs <= X1))[None, :]
    D = knot_inks(D, inside); warp, rng = knot_warp(hand)
    mesh_object(coll, "HC_paper", [rect(-40, -40, W + 40, H + 40)], 0.0, paper_material()); n = 1
    hk = None
    if Hk is not None:
        hk = np.where(inside, Hk, 0.0) * (6.0 + LIVING["volume"]) * UNIT; n += knot_walls(coll, D, hk, kx, ky, warp) is not None
    tone_k = 1.0 - (0.03 + 0.09 * hand) * rng.random((ny, nx)); tone_r = 1.0 - 0.05 * hand * rng.random(ny)[:, None]
    for z, ink in enumerate(names):
        jj, ii = np.nonzero(D[ink] > 0.025)
        if len(ii) == 0: continue
        x0, y0 = ii * kx, jj * ky; s = D[ink][jj, ii] * tone_k[jj, ii] * tone_r[jj, 0]
        px, py, fac = knot_face(x0.astype(float), y0.astype(float), kx, ky); sides = px.shape[1]
        if WORN:                                                                                 # a worn knot is thinner: the foundation shows round it
            sh = 1 - .3 * WORN[0][jj, ii]; cx_, cy_ = x0 + kx / 2, y0 + ky / 2; px = cx_[:, None] + (px - cx_[:, None]) * sh[:, None]; py = cy_[:, None] + (py - cy_[:, None]) * sh[:, None]
        px, py = warp(px, py); co = np.stack([px * UNIT, -py * UNIT, np.zeros_like(px) + (0.0 if hk is None else hk[jj, ii][:, None])], 2).reshape(-1, 3)
        fast_mesh(coll, f"HC_{ink}_knots", co, sides, s[:, None] * fac, 1 + z, mats[ink]); n += 1
    if FIBRE > 0 and hk is None: wool_sheet(coll, kx, ky, warp, 14); n += 1
    if FRINGE >= 4:                                   # the fringe: the ends of the warp, one thread for every knot and a half
        V, F = [], []
        for edge, sgn in ((Y0, -1), (Y1, 1)):
            for x in np.arange(X0 + kx, X1 - kx * .5, kx * 1.5):
                L = FRINGE * rng.uniform(0.82, 1.04); sway = rng.uniform(-1, 1) * (2.0 + 7.0 * hand); w = 0.55; b = len(V)
                for t in np.linspace(0, 1, 6):
                    xc, yc = warp(np.array(x + sway * t * t), np.array(edge)); yc = float(yc) + sgn * L * t; V += [(float(xc) - w, yc), (float(xc) + w, yc)]
                F += [(b + 2 * q, b + 2 * q + 1, b + 2 * q + 3, b + 2 * q + 2) for q in range(5)]
        piece = (np.array(V), F, 1.0)
        for ink, st in THREAD: mesh_object(coll, f"HC_{ink}_fringe", [(piece[0], piece[1], st)], 6 + names.index(ink), mats[ink]); n += 1
    cam = camera(coll, W / 2, H / 2, max(W, H)); cam["hc_aspect"] = H / W; return n + 1, cam

# ================================================================ relief: the carpet with real height, seen from an angle, turning
def relief_levels():
    """the shapes that stand up, by level. everything laid over something else was cut out of it, so it becomes a step;
    what the borders hid of the field is cut away at the edge of the field"""
    FX0, FY0, FX1, FY1 = FIELD or (0, 0, W, H); out = {}
    for lv, d in LV.items():
        if lv == 0 or lv == BL or "paper" not in d: continue
        e = 0.8 * lv; fx0, fy0, fx1, fy1 = FX0 + e, FY0 + e, FX1 - e, FY1 - e          # each level is cut a hair further in, so the cut walls of a stack never lie in one plane
        for v, f, a in d["paper"]:
            if len(v) == 0: continue
            if lv < BL:
                x0, y0 = v.min(0); x1, y1 = v.max(0)
                if x1 <= fx0 or x0 >= fx1 or y1 <= fy0 or y0 >= fy1: continue
                if x0 < fx0 or x1 > fx1 or y0 < fy0 or y1 > fy1:
                    v, f, a = clip((v, f, a), fx0, fy0, fx1, fy1)
                    if len(v) == 0: continue
            out.setdefault(lv, []).append((v, f, 1.0))
    return out
def level_height(lv, step): return (lv - BL if lv >= BL else lv) * step          # borders rise from the same floor as the field
def solid_object(coll, name, pieces, z, thick, mat, parent=None):
    """pieces as one mesh with its top at height z and walls going down by thick; the picture of the flat carpet is laid on it from above"""
    from mathutils import Matrix
    V, F3, F4, Fn, off = [], [], [], [], 0
    for v, f, a in pieces:
        if len(v) == 0: continue
        V.append(v)
        for face in f: (F3 if len(face) == 3 else F4 if len(face) == 4 else Fn).append(tuple(i + off for i in face))
        off += len(v)
    if not V: return None
    V = np.concatenate(V); P = np.stack([V[:, 0] * UNIT, -V[:, 1] * UNIT], 1); faces = []
    for arr in (F3, F4):                             # every face turned to face up, so that the walls all go down
        if arr:
            A = np.array(arr); a, b, c = P[A[:, 0]], P[A[:, 1]], P[A[:, 2]]
            cr = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); A[cr < 0] = A[cr < 0][:, ::-1]; faces += A.tolist()
    for face in Fn:
        q = P[list(face)]; area = float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])); faces.append(list(face) if area >= 0 else list(face)[::-1])
    me = bpy.data.meshes.new(name); me.from_pydata(np.column_stack([P, np.zeros(len(P))]).tolist(), [], faces)
    uv = me.uv_layers.new(name="HC"); li = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    uv.data.foreach_set("uv", np.stack([V[:, 0] / W, 1 - V[:, 1] / H], 1)[li].ravel().astype(np.float32))
    me.materials.append(mat); ob = bpy.data.objects.new(name, me); ob.location = (0, 0, LIFT + z * UNIT); coll.objects.link(ob)
    if thick > 0: m = ob.modifiers.new("HC_solid", "SOLIDIFY"); m.thickness = thick * UNIT; m.offset = -1.0; m.use_rim = True; m.use_rim_only = True
    if parent is not None: ob.parent = parent; ob.matrix_parent_inverse = Matrix.Translation(-parent.location)
    return ob
def relief_material(img):
    m = bpy.data.materials.get("HC_relief") or bpy.data.materials.new("HC_relief"); nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img; tx.extension = "EXTEND"
    bs.inputs["Roughness"].default_value = 1.0
    if "Specular IOR Level" in bs.inputs: bs.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"]); nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"]); return m
def floor_material():
    m = bpy.data.materials.get("HC_floor") or bpy.data.materials.new("HC_floor"); nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); bs.inputs["Base Color"].default_value = PAPERLIN; bs.inputs["Roughness"].default_value = 1.0
    if "Specular IOR Level" in bs.inputs: bs.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"]); m.diffuse_color = PAPERLIN; return m
def pose(scene, cam, pivot, tilt, turn, frames=0, lens=70.0):
    """turn the carpet and place the camera, without building anything. tilt = how far the camera leans from straight above;
    turn = the carpet turned about its middle; frames > 0 = one whole turn over that many frames, looping.
    the camera stands far enough that the whole sheet is in the picture at every angle it will be seen at"""
    from mathutils import Vector, Matrix
    tilt = max(tilt, 1e-3)          # straight down, the camera's up is undefined and Blender may turn the picture over: lean it a hair
    w, h, top = pivot["hc_w"], pivot["hc_h"], pivot["hc_top"]; pivot.driver_remove("rotation_euler", 2); pivot.rotation_euler = (0.0, 0.0, turn)
    if frames > 0:
        d = pivot.driver_add("rotation_euler", 2).driver; d.type = "SCRIPTED"; d.expression = f"{turn:.6f} + 2*pi*(frame-1)/{int(frames)}"
        scene.frame_start, scene.frame_end = 1, int(frames)
    cam.data.type = "PERSP"; cam.data.lens = lens; cam.data.sensor_fit = "AUTO"; cam.data.sensor_width = 36.0
    d = Vector((0.0, -math.sin(tilt), math.cos(tilt))); q = (-d).to_track_quat("-Z", "Y"); Ri = q.to_matrix().inverted(); ty = 18.0 / lens; tx = ty * w / h; need = 0.0
    for t in ([turn] if frames <= 0 else [turn + 2 * PI * k / 36 for k in range(36)]):
        rot = Matrix.Rotation(t, 3, "Z")
        for sx in (-1, 1):
            for sy in (-1, 1):
                for z in (0.0, top):
                    pc = Ri @ (rot @ Vector((sx * w / 2, sy * h / 2, z))); need = max(need, abs(pc.x) / tx + pc.z, abs(pc.y) / ty + pc.z)
    dist = need * 1.05; cam.location = pivot.location + d * dist; cam.rotation_euler = q.to_euler(); cam.data.clip_start = 0.1; cam.data.clip_end = dist * 8 + 100
def render_setup_3d(scene, cam, width_px=2160, samples=64):
    """the settings the relief needs: Cycles with light and shadow, colours left as they are"""
    scene.camera = cam; scene.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
        for d in pr.devices: d.use = True
        scene.cycles.device = "GPU"
    except Exception: pass
    scene.cycles.samples = samples; scene.cycles.use_adaptive_sampling = False; scene.cycles.max_bounces = 2; scene.cycles.transparent_max_bounces = 8
    try: scene.cycles.use_denoising = True
    except Exception: pass
    scene.render.resolution_x, scene.render.resolution_y = int(width_px), round(width_px * cam["hc_aspect"]); scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"; scene.view_settings.exposure = 0.0; scene.view_settings.gamma = 1.0
def _bake(scene, coll, width):
    """the carpet laid out in coll (flat or knotted), rendered to a picture kept inside the .blend"""
    flat = next(o for o in coll.objects if o.type == "CAMERA"); render_setup(scene, flat, width); keep = scene.render.filepath
    try: scene.render.image_settings.media_type = "IMAGE"
    except Exception: pass
    path = os.path.join(bpy.app.tempdir, "hc_bake.png"); scene.render.image_settings.file_format = "PNG"; scene.render.filepath = path; bpy.ops.render.render(write_still=True)
    scene.render.filepath = keep; old = bpy.data.images.get("HC_bake")
    if old: bpy.data.images.remove(old)
    img = bpy.data.images.load(path); img.name = "HC_bake"; img.pack(); return img
def _lights(coll, low=False):
    """the sun and a soft fill: together they light a face that looks straight up as the flat picture has it. low: a sun lower
    in the sky, which rakes across the pile"""
    from mathutils import Vector
    # a face looking up gets 3.3·0.76 + 0.63 = 3.14 from the high sun; the low sun (it rakes across the pile) gives the same: 4.6·0.49 + 0.89
    for name, vec, e, shadow in (("HC_sun", (0.62, 0.42, -0.42) if low else (0.42, 0.50, -0.76), 3.3 if not low else 4.6, True), ("HC_fill", (0.0, 0.0, -1.0), 0.63 if not low else 0.89, False)):
        li = bpy.data.lights.new(name, "SUN"); li.energy = e; li.angle = math.radians(2.5); li.use_shadow = shadow
        lo = bpy.data.objects.new(name, li); lo.location = (W / 2 * UNIT, -H / 2 * UNIT, LIFT + 8); lo.rotation_euler = Vector(vec).to_track_quat("-Z", "Y").to_euler(); coll.objects.link(lo)
def pile_map(width):
    """a picture of how high the pile stands, on the same knots, with the same sway, as the knotted render: high at a knot's
    foot, lower at its top, nothing between knots. 0..1, the size of the bake"""
    nx = KNOTS; ny = round(nx * H / W); kx, ky = W / nx, H / ny; hgt = round(width * H / W); warp, _ = knot_warp()
    y, x = (np.mgrid[0:hgt, 0:width] + .5) * (W / width)
    xu, yu = 2 * x - warp(x, y)[0], 2 * y - warp(x, y)[1]                          # undo the sway (it is small and smooth, so one step does)
    a, b = (xu / kx) % 1.0, (yu / ky) % 1.0; i, j = np.floor(xu / kx), np.floor(yu / ky)
    inside = (j * ky + ky / 2 >= Y0) & (j * ky + ky / 2 <= Y1) & (i * kx + kx / 2 >= X0) & (i * kx + kx / 2 <= X1)
    if KSHAPE == "round": r = knot_dims()[1]; body = np.hypot(a - .5, b - .5) <= r
    elif KSHAPE == "square": q = knot_dims()[0]; body = (a >= q) & (a <= 1 - q) & (b >= q) & (b <= 1 - q)
    else: c = KGAP; body = ~(((b < c) & (a < c - b)) | ((b < c) & (a > 1 - c + b)))
    hgtm = np.sin(PI * np.clip(a, 0, 1)) ** .6 * (.35 + .65 * np.clip(b, 0, 1)) * body * inside
    return hgtm.astype(np.float32)
def cloth_material(img, pmap=None, weave=False):
    """the picture of the carpet on a cloth: the pile map bends the light (bump); the paper round the fringe is see-through;
    weave: rows above the weaving line are not tied yet and show only the warp threads (driven by the frame)"""
    m = bpy.data.materials.get("HC_cloth") or bpy.data.materials.new("HC_cloth"); nt = _nodes(m); Nn = nt.nodes.new; L = nt.links.new
    out = Nn("ShaderNodeOutputMaterial"); bs = Nn("ShaderNodeBsdfPrincipled"); bs.inputs["Roughness"].default_value = 0.95
    if "Specular IOR Level" in bs.inputs: bs.inputs["Specular IOR Level"].default_value = 0.04
    if "Sheen Weight" in bs.inputs: bs.inputs["Sheen Weight"].default_value = 0.12                      # wool catches a little light at a low angle
    uv = Nn("ShaderNodeUVMap"); uv.uv_map = "HC"; tx = Nn("ShaderNodeTexImage"); tx.image = img; tx.extension = "EXTEND"; L(uv.outputs["UV"], tx.inputs["Vector"])
    def M(op, a, b=None):
        n = Nn("ShaderNodeMath"); n.operation = op
        for k, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L(v, n.inputs[k])
        return n.outputs[0]
    sep = Nn("ShaderNodeSeparateXYZ"); L(uv.outputs["UV"], sep.inputs[0]); U, V = sep.outputs[0], sep.outputs[1]
    vb0, vb1 = 1 - Y1 / H, 1 - Y0 / H                                                              # the carpet's body, in the picture's v
    body = M("MULTIPLY", M("GREATER_THAN", V, vb0 - .002), M("LESS_THAN", V, vb1 + .002))
    dist = Nn("ShaderNodeVectorMath"); dist.operation = "DISTANCE"; L(tx.outputs["Color"], dist.inputs[0]); dist.inputs[1].default_value = tuple(PAPERLIN[:3])          # the picture is read in linear colour
    alpha = M("MAXIMUM", body, M("GREATER_THAN", dist.outputs["Value"], 0.07))                     # outside the body only the threads stay
    col = tx.outputs["Color"]
    if weave:
        val = Nn("ShaderNodeValue"); val.name = "HC_weave"; val.label = "weaving line"; val.outputs[0].default_value = 1.0
        ny = round(KNOTS * H / W) if KNOTS else 400; row = M("DIVIDE", M("FLOOR", M("MULTIPLY", V, ny)), ny)
        line = M("ADD", vb0, M("MULTIPLY", val.outputs[0], vb1 - vb0 + .004))                         # rows below this are tied
        tied = M("LESS_THAN", row, line)
        nx_ = KNOTS or 320; warp_ = M("LESS_THAN", M("FRACT", M("MULTIPLY", U, nx_)), 0.24)             # the warp: a thread on every knot's column
        mix = Nn("ShaderNodeMix"); mix.data_type = "RGBA"; L(tied, mix.inputs[0]); mix.inputs[6].default_value = tuple(_mixlin(THREAD)) + (1,); L(col, mix.inputs[7]); col = mix.outputs[2]
        alpha = M("MULTIPLY", alpha, M("MAXIMUM", tied, M("MULTIPLY", warp_, M("MAXIMUM", body, M("GREATER_THAN", V, vb1)))))
    L(col, bs.inputs["Base Color"])
    if pmap is not None:
        pt = Nn("ShaderNodeTexImage"); pt.image = pmap; pt.extension = "EXTEND"; pt.interpolation = "Linear"; pt.image.colorspace_settings.name = "Non-Color"; L(uv.outputs["UV"], pt.inputs["Vector"])
        bp = Nn("ShaderNodeBump"); bp.name = "HC_pile"; bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = 0.012
        L(pt.outputs["Color"], bp.inputs["Height"]); L(bp.outputs["Normal"], bs.inputs["Normal"])
    mx = Nn("ShaderNodeMixShader"); tr = Nn("ShaderNodeBsdfTransparent"); L(alpha, mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(bs.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs["Surface"])
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    return m
def cloth_nodes(ob, motion, frames, ripple, roll):
    """geometry nodes that move the cloth with the frame: fly (waves run across it), unroll (it rolls up from its far end and
    out again). every motion is one whole period over the frames, so the loop has no seam"""
    ng = bpy.data.node_groups.new("HC_motion", "GeometryNodeTree"); N_ = ng.nodes.new; L = ng.links.new
    try: ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    except AttributeError: ng.inputs.new("NodeSocketGeometry", "Geometry"); ng.outputs.new("NodeSocketGeometry", "Geometry")
    gi = N_("NodeGroupInput"); go = N_("NodeGroupOutput"); pos = N_("GeometryNodeInputPosition"); sp = N_("GeometryNodeSetPosition"); st = N_("GeometryNodeInputSceneTime")
    sx = N_("ShaderNodeSeparateXYZ"); L(pos.outputs[0], sx.inputs[0]); X, Y = sx.outputs[0], sx.outputs[1]
    def M(op, a, b=None):
        n = N_("ShaderNodeMath"); n.operation = op
        for k, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L(v, n.inputs[k])
        return n.outputs[0]
    ph = M("MULTIPLY", M("SUBTRACT", st.outputs["Frame"], 1.0), 2 * PI / max(1, frames))             # 0 .. 2π over the frames
    cxw, cyw = W / 2 * UNIT, -H / 2 * UNIT; comb = N_("ShaderNodeCombineXYZ")
    if motion == "fly":
        A = 0.32 * ripple; kx_, ky_ = 2 * PI / (W * UNIT * .9), 2 * PI / (H * UNIT * 1.3)
        wave = M("SINE", M("SUBTRACT", M("ADD", M("MULTIPLY", X, kx_), M("MULTIPLY", Y, ky_)), ph))
        wave2 = M("SINE", M("ADD", M("MULTIPLY", Y, ky_ * 2.1), M("MULTIPLY", ph, 2.0)))
        z = M("ADD", M("MULTIPLY", wave, A), M("MULTIPLY", wave2, A * .35)); L(z, comb.inputs[2])
        L(comb.outputs[0], sp.inputs["Offset"])
    elif motion == "unroll":
        R0 = 0.42; ytop, ybot = -(Y0 - FRINGE) * UNIT, -(Y1 + FRINGE) * UNIT                              # the far end (the top of the sheet) rolls
        r = M("MULTIPLY", M("ADD", M("COSINE", ph), 1.0), 0.5 * roll)                                     # 1 → rolled, 0 → flat, and back: a loop
        ys = M("SUBTRACT", ytop, M("MULTIPLY", r, ytop - ybot))                                           # where the roll starts
        sd = M("MAXIMUM", M("SUBTRACT", Y, ys), 0.0); rr = M("SUBTRACT", R0, M("MULTIPLY", sd, 0.015))       # a spiral, so the turns do not cut each other
        th = M("DIVIDE", sd, rr)
        ny_ = M("ADD", ys, M("MULTIPLY", rr, M("SINE", th))); nz = M("MULTIPLY", rr, M("SUBTRACT", 1.0, M("COSINE", th)))
        on = M("GREATER_THAN", sd, 0.0)
        L(M("MULTIPLY", on, M("SUBTRACT", ny_, Y)), comb.inputs[1]); L(M("MULTIPLY", on, nz), comb.inputs[2]); L(comb.outputs[0], sp.inputs["Offset"])
    L(gi.outputs[0], sp.inputs["Geometry"]); L(sp.outputs["Geometry"], go.inputs[0])
    mod = ob.modifiers.new("HC_motion", "NODES"); mod.node_group = ng; return mod
MOTIONS = [("none", "Still", "No motion"), ("spin", "Spin", "The carpet turns once round, looping"),
           ("fly", "Fly", "A flying carpet: waves run across it and it rises and falls, looping"),
           ("weave", "Weave", "The carpet is woven row by row from the bottom up, on its warp threads"),
           ("unroll", "Unroll", "The carpet unrolls from its far end and rolls up again, looping")]
def to_cloth(scene, coll, pile=0.0, motion="none", frames=96, tilt=0.6, turn=0.0, ripple=1.0, roll=0.8, bake_width=2160):
    """after to_scene() (and to_knots() for the knotted look): render the carpet to a picture and lay it on one cloth — the
    pile standing up if pile > 0 (knotted look only), moving with the frame as motion says. returns how many objects, and the camera"""
    img = _bake(scene, coll, bake_width); clear(coll); pmap = None
    if pile > 0 and KNOTS:
        hm = pile_map(img.size[0]); pm = bpy.data.images.get("HC_pile")
        if pm: bpy.data.images.remove(pm)
        pm = bpy.data.images.new("HC_pile", hm.shape[1], hm.shape[0], alpha=False, float_buffer=True); px = np.ones(hm.shape + (4,), np.float32); px[:, :, :3] = hm[::-1, :, None]
        pm.pixels.foreach_set(px.ravel()); pm.pack(); pmap = pm
    mat = cloth_material(img, pmap, motion == "weave")
    if pmap is not None: mat.node_tree.nodes["HC_pile"].inputs["Strength"].default_value = min(1.0, pile)
    pivot = bpy.data.objects.new("HC_pivot", None); pivot.location = (W / 2 * UNIT, -H / 2 * UNIT, LIFT); pivot.empty_display_size = 0.5; coll.objects.link(pivot)
    y0c, y1c = (Y0 - FRINGE - 4, Y1 + FRINGE + 4) if FRINGE >= 4 else (Y0, Y1)
    gx, gy = (300, round(300 * (y1c - y0c) / (X1 - X0))) if motion in ("fly", "unroll") else (2, 2)
    xs, ys = np.linspace(X0, X1, gx), np.linspace(y0c, y1c, gy); XX, YY = np.meshgrid(xs, ys); V = np.stack([XX.ravel(), YY.ravel()], 1)
    F = [(j * gx + i, j * gx + i + 1, (j + 1) * gx + i + 1, (j + 1) * gx + i) for j in range(gy - 1) for i in range(gx - 1)]
    cloth = solid_object(coll, "HC_cloth", [(V, F, 1.0)], 0.0, 0.0, mat, pivot)
    if motion in ("fly", "unroll"):
        cloth_nodes(cloth, motion, frames, ripple, roll)
        try: cloth.data.shade_smooth()
        except Exception: pass
    top = {"fly": 0.32 * ripple * 1.35 + 0.6, "unroll": 0.42 * 2 + 0.3}.get(motion, 0.05)
    pivot["hc_w"], pivot["hc_h"], pivot["hc_top"] = (X1 - X0) * UNIT, (y1c - y0c) * UNIT, top
    solid_object(coll, "HC_floor", [rect(W / 2 - 40000, H / 2 - 40000, W / 2 + 40000, H / 2 + 40000)], -(160 if motion == "fly" else 2), 0.0, floor_material())
    _lights(coll, low=pmap is not None)
    cam = camera(coll, W / 2, H / 2, max(W, H)); cam["hc_aspect"] = H / W; cam["hc_mode"] = "3d"
    pose(scene, cam, pivot, tilt, turn, frames if motion == "spin" else 0)
    if motion == "fly":                                                                                   # it rises and falls, and leans, as it flies
        for idx, expr in ((2, f"{LIFT} + 0.35*sin(2*pi*(frame-1)/{frames})"),):
            pivot.driver_remove("location", idx); pivot.driver_add("location", idx).driver.expression = expr
        pivot.driver_remove("rotation_euler", 0); pivot.driver_add("rotation_euler", 0).driver.expression = f"0.05*sin(2*pi*(frame-1)/{frames} + 1.2)"
    if motion == "weave":
        d = mat.node_tree.nodes["HC_weave"].outputs[0].driver_add("default_value").driver; d.expression = f"min(1.0, max(0.0, (frame-1)/({frames}*0.85)))"
    if motion != "none": scene.frame_start, scene.frame_end = 1, int(frames)
    return len(coll.objects), cam
def fur_material(img):
    """wool fibres: the carpet's picture read at every fibre's root (hc_uv), darker towards the root where the light does
    not reach, a matte fibre with a little sheen"""
    m = bpy.data.materials.get("HC_fur") or bpy.data.materials.new("HC_fur"); nt = _nodes(m); Nn = nt.nodes.new; L = nt.links.new
    out = Nn("ShaderNodeOutputMaterial"); bs = Nn("ShaderNodeBsdfPrincipled"); bs.inputs["Roughness"].default_value = 1.0
    if "Specular IOR Level" in bs.inputs: bs.inputs["Specular IOR Level"].default_value = 0.02          # wool is matte
    if "Sheen Weight" in bs.inputs: bs.inputs["Sheen Weight"].default_value = 0.6
    at = Nn("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = "hc_uv"
    tx = Nn("ShaderNodeTexImage"); tx.image = img; tx.extension = "EXTEND"; L(at.outputs["Vector"], tx.inputs["Vector"])
    hi = Nn("ShaderNodeHairInfo"); mr = Nn("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.8; mr.inputs["To Max"].default_value = 1.1          # the root a little in shadow, the tip catching the light
    L(hi.outputs["Intercept"], mr.inputs["Value"]); mx = Nn("ShaderNodeVectorMath"); mx.operation = "SCALE"; L(tx.outputs["Color"], mx.inputs[0]); L(mr.outputs["Result"], mx.inputs["Scale"])
    L(mx.outputs["Vector"], bs.inputs["Base Color"]); L(bs.outputs[0], out.inputs["Surface"]); return m
def fur_nodes(ob, src, length, density, mess, comb=0.3, splay=0.55):
    """the wool, grown by Geometry Nodes on the carpet's face as a carpet is knotted: a tuft at every knot. points are
    scattered over the face (density fibres to a knot); each fibre belongs to the knot it stands in, splays out from that
    knot's middle (splay), leans a little down the carpet (the pile has a direction, comb) and every way at random (mess),
    is a different length, bent, thin, thinner at the tip; it takes its colour from the picture at its knot's middle (hc_uv),
    so a tuft is one colour, as a knot is one wool. from above the knots show as small bursts. ob is a hair (Curves)
    object, as only hair renders as fibres; src the carpet's face (a mesh in the same place, not rendered). the viewport
    shows a twelfth of the fibres"""
    nxk = KNOTS or 320; kx = W / nxk * UNIT; ky = H / round(nxk * H / W) * UNIT; knot = kx; Lf = length * knot
    ng = bpy.data.node_groups.new("HC_fur", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes.new; Lk = ng.links.new; go = N("NodeGroupOutput"); N("NodeGroupInput")
    def mth(op, a, b=None, c=None, vec=False):
        n = N("ShaderNodeVectorMath" if vec else "ShaderNodeMath"); n.operation = op
        for k, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float, tuple)): n.inputs[k].default_value = v
            else: Lk(v, n.inputs[k])
        return n.outputs[0] if not (vec and op in ("LENGTH", "DOT_PRODUCT", "DISTANCE")) else n.outputs["Value"]
    vp = N("GeometryNodeIsViewport"); sw = N("GeometryNodeSwitch"); sw.input_type = "FLOAT"; dens = density / (kx * ky)
    sw.inputs["False"].default_value = dens; sw.inputs["True"].default_value = dens / 12; Lk(vp.outputs[0], sw.inputs["Switch"])
    oi = N("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = src; oi.transform_space = "RELATIVE"
    dist = N("GeometryNodeDistributePointsOnFaces"); dist.distribute_method = "RANDOM"; Lk(oi.outputs["Geometry"], dist.inputs["Mesh"]); Lk(sw.outputs[0], dist.inputs["Density"]); dist.inputs["Seed"].default_value = 7 + SEED
    pos = N("GeometryNodeInputPosition"); sep = N("ShaderNodeSeparateXYZ"); Lk(pos.outputs[0], sep.inputs[0]); X, Y = sep.outputs[0], sep.outputs[1]
    cx = mth("MULTIPLY", mth("ADD", mth("FLOOR", mth("DIVIDE", X, kx)), 0.5), kx)                         # the middle of the knot it stands in
    cy = mth("MULTIPLY", mth("ADD", mth("FLOOR", mth("DIVIDE", Y, ky)), 0.5), ky)
    cu = N("ShaderNodeCombineXYZ"); Lk(mth("DIVIDE", cx, W * UNIT), cu.inputs[0]); Lk(mth("ADD", mth("DIVIDE", cy, H * UNIT), 1.0), cu.inputs[1])
    st = N("GeometryNodeStoreNamedAttribute"); st.data_type = "FLOAT_VECTOR"; st.domain = "POINT"; st.inputs["Name"].default_value = "hc_uv"
    Lk(dist.outputs["Points"], st.inputs["Geometry"]); Lk(cu.outputs[0], st.inputs["Value"])
    line = N("GeometryNodeCurvePrimitiveLine"); line.inputs["End"].default_value = (0, 0, 1)
    rs = N("GeometryNodeResampleCurve"); Lk(line.outputs[0], rs.inputs["Curve"]); rs.inputs["Count"].default_value = 4
    dv = N("ShaderNodeCombineXYZ"); Lk(mth("MULTIPLY", mth("SUBTRACT", X, cx), 2 * splay / kx), dv.inputs[0]); Lk(mth("MULTIPLY", mth("SUBTRACT", Y, cy), 2 * splay / ky), dv.inputs[1])
    rv = N("FunctionNodeRandomValue"); rv.data_type = "FLOAT_VECTOR"; rv.inputs["Min"].default_value = (-mess, -mess - comb, 1.0); rv.inputs["Max"].default_value = (mess, mess - comb, 1.0)
    al = N("FunctionNodeAlignRotationToVector"); al.axis = "Z"; Lk(mth("ADD", dv.outputs[0], rv.outputs["Value"], vec=True), al.inputs["Vector"])
    rl = N("FunctionNodeRandomValue"); rl.data_type = "FLOAT"; rl.inputs[2].default_value = 0.75 * Lf; rl.inputs[3].default_value = 1.25 * Lf; rl.inputs["Seed"].default_value = 3
    ip = N("GeometryNodeInstanceOnPoints"); Lk(st.outputs[0], ip.inputs["Points"]); Lk(rs.outputs[0], ip.inputs["Instance"]); Lk(al.outputs[0], ip.inputs["Rotation"]); Lk(rl.outputs[1], ip.inputs["Scale"])
    ri = N("GeometryNodeRealizeInstances"); Lk(ip.outputs[0], ri.inputs[0])
    sp = N("GeometryNodeSplineParameter"); rad = N("GeometryNodeSetCurveRadius"); Lk(ri.outputs[0], rad.inputs["Curve"])
    Lk(mth("MULTIPLY", mth("SUBTRACT", 1.0, mth("MULTIPLY", sp.outputs["Factor"], 0.65)), 0.075 * knot), rad.inputs["Radius"])
    nz = N("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6 / max(Lf, 1e-4); pos2 = N("GeometryNodeInputPosition"); Lk(pos2.outputs[0], nz.inputs["Vector"])
    bend = mth("SCALE", mth("SUBTRACT", nz.outputs["Color"], (0.5, 0.5, 0.5), vec=True), None, vec=True)
    Lk(mth("MULTIPLY", mth("MULTIPLY", sp.outputs["Factor"], sp.outputs["Factor"]), Lf * (0.3 + 1.0 * mess)), bend.node.inputs["Scale"])
    sps = N("GeometryNodeSetPosition"); Lk(rad.outputs[0], sps.inputs["Geometry"]); Lk(bend, sps.inputs["Offset"])
    sm = N("GeometryNodeSetMaterial"); Lk(sps.outputs[0], sm.inputs["Geometry"]); sm.inputs["Material"].default_value = bpy.data.materials["HC_fur"]
    Lk(sm.outputs[0], go.inputs[0])
    mod = ob.modifiers.new("HC_fur", "NODES"); mod.node_group = ng; return mod
FUR_FILL = 2.6          # measured: with it the wool from above has the knotted render's colours (see the test "fur")
def to_fur(scene, coll, length=1.5, density=14.0, mess=0.35, tilt=0.6, turn=0.0, bake_width=2160):
    """after to_scene() (and to_knots() for the knotted look): render the carpet to a picture, lay it on a cloth, and grow
    real wool on it — fibres length knots long (length 1-2 a close pile where the word reads, 4-8 a shag), density fibres
    to a knot, each coloured by the picture at its root. lit by a low sun that rakes across the pile, and seen from straight
    above with the flat print's own camera (from above the wool shows in the lean of the pile, the scatter of the fibres and
    the shadows of the low sun). returns how many objects, and the camera"""
    img = _bake(scene, coll, bake_width); clear(coll)
    base = cloth_material(img, None, False); fm = fur_material(img)
    pivot = bpy.data.objects.new("HC_pivot", None); pivot.location = (W / 2 * UNIT, -H / 2 * UNIT, LIFT); pivot.empty_display_size = 0.5; coll.objects.link(pivot)
    y0c, y1c = (Y0 - FRINGE - 4, Y1 + FRINGE + 4) if FRINGE >= 4 else (Y0, Y1)
    solid_object(coll, "HC_cloth", [rect(X0, y0c, X1, y1c)], 0.0, 0.0, base, pivot)
    src = solid_object(coll, "HC_fur_face", [rect(X0, Y0, X1, Y1)], 0.02, 0.0, fm, pivot); src.hide_render = True; src.display_type = "WIRE"
    fur = bpy.data.objects.new("HC_fur", bpy.data.hair_curves.new("HC_fur")); fur.data.materials.append(fm); coll.objects.link(fur)
    fur.location = src.location; fur.parent = pivot; fur.matrix_parent_inverse = src.matrix_parent_inverse.copy(); fur_nodes(fur, src, length, density, mess)
    knot = W / (KNOTS or 320); top = length * knot * 1.3 * UNIT
    pivot["hc_w"], pivot["hc_h"], pivot["hc_top"] = (X1 - X0) * UNIT, (y1c - y0c) * UNIT, top
    solid_object(coll, "HC_floor", [rect(W / 2 - 40000, H / 2 - 40000, W / 2 + 40000, H / 2 + 40000)], -2, 0.0, floor_material())
    _lights(coll, low=True); bpy.data.objects["HC_fill"].data.energy *= FUR_FILL          # the pile shades itself: more light from the sky, so the wool keeps the carpet's colours
    cam = camera(coll, W / 2, H / 2, max(W, H)); cam["hc_aspect"] = H / W; cam["hc_mode"] = "3d"          # seen from straight above, as the print: the flat camera, the whole sheet in frame
    return len(coll.objects), cam
def to_relief(scene, coll, step=6.0, tilt=0.6, turn=0.0, frames=0, bake_width=2160):
    """after to_scene(): render the flat carpet to a picture, take the flat layers away, and build the carpet again with
    height — every level a step of `step` design units — carrying that picture on top, lit by a sun, on a floor of paper.
    returns how many objects, and the camera"""
    from mathutils import Vector
    img = _bake(scene, coll, bake_width); clear(coll)
    mat = relief_material(img); lv_pieces = relief_levels(); top = max([level_height(lv, step) for lv in lv_pieces] or [0.0]); base = max(step * 1.5, 6.0)
    pivot = bpy.data.objects.new("HC_pivot", None); pivot.location = (W / 2 * UNIT, -H / 2 * UNIT, LIFT); pivot.empty_display_size = 0.5; coll.objects.link(pivot)
    pivot["hc_w"], pivot["hc_h"], pivot["hc_top"] = W * UNIT, H * UNIT, top * UNIT
    solid_object(coll, "HC_base", [rect(0, 0, W, H)], 0.0, base, mat, pivot); n = 2
    for lv in sorted(lv_pieces): h = level_height(lv, step); n += solid_object(coll, f"HC_relief_{lv:02d}", lv_pieces[lv], h, h, mat, pivot) is not None
    fl = solid_object(coll, "HC_floor", [rect(W / 2 - 40000, H / 2 - 40000, W / 2 + 40000, H / 2 + 40000)], -base - 0.2, 0.0, floor_material())
    _lights(coll)
    cam = camera(coll, W / 2, H / 2, max(W, H)); cam["hc_aspect"] = H / W; cam["hc_mode"] = "3d"
    pose(scene, cam, pivot, tilt, turn, frames); return n + 4, cam

# ================================================================ separations: a picture per drum for the riso, a drawing per pen for the plotter
SEPARATION = [("yellow", "Yellow"), ("pink", "Fluorescent Pink"), ("aqua", "Aqua"), ("blue", "Blue")]          # printed (and plotted) in this order, light to dark
PEN_ANGLE = {"yellow": 0.0, "pink": 45.0, "aqua": 90.0, "blue": 135.0}                                       # each pen hatches its own way, so where two inks meet they cross
PAPERS = {"A4": (210.0, 297.0), "A3": (297.0, 420.0), "A2": (420.0, 594.0)}
BAYER8 = [0, 4, 2, 6, 1, 5, 3, 7]
def _plate_source(scene, knotted):
    """a fresh copy of the carpet laid out last, in a collection of its own, to read the inks from"""
    tmp = bpy.data.collections.new("Haim Plates"); scene.collection.children.link(tmp); to_scene(tmp)
    if knotted and KNOTS: to_knots(scene, tmp)
    return tmp
def _drop(tmp): clear(tmp); bpy.data.collections.remove(tmp)
def _save_png(path, gray=None, rgb=None):
    a = gray if gray is not None else rgb; h, w = a.shape[:2]; img = bpy.data.images.new("HC_out", w, h, alpha=False); img.colorspace_settings.name = "Non-Color"
    px = np.ones((h, w, 4), np.float32); px[:, :, :3] = gray[:, :, None] if gray is not None else rgb
    img.pixels.foreach_set(px[::-1].ravel()); img.filepath_raw = path; img.file_format = "PNG"; img.save(); bpy.data.images.remove(img)
def _srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - .055)
def riso_layers(scene, folder, width_px, knotted, stem):
    """the carpet laid out last, as masters for the risograph: one grey PNG per drum (black = full ink, grey = less ink,
    white = none), numbered in the order to print them, and a preview of the drums printed over each other on the paper.
    a drum with no ink is left out. returns the paths written"""
    os.makedirs(folder, exist_ok=True); tmp = _plate_source(scene, knotted)
    try: nx = int(width_px); ny = round(nx * H / W); D = plates(scene, tmp, nx, ny, smooth=True)
    finally: _drop(tmp)
    out, notes, n = [], [], 0
    for ink, name in SEPARATION:
        if D[ink].max() < 0.02: continue
        n += 1; p = os.path.join(folder, f"{stem}_{n}_{ink}.png"); _save_png(p, gray=1.0 - D[ink]); out.append(p)
        notes.append(f"{n}. {name} ({INK[ink]})  —  {os.path.basename(p)}  —  ink on {100 * float((D[ink] > .02).mean()):.0f}% of the sheet")
    lin_ = np.ones((ny, nx, 3)) * np.array(PAPERLIN[:3])
    for ink, _ in SEPARATION: lin_ *= 1.0 - D[ink][:, :, None] * (1.0 - np.array(INKLIN[ink][:3]))
    p = os.path.join(folder, f"{stem}_preview.png"); _save_png(p, rgb=_srgb(lin_)); out.append(p)
    with open(os.path.join(folder, f"{stem}_how_to_print.txt"), "w", encoding="utf-8") as f:
        f.write(f"Riso masters, {nx} x {ny} px ({nx / (W / 1080 * 297 / 25.4):.0f} dpi if printed 297 mm wide).\n"
                "Each PNG is one drum: black = full ink, grey = less ink (the press screens it), white = paper. Print in this order:\n\n" + "\n".join(notes) +
                "\n\nThe registration is the edge of the image: every master is the same size and lines up with the others.\n"
                f"{os.path.basename(p)} shows the drums printed over each other, as the press would.\n")
    return out
def _hatch(cov, mmpx, ang, gap, min_len):
    """lines across a grey picture of one ink. line k is drawn only where the ink is stronger than its own threshold,
    the thresholds taken in a scattered order, so full ink gets every line and a light tone fewer of them"""
    ny, nx = cov.shape; a = math.radians(ang); u = np.array([math.cos(a), math.sin(a)]); nrm = np.array([-u[1], u[0]])
    cs = np.array([[0, 0], [nx * mmpx, 0], [0, ny * mmpx], [nx * mmpx, ny * mmpx]]); dn, du = cs @ nrm, cs @ u
    ts = np.arange(du.min(), du.max(), mmpx * .5); segs = []
    for k, d in enumerate(np.arange(dn.min() + gap / 2, dn.max(), gap)):
        P = d * nrm[None, :] + ts[:, None] * u[None, :]; ix = np.floor(P[:, 0] / mmpx).astype(int); iy = np.floor(P[:, 1] / mmpx).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < nx) & (iy < ny); on = np.zeros(len(ts), np.int8); on[ok] = cov[iy[ok], ix[ok]] > (BAYER8[k % 8] + .5) / 8
        e = np.diff(np.concatenate([[0], on, [0]])); st, en = np.nonzero(e == 1)[0], np.nonzero(e == -1)[0] - 1
        row = [np.array([P[s], P[t]]) for s, t in zip(st, en) if (t - s) * mmpx * .5 >= min_len]
        segs += row if k % 2 == 0 else [q[::-1] for q in row[::-1]]          # back and forth, so the pen does not travel back
    return segs
_MS = {1: [(3, 2)], 2: [(2, 1)], 3: [(3, 1)], 4: [(0, 1)], 5: [(0, 1), (3, 2)], 6: [(0, 2)], 7: [(0, 3)], 8: [(0, 3)], 9: [(0, 2)], 10: [(0, 3), (1, 2)], 11: [(0, 1)], 12: [(3, 1)], 13: [(1, 2)], 14: [(3, 2)]}
def _contours(v, lvl):
    """where a grey picture crosses lvl, as polylines in pixel units (marching squares)"""
    TL, TR, BR, BL = v[:-1, :-1], v[:-1, 1:], v[1:, 1:], v[1:, :-1]; case = (TL > lvl) * 8 + (TR > lvl) * 4 + (BR > lvl) * 2 + (BL > lvl) * 1
    def ept(e, J, I):
        p, q = ((TL, TR), (TR, BR), (BL, BR), (TL, BL))[e]; p, q = p[J, I], q[J, I]; t = np.where(q != p, (lvl - p) / np.where(q != p, q - p, 1), .5)
        return np.stack([I + t, J + 0.0 * t] if e == 0 else [I + 1.0 + 0 * t, J + t] if e == 1 else [I + t, J + 1.0 + 0 * t] if e == 2 else [I + 0.0 * t, J + t], 1)
    S = []
    for c, pairs in _MS.items():
        J, I = np.nonzero(case == c)
        for e0, e1 in pairs: S.append(np.stack([ept(e0, J, I), ept(e1, J, I)], 1))
    if not S: return []
    S = np.concatenate(S); key = lambda p: (round(p[0], 4), round(p[1], 4)); ends = {}
    for i, (a, b) in enumerate(S): ends.setdefault(key(a), []).append(i); ends.setdefault(key(b), []).append(i)
    used = np.zeros(len(S), bool); out = []
    for i in range(len(S)):
        if used[i]: continue
        used[i] = True; line = [S[i][0], S[i][1]]
        for back in (False, True):
            while True:
                p = line[0] if back else line[-1]; nxt = None
                for j in ends.get(key(p), []):
                    if not used[j]: nxt = j; break
                if nxt is None: break
                used[nxt] = True; a, b = S[nxt]; q = b if key(a) == key(p) else a
                if back: line.insert(0, q)
                else: line.append(q)
        out.append(np.array(line[::max(1, 1)]))
    return out
def _svg(path, wmm, hmm, layers, pen):
    o = ['<?xml version="1.0" encoding="UTF-8"?>', f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="{wmm:g}mm" height="{hmm:g}mm" viewBox="0 0 {wmm:g} {hmm:g}">']
    for n, hexc, name, polys in layers:
        o.append(f'<g inkscape:groupmode="layer" inkscape:label="{n} {name}" id="layer{n}" fill="none" stroke="{hexc}" stroke-width="{pen:g}" stroke-linecap="round" stroke-linejoin="round">')
        for c in range(0, len(polys), 500): o.append('<path d="' + " ".join("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pl) for pl in polys[c:c + 500]) + '"/>')
        o.append("</g>")
    o.append("</svg>"); open(path, "w", encoding="utf-8").write("\n".join(o))
def _hex(lin_rgb): c = np.round(_srgb(np.asarray(lin_rgb)[:3]) * 255).astype(int); return "#%02X%02X%02X" % tuple(c)
def _mixlin(rec):
    """the colour a recipe of inks gives on the paper, linear"""
    c = np.array(PAPERLIN[:3])
    for k, s_ in rec: c = c * (1.0 - s_ * (1.0 - np.array(INKLIN[k][:3])))
    return c
KNOT_INK = 0.9            # (at the default pile; see knot_ink()) a knot of the knotted render carries this much of its ink on average (less at its top: the rows of pile). measured on the
                          # Kashan render, knot by knot: with 0.9 the pens come within 0.013 of the render's colours, with 1.0 they were 0.139 off
def wool_palette(D, inside, max_pens=8, minshare=0.002, scale=1.0):
    """every knot of a carpet is one wool, and so here every place takes one pen: the carpet colour (of those the carpet
    uses) that comes nearest to its colour. a colour on fewer than minshare of the places is given to the nearest other one,
    and at most max_pens pens are kept. returns the class of every place (0 = paper, no pen) and the pens,
    lightest first, as (class, name, linear colour)"""
    names = list(INK); col = np.ones(D[names[0]].shape + (3,)) * np.array(PAPERLIN[:3])
    for k in names: col = col * (1.0 - scale * D[k][:, :, None] * (1.0 - np.array(INKLIN[k][:3])))
    cand = [("paper", np.array(PAPERLIN[:3]))]
    for nm in sorted(USED):
        rec = _col(nm) if nm in COL else []
        if rec: cand.append((nm, _mixlin([(k, v * scale) for k, v in rec])))
    S = _srgb(col).astype(np.float32); C = _srgb(np.array([c for _, c in cand])).astype(np.float32); allowed = np.ones(len(cand), bool)
    def assign():
        best = np.zeros(S.shape[:2], np.int16); bd = np.full(S.shape[:2], np.inf, np.float32)
        for i in np.nonzero(allowed)[0]:
            d = ((S - C[i]) ** 2).sum(-1); m = d < bd; best[m] = i; bd[m] = d[m]
        return best
    while True:
        cls = assign(); cnt = np.bincount(cls[inside], minlength=len(cand)); share = cnt / max(1, int(inside.sum()))
        live = [i for i in range(1, len(cand)) if allowed[i]]; rare = [i for i in live if share[i] < minshare]
        if not rare and len(live) <= max_pens: break
        allowed[min(rare or live, key=lambda i: cnt[i])] = False
    # colours the carpet really has that no named colour comes near (the small word glazed over the red, the darker tone
    # bands): where many places are far from their pen, their colour becomes a pen of its own, while there are pens to spare
    rng = np.random.default_rng(5); Y = np.array([.2126, .7152, .0722], np.float32); names_ = {nm: _srgb(c) for nm, c in cand[1:]}
    while sum(allowed[1:]) < max_pens:
        e = np.sqrt(((S - C[cls]) ** 2).sum(-1)); far = inside & (e > 0.055)
        if far.sum() < minshare * inside.sum(): break
        X = S[far]; X = X[rng.choice(len(X), min(len(X), 20000), replace=False)]; k = min(3, max_pens - int(sum(allowed[1:])))
        cent = X[rng.choice(len(X), k, replace=False)]
        for _ in range(12):
            lab_ = ((X[:, None, :] - cent[None]) ** 2).sum(-1).argmin(1); cent = np.array([X[lab_ == j].mean(0) if (lab_ == j).any() else cent[j] for j in range(k)])
        live_ = C[np.nonzero(allowed)[0]]; sizes = np.bincount(lab_, minlength=k)
        far_c = [j for j in np.argsort(-sizes) if np.sqrt(((live_ - cent[j]) ** 2).sum(-1)).min() > 0.09 and sizes[j] >= minshare * inside.sum() * len(X) / max(1, far.sum())]
        if not far_c: break                                       # what is left is shades of pens already there: a pen of its own is not worth it
        newc = cent[far_c[0]].astype(np.float32)
        near = min(names_, key=lambda nm: float(((names_[nm] - newc) ** 2).sum())); light = float(newc @ Y) - float(names_[near] @ Y)
        cand.append(((("light " if light > 0 else "dark ") + near), _unsrgb(newc))); C = np.vstack([C, newc[None]]); allowed = np.append(allowed, True)
        cls = assign(); cnt = np.bincount(cls[inside], minlength=len(cand))
    while True:                                                   # a pen with almost nothing to draw is given to the nearest other
        live = [i for i in range(1, len(cand)) if allowed[i]]; rare = [i for i in live if cnt[i] < minshare * inside.sum()]
        if not rare: break
        allowed[min(rare, key=lambda i: cnt[i])] = False; cls = assign(); cnt = np.bincount(cls[inside], minlength=len(cand))
    cls = np.where(inside, cls, 0)
    pens = sorted([i for i in range(1, len(cand)) if allowed[i] and cnt[i] > 0], key=lambda i: -float(C[i] @ Y))
    return cls, [(i, cand[i][0], cand[i][1]) for i in pens]
def _unsrgb(x): x = np.clip(np.asarray(x, float), 0, 1); return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def knot_error(D, inside, cls=None, pens=None, ON=None, scale=1.0):
    """how far, on average, the colour a plot gives each place is from the colour of the carpet there (sRGB, 0..1)"""
    names = list(INK); col = np.ones(D[names[0]].shape + (3,)) * np.array(PAPERLIN[:3])
    for k in names: col = col * (1.0 - scale * D[k][:, :, None] * (1.0 - np.array(INKLIN[k][:3])))
    if ON is not None:                                             # the four pens laid over each other
        got = np.ones_like(col) * np.array(PAPERLIN[:3])
        for k in names: got = np.where(ON[k][:, :, None], got * np.array(INKLIN[k][:3]), got)
    else:
        lut = {0: np.array(PAPERLIN[:3])}; lut.update({i: c for i, _, c in pens}); got = np.zeros_like(col)
        for i, c in lut.items(): got[cls == i] = c
    d = np.sqrt(((_srgb(col) - _srgb(got)) ** 2).sum(-1)); return float(d[inside].mean())
STITCH = {"yellow": ("^", 0.0), "pink": ("v", 0.0), "aqua": ("^", -0.14), "blue": ("v", 0.14)}         # how each pen ties its knot: a V or a Λ, raised or lowered a little
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
def wools(D, inside):
    """every knot of a carpet is one wool. for every knot: the set of pens whose colours, laid over each other, come nearest
    to the colour of the knot. returns {ink: bool array (ny, nx)}"""
    names = list(INK); pap = np.array(PAPERLIN[:3]); cs = {k: np.array(INKLIN[k][:3]) for k in names}
    col = np.ones(D[names[0]].shape + (3,)) * pap
    for k in names: col = col * (1.0 - D[k][:, :, None] * (1.0 - cs[k]))
    combos = [[k for k, b in zip(names, bits) if b] for bits in np.ndindex(*(2,) * len(names))]; cc = []
    for cb in combos:
        c = pap.copy()
        for k in cb: c = c * cs[k]
        cc.append(c)
    d = ((_srgb(col)[:, :, None, :] - _srgb(np.array(cc))[None, None, :, :]) ** 2).sum(-1); best = d.argmin(-1)
    return {k: inside & np.isin(best, [i for i, cb in enumerate(combos) if k in cb]) for k in names}
def stitch_cover(kmm_x, kmm_y, pen):
    """how much of a knot one V of this pen covers, and how many Vs a knot takes to be about as full as a knot of the render"""
    c1 = min(1.0, 2 * math.hypot(kmm_x / 2, 0.72 * kmm_y) * pen / (kmm_x * kmm_y)); P = int(np.clip(round(0.85 / max(c1, 1e-3)), 1, 3))
    return c1, P, min(1.0, c1 * P)
def _stitches(on, kx, ky, shape, phase, ox, oy, warp, passes=1):
    """a pen's knots, row by row: a V (or a Λ) for every knot that has this pen's wool, the knots of one run drawn as one
    zigzag without lifting the pen; with passes > 1 every knot is tied that many times, the Vs set one under the other"""
    if passes > 1:
        out_ = []; d = 0.72 / passes
        for q in range(passes): out_ += _stitches(on, kx, ky, shape, phase + (q - (passes - 1) / 2) * d, ox, oy, warp)
        return out_
    ny, nx = on.shape; polys = []
    a, b = (.14, .86) if shape == "v" else (.86, .14)
    for j in range(ny):
        e = np.diff(np.concatenate([[0], on[j].astype(np.int8), [0]])); row = []
        for s0, t0 in zip(np.nonzero(e == 1)[0], np.nonzero(e == -1)[0]):
            xs = np.concatenate([[s0], np.repeat(np.arange(s0, t0) + .5, 1), np.arange(s0 + 1, t0 + 1)]); xs = np.empty(2 * (t0 - s0) + 1); xs[0::2] = np.arange(s0, t0 + 1); xs[1::2] = np.arange(s0, t0) + .5
            ys = np.empty_like(xs); ys[0::2] = j + a + phase; ys[1::2] = j + b + phase
            X, Y = warp(xs * kx, ys * ky); row.append(np.stack([X, Y], 1))
        polys += row if j % 2 == 0 else [q[::-1] for q in row[::-1]]
    return polys
def plot_layers(scene, folder, stem, knotted, paper="A3", margin=15.0, pen=0.5, outline=True, overlap=0.85, stitch_knots=0, pens="wools", max_pens=8):
    """the carpet laid out last, as drawings for a pen plotter: one layer per pen, in mm, on the paper chosen.
    pens = "wools": one pen for every colour of the carpet, every place drawn by exactly one pen, as every knot is one wool —
    the plot has the carpet's own colours. pens = "inks": the four riso inks, drawn over each other.
    knotted: the carpet is tied knot by knot on the same knot grid as the knotted render (stitch_knots 0), every knot a V.
    flat: every colour is filled with lines and outlined. writes one SVG with every pen as a layer and one SVG per pen.
    returns the paths, and the length each pen draws in metres"""
    os.makedirs(folder, exist_ok=True); pw, ph = PAPERS[paper]; s = min((pw - 2 * margin) / W, (ph - 2 * margin) / H); dw, dh = W * s, H * s; ox, oy = (pw - dw) / 2, (ph - dh) / 2
    knots = knotted and KNOTS
    if knots:                                                      # the carpet effect: every knot a stitch
        nx = int(stitch_knots or KNOTS); ny = round(nx * H / W); tmp = _plate_source(scene, False)
        try: D = plates(scene, tmp, nx, ny)
        finally: _drop(tmp)
        kx, ky = W / nx, H / ny; cxs = (np.arange(nx) + .5) * kx; cys = (np.arange(ny) + .5) * ky; inside = ((cys >= Y0) & (cys <= Y1))[:, None] & ((cxs >= X0) & (cxs <= X1))[None, :]
        D = knot_inks(D, inside); kw_, _ = knot_warp()                       # the same knots, wear, fade and sway as the knotted render
        def warp(x, y): x2, y2 = kw_(x, y); return ox + x2 * s, oy + y2 * s
    else:
        mmpx = min(pen / 3, 0.15); nx = int(round(dw / mmpx)); ny = int(round(dh / mmpx)); mmpx = dw / nx
        tmp = _plate_source(scene, False)
        try: D = plates(scene, tmp, nx, ny, smooth=pens != "wools")          # one pen per place needs sharp edges: no soft pixels between colours
        finally: _drop(tmp)
        inside = np.ones((ny, nx), bool)
    layers, n, out, lengths = [], 0, [], {}; err = None
    def fringe():
        P_ = []; fr = np.random.default_rng(77 + SEED)
        for edge, sgn in ((Y0, -1), (Y1, 1)):
            for x in np.arange(X0 + kx, X1 - kx * .5, kx * 1.5):
                L = FRINGE * fr.uniform(0.82, 1.04); sw = fr.uniform(-1, 1) * (2.0 + 7.0 * HAND); t = np.linspace(0, 1, 8)
                X, Y = warp(x + sw * t * t, np.full_like(t, edge) + sgn * L * t); P_.append(np.stack([X, Y], 1))
        return P_
    def put(n_, hexc, name, key, polys):
        key = key.replace(" ", "_"); key = key if key not in lengths else f"{key}_{n_}"          # two pens may come near the same named colour
        layers.append((n_, hexc, name, polys)); lengths[key] = sum(float(np.hypot(*np.diff(q, axis=0).T).sum()) for q in polys) / 1000
        p_ = os.path.join(folder, f"{stem}_pen{n_}_{key}.svg"); _svg(p_, pw, ph, [layers[-1]], pen); out.append(p_)
    if pens == "wools":
        sc_ = knot_ink() if knots else 1.0; cls, pal = wool_palette(D, inside, max_pens, scale=sc_); err = knot_error(D, inside, cls, pal, scale=sc_); err4 = knot_error(D, inside, ON=wools(D, inside), scale=sc_)
        for n, (i, wname, lc_) in enumerate(pal, 1):
            on = cls == i
            if knots: polys = _stitches(on, kx, ky, "v", 0.0, ox, oy, warp, stitch_cover(kx * s, ky * s, pen)[1])
            else:
                polys = [q + [ox, oy] for q in _hatch(on.astype(np.float32), mmpx, (45.0, 135.0, 0.0, 90.0)[(n - 1) % 4], pen * overlap, pen * .6)]
                if outline: polys += [(q + .5) * mmpx + [ox, oy] for q in _contours(on.astype(np.float32), 0.5) if len(q) > 2 and float(np.hypot(*np.diff(q, axis=0).T).sum()) * mmpx > 2 * pen]
            put(n, _hex(lc_), wname.capitalize(), wname, polys)
        if knots and FRINGE >= 4: n += 1; put(n, _hex(_mixlin(THREAD)), "Fringe", "fringe", fringe())
    ON = wools(D, inside) if knots and pens != "wools" else None
    for ink, name in (SEPARATION if pens != "wools" else []):
        cov = ON[ink] if knots else D[ink]
        if cov.max() < (.5 if knots else .02): continue
        n += 1
        if knots:
            polys = _stitches(cov, kx, ky, STITCH[ink][0], STITCH[ink][1], ox, oy, warp)
            if ink == "yellow" and FRINGE >= 4: polys += fringe()                # the fringe, drawn with the lightest pen
        else: polys = [q + [ox, oy] for q in _hatch(cov, mmpx, PEN_ANGLE[ink], pen * overlap, pen * .6)]
        if outline and not knots: polys += [(q + .5) * mmpx + [ox, oy] for q in _contours(cov, 0.88) if len(q) > 2]
        put(n, INK[ink], name, ink, polys)
    if knots and pens != "wools": err = knot_error(D, inside, ON=ON)
    p = os.path.join(folder, f"{stem}_all_pens.svg"); _svg(p, pw, ph, layers, pen); out.insert(0, p)
    head = f"Pen plotter drawings on {paper} ({pw:g} x {ph:g} mm), the carpet {dw:.0f} x {dh:.0f} mm, pen {pen:g} mm.\n"
    if knots:
        c1, P_, cv = stitch_cover(W / nx * s, H / ny * s, pen)
        head += (f"Tied as a carpet: {nx} x {ny} knots (the knot grid of the knotted render), every knot {W / nx * s:.2f} x {H / ny * s:.2f} mm, drawn as {'a V' if P_ == 1 else f'{P_} Vs one under the other'}"
                 f" — the pen covers about {100 * cv:.0f}% of a knot (a knot of the render about 85%); a row of knots of one colour is one zigzag without lifting the pen.\n")
    else: head += f"Every colour filled with lines {pen * overlap:.2f} mm apart" + (" and outlined" if outline else "") + ".\n"
    if pens == "wools": head += (f"One pen for every colour of the carpet — every {'knot' if knots else 'place'} is drawn by one pen only, as every knot of a carpet is one wool. "
                                 f"Load pens as near as you can to the colours below.\nOn average a {'knot' if knots else 'place'} is {err:.3f} away from the colour of the carpet (sRGB, 0 = exact; with the four inks drawn over each other it would be {err4:.3f}).\n")
    else: head += "The four riso inks, drawn over each other" + (f"; on average a knot is {err:.3f} away from the colour of the carpet (sRGB).\n" if err is not None else ".\n")
    with open(os.path.join(folder, f"{stem}_how_to_plot.txt"), "w", encoding="utf-8") as f:
        f.write(head + f"\n{os.path.basename(p)} holds every pen as a layer (Inkscape / AxiDraw / vpype layers); the other files are one pen each. Plot in this order, light to dark:\n\n" +
                "\n".join(f"{n_}. {name} ({hexc}) — {L_:.1f} m of line, {len(pl_)} pen-downs" for (n_, hexc, name, pl_), L_ in zip(layers, lengths.values())) +
                "\n\nEvery layer lines up with the others on the same sheet.\n")
    return out, lengths

# ================================================================ the board: many carpets side by side, to choose from
HEBNUM = ["א", "ב", "ג", "ד", "ה", "ו", "ז", "ח", "ט", "י", "יא", "יב", "יג", "יד", "טו", "טז", "יז", "יח", "יט", "כ", "כא", "כב", "כג", "כד", "כה", "כו", "כז", "כח", "כט", "ל"]
def _label(text, xr, yc, cap):
    """a line of Haim letters, set from the right"""
    out = []; x = xr
    for ch in text:
        if ch not in PATHS: x -= cap * 0.4; continue
        w = gw(ch, cap); out.append(glyph(ch, x - w / 2, yc, cap)); x -= w + cap * 0.1
    return out
def board(scene, sets, path, word="אגאב", fmt="post", width_px=3600, cols=5, common=None, progress=None):
    """lay out every carpet in sets (settings for make()) side by side, numbered from the right in Hebrew with the carpet's
    name, render them as one picture to path, then take them away again and put the scene's camera and size back.
    returns the size of the picture"""
    coll = bpy.data.collections.get("Haim Board") or bpy.data.collections.new("Haim Board")
    if coll.name not in scene.collection.children: scene.collection.children.link(coll)
    clear(coll); keep = (scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath)
    heb = {c[0]: c[4] for c in CARPETS}; GAP, LAB, OY = 70.0, 110.0, 6000.0; rows = math.ceil(len(sets) / cols); labels, grey, mat = [], [], []
    for i, st in enumerate(sets):
        a = dict(common or {}); a.update(st); make(word=word, fmt=fmt, **a)
        TW, TH = W, H; r, c = divmod(i, cols); x1 = cols * TW + cols * GAP - c * (TW + GAP); ox = x1 - TW; oy = OY + GAP + r * (TH + LAB + GAP)
        to_scene(coll, ox, oy, f"_{i:02d}", wipe=False, cam=False, bleed=0.0)
        mat += [rect(ox - GAP, oy - GAP, ox + TW + GAP, oy), rect(ox - GAP, oy + TH, ox + TW + GAP, oy + TH + LAB + GAP), rect(ox - GAP, oy, ox, oy + TH), rect(ox + TW, oy, ox + TW + GAP, oy + TH)]      # a dark mount cut exactly to the sheet
        num = HEBNUM[i] if i < len(HEBNUM) else ""; labels += _label(num, x1 - 6, oy + TH + 58, 46)
        grey += _label(heb.get(a["name"], ""), x1 - 6 - sum(gw(ch, 46) + 4.6 for ch in num) - 30, oy + TH + 58, 40)
        if progress: progress(i + 1, len(sets))
    BW = cols * TW + (cols + 1) * GAP; BH = rows * (TH + LAB + GAP) + GAP
    dark = flat_material("HC_board_bg", lin("#1B1B1B")); mesh_object(coll, "HC_board_bg", [rect(-20, OY - 20, BW + 20, OY + BH + 20)], -3.0, dark)
    mesh_object(coll, "HC_board_mount", mat, 130.0, dark)
    mesh_object(coll, "HC_board_num", labels, 132.0, flat_material("HC_board_num", lin("#EDEDED")))
    if grey: mesh_object(coll, "HC_board_name", grey, 132.0, flat_material("HC_board_name", lin("#8C8C8C")))
    cam = camera(coll, BW / 2, OY + BH / 2, max(BW, BH), "HC_board_camera")
    render_setup(scene, cam, width_px, samples=16, aspect=BH / BW); scene.render.filepath = path
    try: bpy.ops.render.render(write_still=True)
    finally:
        size = (scene.render.resolution_x, scene.render.resolution_y)
        clear(coll); bpy.data.collections.remove(coll)
        scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath = keep
    return size
