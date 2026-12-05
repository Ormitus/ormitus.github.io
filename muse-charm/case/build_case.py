"""Parametric EDC capsule for the M5Stack StopWatch (C152).

Run: pip install manifold3d trimesh numpy && python build_case.py
Outputs charm_body.stl and charm_cap.stl (millimetres), each in its print
orientation, no supports.

Two parts joined by a printed thread. The puck drops into the body from the
back and rests on the front lip; the knurled cap screws on behind it and its
inner ring presses the puck forward. The space inside that ring is the bay
reserved for a future LTE modem.
"""
import math
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection

# ---- datasheet values: re-measure the real device ----
PUCK_D = 52.0         # official size: 52.0 x 52.0 x 15.5 mm
PUCK_H = 15.5
# ---- fit and structure ----
FIT = 0.30            # radial clearance around the puck
WALL = 2.6
LIP_T = 1.6           # front lip thickness (also protects the glass face-down)
LIP = 1.0             # how far the lip covers the puck's edge
BAY_H = 8.0           # depth behind the puck: modem + wiring
MODEM = (44.0, 24.0)  # PLACEHOLDER modem footprint: set to the real unit's size
CAP_FLOOR = 2.0
CAP_SKIRT = 2.2
# ---- thread ----
PITCH = 4.0
THREAD_E = 0.6        # eccentricity: thread depth is 2 * THREAD_E
THREAD_GAP = 0.35     # radial clearance between male and female
# ---- side openings: (angle, width, height, centre height on the puck) ----
# Angles in degrees, counter-clockwise from 3 o'clock, seen from the FRONT.
# Height is measured from the puck's front face.
# PLACEHOLDERS carried over from another board: set from the real device.
OPENINGS = [(48, 13, 7, 7.5),      # upper side button
            (-32, 13, 7, 7.5),     # lower side button
            (270, 14, 8, 7.5),     # USB-C, if it is at the bottom
            (117, 2.4, 2.4, 7.5),  # microphone
            (62, 2.4, 2.4, 7.5)]   # microphone
# ---- lanyard lug at 12 o'clock ----
LUG_W = 16.0
LUG_T = 6.0
LUG_REACH = 11.0
LUG_HOLE_D = 6.0
VENTS = True          # sound holes in the cap floor
SEG = 180

r_in = PUCK_D / 2 + FIT
r_out = r_in + WALL
z_back = LIP_T + PUCK_H              # puck's back face (body coordinates)
z_thread = z_back + 0.5              # thread and cap skirt start here
z_end = z_back + BAY_H               # rear end of the body wall
r_cap = r_out + THREAD_GAP + CAP_SKIRT


def cyl(r, h, z=0.0):
    return Manifold.cylinder(h, r, r, SEG).translate((0, 0, z))


def thread(r_major, z0, h):
    """Rounded single-start thread: an off-centre circle swept in a helix
    whose phase depends only on absolute z, so male and female line up."""
    cs = CrossSection.circle(r_major - THREAD_E, SEG).translate((THREAD_E, 0))
    m = cs.extrude(h, int(h * 12), 360.0 * h / PITCH)
    return m.rotate((0, 0, 360.0 * z0 / PITCH)).translate((0, 0, z0))


def radial_cut(angle, width, height, zc):
    """Hole through the wall with a 45 degree roof towards the back, so it
    bridges cleanly when the body is printed front-face down."""
    w, h = width / 2, height / 2
    prof = [(-w, zc - h), (w, zc - h), (w, zc + h), (0, zc + h + w), (-w, zc + h)]
    m = CrossSection([prof]).extrude(20).translate((0, 0, r_in - 6))
    # (u, v, w) -> x = w (radial), y = u (tangential), z = v
    m = m.transform(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], dtype=float))
    return m.rotate((0, 0, angle))


# ---------------- body (front face on the bed, z = 0) ----------------
body = CrossSection([[(0, 0), (r_out - 1, 0), (r_out, 1), (r_out, z_thread), (0, z_thread)]]).revolve(SEG)
body += thread(r_out, z_thread - 1.0, z_end - z_thread + 1.0)   # overlaps the wall so they fuse
cy = r_out + LUG_REACH - LUG_W / 2
lug = (CrossSection.circle(LUG_W / 2, 64).translate((0, cy))
       + CrossSection([[(-LUG_W / 2, r_in + 1), (LUG_W / 2, r_in + 1), (LUG_W / 2, cy), (-LUG_W / 2, cy)]]))
body += lug.extrude(LUG_T)
body -= cyl(LUG_HOLE_D / 2, LUG_T + 2, -1).translate((0, cy + 0.5, 0))
body -= cyl(r_in - LIP, LIP_T + 2, -1)      # screen opening
body -= cyl(r_in, 60, LIP_T)                # puck bore, open to the back
for angle, width, height, zc in OPENINGS:
    # the body is modelled face-down, so the front view is mirrored in x
    body -= radial_cut(180 - angle, width, height, LIP_T + zc)

# ---------------- cap (modelled in place, then flipped to print) ----------------
z_floor = z_end + 0.3                       # inside face of the cap floor
z_cap_top = z_floor + CAP_FLOOR
cap = cyl(r_cap, z_cap_top - z_thread, z_thread)
cap -= thread(r_out + THREAD_GAP, z_thread - PITCH, z_floor - z_thread + PITCH) ^ cyl(80, z_floor - z_thread, z_thread)
# inner ring: presses on the puck's back and walls the modem bay
ring = cyl(r_in - 0.4, z_floor - (z_back + 0.3) + 0.01, z_back + 0.3) - cyl(r_in - 2.4, 60, 0)
# gaps where the modem board's corners (and the wires to the puck) pass
corner = math.degrees(math.atan2(MODEM[1], MODEM[0]))
for a in (corner, 180 - corner, 180 + corner, -corner):
    ring -= radial_cut(a, 12, 30, z_back)
assert math.hypot(*MODEM) / 2 < r_in - 0.3, "modem board does not fit inside the body"
cap += ring
for i in range(40):                         # knurling
    a = 2 * math.pi * i / 40
    cap -= cyl(1.1, 60, 0).translate(((r_cap + 0.55) * math.cos(a), (r_cap + 0.55) * math.sin(a), 0))
cap -= (cyl(r_cap + 2, 1.0, z_cap_top - 1.0)
        - Manifold.cylinder(1.0, r_cap, r_cap - 1.0, SEG).translate((0, 0, z_cap_top - 1.0)))
if VENTS:
    for ring_r, count in ((0, 1), (6, 6), (12, 12)):
        for i in range(count):
            a = 2 * math.pi * i / count
            cap -= cyl(0.9, 60, z_end).translate((ring_r * math.cos(a), ring_r * math.sin(a), 0))

clash = (body ^ cap).volume()
cap_print = cap.rotate((180, 0, 0)).translate((0, 0, z_cap_top))


def save(m, name):
    mesh = m.to_mesh()
    t = trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                        faces=np.asarray(mesh.tri_verts), process=False)
    t.export(name)
    e = t.extents
    print(f"{name}: bodies={len(m.decompose())} size={e[0]:.1f}x{e[1]:.1f}x{e[2]:.1f} mm "
          f"volume={m.volume()/1000:.1f} cm3")


save(body, "charm_body.stl")
save(cap_print, "charm_cap.stl")
print(f"body/cap overlap when assembled: {clash:.2f} mm3 (should be 0)")
print(f"assembled: diameter {2*r_cap:.1f} mm, thickness {z_cap_top:.1f} mm")
