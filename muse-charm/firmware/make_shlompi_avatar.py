#!/usr/bin/env python3
"""Turn the Shlompi motion frames into a Muse Gadget SDK avatar renderer.

Writes muse_pixel.c (the SDK's custom-avatar file): copy it to
esp32/components/muse/avatar/muse_pixel.c and build as usual.

  python3 make_shlompi_avatar.py <site>/assets/shlompi-motion out/muse_pixel.c
"""
import os, sys
from PIL import Image, ImageFilter, ImageDraw

W = 64
SETS = [("hover", 10), ("hover-v2", 10), ("down", 10)]   # name, frames kept
NCOL = 13            # fur colours; 0 = background, 14 = outline, 15 = accent
INK = (1, 1, 62, 62)  # x, y, w, h of the dog inside the 64 x 64 grid: all of it, for the face-only home


def cut(im):
    """Alpha for a head on a white page: flood the page in from the corners."""
    rgb = im.convert("RGB")
    probe = rgb.copy()
    key = (255, 0, 255)
    w, h = probe.size
    for xy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (0, h // 2), (w - 1, h // 2)]:
        if min(probe.getpixel(xy)) > 225:
            ImageDraw.floodfill(probe, xy, key, thresh=38)
    mask = Image.new("L", probe.size, 0)
    mask.putdata([0 if p == key else 255 for p in probe.get_flattened_data()])
    return rgb, mask.filter(ImageFilter.MinFilter(7))   # shave the pale fringe


def small(rgb, mask):
    x, y, w, h = INK
    box = mask.getbbox()
    side = max(box[2] - box[0], box[3] - box[1])
    return rgb, mask, box, side


def main(src, out):
    frames = []
    for name, keep in SETS:
        files = sorted(f for f in os.listdir(os.path.join(src, name)) if f.endswith(".webp"))
        idx = [round(i * (len(files) - 1) / (keep - 1)) for i in range(keep)]
        for i in idx:
            frames.append(cut(Image.open(os.path.join(src, name, files[i]))))
    # One crop for every frame, so the head does not jump between frames.
    l = min(m.getbbox()[0] for _, m in frames); t = min(m.getbbox()[1] for _, m in frames)
    r = max(m.getbbox()[2] for _, m in frames); b = max(m.getbbox()[3] for _, m in frames)
    side = max(r - l, b - t); cx = (l + r) // 2; cy = (t + b) // 2
    crop = (cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side)
    ix, iy, iw, ih = INK
    cells = []
    for rgb, mask in frames:
        pre = Image.composite(rgb, Image.new("RGB", rgb.size, 0), mask)
        c = pre.crop(crop).resize((iw * 2, ih * 2), Image.BOX)
        c = c.filter(ImageFilter.UnsharpMask(radius=2, percent=110, threshold=0)).resize((iw, ih), Image.BOX)
        a = mask.crop(crop).resize((iw, ih), Image.BOX)
        px = []
        for (cr, cg, cb), al in zip(c.get_flattened_data(), a.get_flattened_data()):
            if al < 128:
                px.append(None)
            else:   # un-premultiply, then lift the black fur off a black screen
                k = 255.0 / al
                v = [min(255, x * k) for x in (cr, cg, cb)]
                v = [min(255, 10 + 265 * (x / 255.0) ** 1.1) for x in v]   # keep the eyes and nose dark
                px.append(tuple(int(x) for x in v))
        cells.append(px)
    pool = Image.new("RGB", (iw, ih * len(cells)))
    pool.putdata([p or (0, 0, 0) for px in cells for p in px])
    pal_img = pool.quantize(NCOL, method=Image.MEDIANCUT, dither=Image.NONE)
    pal = pal_img.getpalette()[:NCOL * 3]
    q = list(pal_img.get_flattened_data())
    grids = []
    for n, px in enumerate(cells):
        g = [[0] * W for _ in range(W)]
        for i, p in enumerate(px):
            if p is not None:
                g[iy + i // iw][ix + i % iw] = 1 + q[n * iw * ih + i]
        for y in range(W):          # a one-cell outline, so the head reads on black
            for x in range(W):
                if g[y][x] == 0 and any(0 <= y + dy < W and 0 <= x + dx < W and 1 <= g[y + dy][x + dx] <= NCOL
                                        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    g[y][x] = 14
        grids.append(g)
    tmpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shlompi_pixel.c.in")).read()
    rows = []
    for g in grids:
        flat = [c for row in g for c in row]
        packed = [(flat[i] << 4) | flat[i + 1] for i in range(0, len(flat), 2)]
        rows.append("    {" + ",".join(str(v) for v in packed) + "},")
    palc = ", ".join("0x%02x%02x%02x" % tuple(pal[i * 3:i * 3 + 3]) for i in range(NCOL))
    counts = [k for _, k in SETS]
    text = (tmpl.replace("@NFRAMES@", str(len(grids))).replace("@FRAMES@", "\n".join(rows))
            .replace("@PALETTE@", palc).replace("@N_HOVER@", str(counts[0]))
            .replace("@N_TILT@", str(counts[1])).replace("@N_DOWN@", str(counts[2])))
    open(out, "w").write(text)
    prev = Image.new("RGB", (W * len(grids), W))
    full = [(0, 0, 0)] + [tuple(pal[i * 3:i * 3 + 3]) for i in range(NCOL)] + [(104, 120, 52), (232, 170, 40)]
    for n, g in enumerate(grids):
        for y in range(W):
            for x in range(W):
                prev.putpixel((n * W + x, y), full[g[y][x]])
    prev.resize((prev.width * 3, prev.height * 3), Image.NEAREST).save(os.path.splitext(out)[0] + "-frames.png")
    print("wrote", out, len(grids), "frames")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
