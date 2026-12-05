"""Parametric keychain cradle for the Waveshare ESP32-S3-Touch-AMOLED-1.75C.

Run: pip install manifold3d trimesh numpy && python build_case.py
Outputs charm_body.stl and charm_divider.stl (millimetres).

Print the body with its flat back on the bed, no supports. The puck snaps in
from the front; behind it a bay is reserved for a future LTE modem, closed by
the loose divider disc that rests on the step.
"""
import math
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection

# ---- measured / datasheet values: re-measure the real device ----
PUCK_D = 55.0        # aluminium body diameter
PUCK_H = 15.05       # aluminium body thickness
# ---- fit and structure ----
FIT = 0.30           # radial clearance around the puck
WALL = 2.4
FLOOR = 1.6
BAY_D = 50.0         # modem bay diameter (smaller than the puck -> step)
BAY_H = 7.0          # modem bay depth: module + wiring
DIVIDER_T = 1.2
LIP = 0.7            # how far the retaining lip reaches over the puck edge
LIP_H = 1.4
# ---- openings, degrees, counter-clockwise from 3 o'clock, seen from the front
# (guessed from the product photo: verify against the device) ----
WINDOWS = [(-50, 65),    # two side buttons and the right microphone
           (105, 130),   # left microphone
           (250, 290)]   # bottom: USB-C, if it is there
LIPS = [(68, 102), (170, 210), (293, 307)]   # where the wall carries a lip
WINDOW_SILL = 1.0    # wall kept under the side windows, above the puck's base
# ---- key ring tab ----
TAB_T = 4.0
TAB_R = 7.0
TAB_HOLE_D = 5.0
SEG = 180

r_in = PUCK_D / 2 + FIT
r_out = r_in + WALL
r_bay = BAY_D / 2
z_step = FLOOR + BAY_H                 # divider rests here
z_puck = z_step + DIVIDER_T            # puck's back face
z_top = z_puck + PUCK_H                # puck's front face
z_lip = z_top + LIP_H


def revolve(profile):
    return CrossSection([profile]).revolve(SEG)


def sector(a0, a1, z0, z1, r=60.0):
    n = max(2, int(abs(a1 - a0) / 3))
    pts = [(0.0, 0.0)] + [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
                          for a in np.linspace(a0, a1, n + 1)]
    return CrossSection([pts]).extrude(z1 - z0).translate((0, 0, z0))


# cup with a full lip ring (profile in r,z; revolved about z). The lip's
# underside is 45 degrees so it prints without support.
cup = revolve([(0, 0), (r_out - 1, 0), (r_out, 1), (r_out, z_lip),
               (r_in - LIP + 0.3, z_lip), (r_in - LIP, z_lip - 0.3),
               (r_in - LIP, z_top), (r_in, z_top - LIP), (r_in, z_step),
               (r_bay, z_step), (r_bay, FLOOR), (0, FLOOR)])
# keep the lip only on the LIPS arcs: elsewhere cut back to the plain wall
no_lip = Manifold.cylinder(60, r_in, r_in, SEG).translate((0, 0, z_top - LIP - 0.01)) \
         + Manifold.cylinder(60, r_out + 1, r_out + 1, SEG).translate((0, 0, z_top))
for a0, a1 in LIPS:
    no_lip -= sector(a0, a1, 0, 60)
body = cup - no_lip

# key ring tab at 12 o'clock, flush with the back
cy = r_out + TAB_R - 2.0
tab = CrossSection.circle(TAB_R, 64).translate((0, cy))
neck = CrossSection([[(-TAB_R, r_bay + 1), (TAB_R, r_bay + 1), (TAB_R, cy), (-TAB_R, cy)]])
tab3d = (tab + neck).extrude(TAB_T)
bay_void = Manifold.cylinder(BAY_H + 10, r_bay, r_bay, SEG).translate((0, 0, FLOOR))
puck_void = Manifold.cylinder(PUCK_H + 20, r_in, r_in, SEG).translate((0, 0, z_step))
body = body + (tab3d - bay_void - puck_void)
body -= Manifold.cylinder(TAB_T + 2, TAB_HOLE_D / 2, TAB_HOLE_D / 2, 48).translate((0, cy, -1))

for a0, a1 in WINDOWS:
    body -= sector(a0, a1, z_puck + WINDOW_SILL, z_lip + 2) - Manifold.cylinder(60, r_in - 3, r_in - 3, SEG)
# cable / antenna notch from the bay up to the puck, on the left
annulus = Manifold.cylinder(60, r_in, r_in, SEG) - Manifold.cylinder(60, r_bay - 1, r_bay - 1, SEG)
body -= sector(176, 184, z_step - 2.0, z_puck + 0.01) ^ annulus

# divider disc: cable notch plus sound holes
divider = Manifold.cylinder(DIVIDER_T, r_in - 0.35, r_in - 0.35, SEG)
divider -= sector(170, 190, -1, DIVIDER_T + 1) - Manifold.cylinder(10, r_bay - 2, r_bay - 2, SEG).translate((0, 0, -2))
for ring_r, count in ((0, 1), (6, 6), (12, 12)):
    for i in range(count):
        a = 2 * math.pi * i / count
        divider -= Manifold.cylinder(DIVIDER_T + 2, 1.2, 1.2, 24).translate(
            (ring_r * math.cos(a), ring_r * math.sin(a), -1))


def save(m, name):
    mesh = m.to_mesh()
    t = trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3], faces=np.asarray(mesh.tri_verts))
    t.export(name)
    ext = t.extents
    print(f"{name}: watertight={t.is_watertight} bodies={len(m.decompose())} "
          f"size={ext[0]:.1f}x{ext[1]:.1f}x{ext[2]:.1f} mm volume={t.volume/1000:.1f} cm3")


save(body, "charm_body.stl")
save(divider, "charm_divider.stl")
