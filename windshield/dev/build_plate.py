"""Turn the green-screen interior photo into the plate the app uses.

Input : dev/plate-green.png  (windshield = chroma green, cluster screen = magenta)
Output: assets/plate.webp    (RGB premultiplied interior, A = interior coverage)
        assets/masks.png     (R = cluster screen, G = blurred glass, B = glass)
Run   : python3 -I windshield/dev/build_plate.py
"""
import os, sys, json
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'plate-green.png')
OUT = os.path.join(HERE, '..', 'assets')

def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)

im = Image.open(SRC).convert('RGB')
a = np.asarray(im).astype(np.float32) / 255
r, g, b = a[..., 0].copy(), a[..., 1].copy(), a[..., 2].copy()
H, W = r.shape

green = g - np.maximum(r, b)
magenta = np.minimum(r, b) - g

glass = smooth(0.10, 0.42, green)            # 1 where the outside is seen
screen = smooth(0.12, 0.40, magenta)         # 1 on the cluster screen face

# The key regions must be single solid shapes: drop stray specks.
def largest_blob(mask):
    m = Image.fromarray((mask > 0.5).astype(np.uint8) * 255)
    # cheap clean-up: open with a small min/max filter
    m = m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    return np.asarray(m).astype(np.float32) / 255

glass *= np.clip(np.asarray(Image.fromarray((largest_blob(glass) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))).astype(np.float32) / 255, 0, 1)
screen *= np.clip(np.asarray(Image.fromarray((largest_blob(screen) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))).astype(np.float32) / 255, 0, 1)

# Despill. The cabin is neutral (black, grey, silver), so any green or magenta
# cast is contamination from the key colours.
mx = np.maximum(r, b)
g = np.where(g > mx, mx + (g - mx) * 0.0, g)             # kill green cast
mn = np.minimum(r, b)
spill = np.clip(mn - g, 0, 1)                            # magenta cast
r = r - np.clip(r - g, 0, 1) * (spill > 0.004)
b = b - np.clip(b - g, 0, 1) * (spill > 0.004)

rgb = np.stack([r, g, b], -1)

# Cluster screen becomes black glass; the app draws the instruments on it.
glass_black = np.array([0.010, 0.011, 0.014], np.float32)
rgb = rgb * (1 - screen[..., None]) + glass_black * screen[..., None]

alpha = 1 - glass
# Choke the matte by ~1px so no keyed edge survives, then premultiply.
alpha_img = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
alpha = np.asarray(alpha_img).astype(np.float32) / 255
alpha = smooth(0.08, 0.92, alpha)
pre = rgb * alpha[..., None]

out = np.dstack([pre, alpha])
Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(
    os.path.join(OUT, 'plate.webp'), quality=92, method=6, alpha_quality=100, exact=True)

# Masks at quarter resolution.
mw, mh = W // 4, H // 4
def small(x, blur=0):
    i = Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8))
    if blur:
        i = i.filter(ImageFilter.GaussianBlur(blur))
    return i.resize((mw, mh), Image.LANCZOS)
glass_soft = small(1 - alpha, 70)
masks = Image.merge('RGB', [small(screen, 1.2), glass_soft, small(1 - alpha)])
masks.save(os.path.join(OUT, 'masks.png'), optimize=True)

# Geometry the shaders need, in plate UV (0..1, y down).
ys, xs = np.where(glass > 0.5)
sy, sx = np.where(screen > 0.5)
cols = np.linspace(0.02, 0.98, 25)
bottom = []
top = []
for c in cols:
    x = int(c * (W - 1))
    col = np.where(glass[:, x] > 0.5)[0]
    bottom.append(round(float(col.max()) / H, 4) if len(col) else None)
    top.append(round(float(col.min()) / H, 4) if len(col) else None)
geo = {
    'size': [W, H],
    'glass_bbox': [round(xs.min() / W, 4), round(ys.min() / H, 4), round(xs.max() / W, 4), round(ys.max() / H, 4)],
    'screen_bbox': [round(sx.min() / W, 4), round(sy.min() / H, 4), round(sx.max() / W, 4), round(sy.max() / H, 4)],
    'glass_bottom': bottom,
    'glass_top': top,
}
json.dump(geo, open(os.path.join(HERE, 'plate-geometry.json'), 'w'), indent=1)
print(json.dumps(geo))
for f in ('plate.webp', 'masks.png'):
    print(f, os.path.getsize(os.path.join(OUT, f)) // 1024, 'KB')
