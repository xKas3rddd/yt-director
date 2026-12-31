"""Procedural 3D props and characters for the 60-second 3D comedy short.

Every prop is built from smooth/flat shaded primitives in SI metres (1.0 = 1 m),
with named parts so poses (wing flap, beak chomp, eyebrow raise, cap, shades)
can be animated per frame.
"""

import math
import numpy as np

import render3d as R

Mat = R.Mat
Part = R.Part
Instance = R.Instance

# Palette ------------------------------------------------------------------- #
MARBLE = Mat(R.rgb("f2eee6"), spec=0.38, shininess=42)
MARBLE_SHADOW = Mat(R.rgb("d8d2c7"), spec=0.22, shininess=30)
MARBLE_DARK = Mat(R.rgb("5e606b"), spec=0.30, shininess=35)
GOLD = Mat(R.rgb("f5b942"), spec=0.85, shininess=64)
GOLD_DARK = Mat(R.rgb("b77d22"), spec=0.6, shininess=45)
DUCK = Mat(R.rgb("ffd21f"), spec=0.45, shininess=52)
DUCK_SHADE = Mat(R.rgb("f2b90b"), spec=0.35, shininess=42)
BEAK = Mat(R.rgb("ff7a18"), spec=0.42, shininess=48)
BLACK = Mat(R.rgb("141824"), spec=0.55, shininess=40)
NAVY = Mat(R.rgb("1d2b4a"), spec=0.35, shininess=32)
WHITE = Mat(R.rgb("fbfaf6"), spec=0.25, shininess=24)
RED = Mat(R.rgb("e93c46"), spec=0.35, shininess=36)
TEAL = Mat(R.rgb("19b8b0"), spec=0.40, shininess=44)
BLUE_GLASS = Mat(R.rgb("3f8fd6"), spec=0.85, shininess=90, emissive=(0.05, 0.10, 0.16))
CHEESE = Mat(R.rgb("ffc836"), spec=0.20, shininess=20)
CHEESE_DARK = Mat(R.rgb("d48b1c"), spec=0.15, shininess=16)
PANEL = Mat(R.rgb("fff8e8"), spec=0.1, shininess=10, emissive=(0.70, 0.64, 0.52))
BEAM = Mat(R.rgb("ffe3a0"), spec=0.0, shininess=1, emissive=(0.55, 0.42, 0.18), alpha=0.16, double_sided=True)
POTATO = Mat(R.rgb("9c6a42"), spec=0.12, shininess=12)
FLAME = Mat(R.rgb("ff8b1f"), spec=0.0, shininess=1, emissive=(0.95, 0.38, 0.05))
FLAME_CORE = Mat(R.rgb("ffe35c"), spec=0.0, shininess=1, emissive=(1.0, 0.85, 0.20))
SWEAT = Mat(R.rgb("7fd8ff"), spec=0.75, shininess=70, alpha=0.85)
GREEN = Mat(R.rgb("35d47a"), spec=0.35, shininess=40, emissive=(0.05, 0.16, 0.06))
WHITE_GLOW = Mat(R.rgb("ffffff"), spec=0.0, shininess=1, emissive=(0.85, 0.85, 0.85))

M_SPHERE1 = R.M_SPHERE1
M_SPHERE2 = R.M_SPHERE2
M_BOX = R.M_BOX
M_CYL = R.M_CYL
M_CONE = R.M_CONE
M_TORUS = R.M_TORUS
M_QUAD = R.M_QUAD
M_CYL_TALL = R.cylinder(20, 1.0, 1.0, 1.0)


def part(mesh, mat, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return Part(mesh, mat, pos, rot, scale)


def sph(mat, pos, scale, mesh=M_SPHERE2, rot=(0, 0, 0)):
    return part(mesh, mat, pos, rot, scale)


def box(mat, pos, scale, rot=(0, 0, 0)):
    return part(M_BOX, mat, pos, rot, scale)


def cyl(mat, pos, scale, rot=(0, 0, 0), mesh=M_CYL):
    return part(mesh, mat, pos, rot, scale)


# --------------------------------------------------------------------------- #
# Props
# --------------------------------------------------------------------------- #

def make_pedestal(name="pedestal"):
    prof = [
        (0.42, 0.0), (0.44, 0.08), (0.34, 0.12), (0.30, 0.20),
        (0.27, 0.78), (0.34, 0.86), (0.40, 0.92), (0.40, 1.0),
    ]
    parts = [
        part(R.lathe(prof, 24, smooth=False), MARBLE, (0, 0, 0)),
        box(GOLD, (0, 0.88, 0), (0.82, 0.035, 0.82)),
        box(GOLD, (0, 0.05, 0), (0.90, 0.035, 0.90)),
        box(MARBLE_SHADOW, (0, 0.50, 0.285), (0.34, 0.22, 0.02)),  # nameplate
        box(GOLD_DARK, (0, 0.50, 0.300), (0.28, 0.015, 0.012)),
        box(GOLD_DARK, (0, 0.50, 0.300), (0.20, 0.012, 0.012)),
    ]
    # flutes
    for i in range(10):
        a = 2 * math.pi * i / 10
        parts.append(cyl(MARBLE_SHADOW, (0.285 * math.cos(a), 0.49, 0.285 * math.sin(a)),
                         (0.018, 0.56, 0.018)))
    return Instance(parts, shadow=0.55, shadow_height=0.0, name=name)


def make_bust(name="bust"):
    """Classical marble bust (~0.95 m) with an animatable judgemental eyebrow."""
    torso_prof = [(0.30, 0.0), (0.33, 0.08), (0.30, 0.22), (0.22, 0.32), (0.10, 0.38)]
    parts = [
        part(R.lathe(torso_prof, 22, smooth=True), MARBLE, (0, 0, 0)),
        cyl(MARBLE, (0, 0.40, 0), (0.095, 0.14, 0.095)),
        sph(MARBLE, (0, 0.65, 0.02), (0.215, 0.265, 0.205)),  # head
        sph(MARBLE, (0, 0.55, 0.13), (0.115, 0.095, 0.095)),  # chin/jaw
        sph(MARBLE, (0, 0.66, 0.205), (0.032, 0.075, 0.060)),  # nose
        box(MARBLE_SHADOW, (-0.085, 0.70, 0.185), (0.10, 0.022, 0.035), (0, 0, 0.08)),
        box(MARBLE_SHADOW, (0.085, 0.70, 0.185), (0.10, 0.022, 0.035), (0, 0, -0.08)),
        sph(MARBLE_DARK, (-0.085, 0.665, 0.195), (0.026, 0.022, 0.015)),  # eyes
        sph(MARBLE_DARK, (0.085, 0.665, 0.195), (0.026, 0.022, 0.015)),
        box(MARBLE_SHADOW, (0, 0.585, 0.195), (0.075, 0.012, 0.012)),  # stern mouth
        # toga drape
        part(R.torus(0.24, 0.055, 22, 8), MARBLE_SHADOW, (0, 0.24, 0), (0.25, 0, 0.15)),
        box(MARBLE_SHADOW, (0.12, 0.14, 0.21), (0.14, 0.20, 0.03), (0, 0, 0.35)),
    ]
    # hair curls (classical cluster)
    rng = np.random.default_rng(42)
    for i in range(16):
        a = math.pi * (i / 15.0)
        x = 0.22 * math.cos(a) * (0.85 + 0.2 * rng.random())
        y = 0.80 + 0.11 * math.sin(a) + 0.03 * rng.random()
        z = -0.02 + 0.14 * math.cos(a * 2.1)
        r = 0.055 + 0.025 * rng.random()
        parts.append(sph(MARBLE_SHADOW, (x, y, z), (r, r * 0.9, r), M_SPHERE1))
    for i in range(6):
        a = -0.9 + i * 0.36
        parts.append(sph(MARBLE_SHADOW, (0.21 * math.sin(a), 0.72, -0.13 - 0.03 * i),
                         (0.06, 0.06, 0.06), M_SPHERE1))
    # animatable raised right eyebrow (the judgement device) + sweat droplet
    tags = {}
    tags["eyebrow"] = len(parts)
    parts.append(Part(M_BOX, MARBLE_SHADOW, (0.10, 0.745, 0.205), (0, 0, -0.28), (0.115, 0.026, 0.032)))
    tags["sweat"] = len(parts)
    parts.append(Part(M_SPHERE1, SWEAT, (0.24, -10.0, 0.09), (0, 0, 0), (0.03, 0.055, 0.03)))
    # intern accessories (hidden until the punchline)
    tags["intern"] = []
    for p in [
        box(RED, (0, 0.345, 0.15), (0.07, 0.045, 0.025), (0, 0, 0.35)),
        box(RED, (0, 0.345, 0.15), (0.07, 0.045, 0.025), (0, 0, -0.35)),
        box(GOLD, (0, 0.345, 0.165), (0.025, 0.025, 0.02)),
        box(WHITE, (0.16, 0.20, 0.22), (0.16, 0.20, 0.025), (0, 0, 0.12)),
        box(NAVY, (0.16, 0.22, 0.235), (0.10, 0.012, 0.008)),
    ]:
        tags["intern"].append(len(parts))
        parts.append(p)
    return Instance(parts, shadow=0.42, shadow_height=0.0, name=name, tags=tags)


def make_duck(name="duck"):
    """Low-poly-flavoured glossy rubber duck (~0.60 m tall), SI metres."""
    tags = {}
    parts = [
        sph(DUCK, (0, 0.23, -0.02), (0.30, 0.225, 0.37)),            # plump body
        part(M_CONE, DUCK, (0, 0.34, -0.33), (-1.05, 0, 0), (0.13, 0.20, 0.13)),  # tail
        sph(DUCK, (0, 0.49, 0.155), (0.185, 0.185, 0.18)),           # head
        sph(BEAK, (0, 0.455, 0.325), (0.115, 0.045, 0.115)),         # upper beak
    ]
    tags["beak_bot"] = len(parts)
    parts.append(sph(BEAK, (0, 0.405, 0.315), (0.095, 0.030, 0.095)))
    parts += [
        sph(WHITE, (-0.105, 0.535, 0.275), (0.052, 0.058, 0.036)),
        sph(WHITE, (0.105, 0.535, 0.275), (0.052, 0.058, 0.036)),
        sph(BLACK, (-0.112, 0.535, 0.308), (0.028, 0.035, 0.018)),
        sph(BLACK, (0.112, 0.535, 0.308), (0.028, 0.035, 0.018)),
        sph(WHITE_GLOW, (-0.123, 0.552, 0.322), (0.010, 0.012, 0.008), M_SPHERE1),
        sph(WHITE_GLOW, (0.101, 0.552, 0.322), (0.010, 0.012, 0.008), M_SPHERE1),
        sph(DUCK_SHADE, (-0.16, 0.46, 0.245), (0.035, 0.020, 0.015), M_SPHERE1),
        sph(DUCK_SHADE, (0.16, 0.46, 0.245), (0.035, 0.020, 0.015), M_SPHERE1),
    ]
    tags["wing_l"] = len(parts)
    parts.append(sph(DUCK, (-0.285, 0.265, -0.02), (0.095, 0.12, 0.21), M_SPHERE2, (0, 0, -0.18)))
    tags["wing_r"] = len(parts)
    parts.append(sph(DUCK, (0.285, 0.265, -0.02), (0.095, 0.12, 0.21), M_SPHERE2, (0, 0, 0.18)))
    parts += [
        sph(BEAK, (-0.14, 0.035, 0.12), (0.10, 0.035, 0.14), M_SPHERE1),
        sph(BEAK, (0.14, 0.035, 0.12), (0.10, 0.035, 0.14), M_SPHERE1),
    ]
    tags["shades"] = []
    for p in [
        box(BLACK, (0, 0.54, 0.325), (0.30, 0.075, 0.018)),
        box(BLACK, (-0.105, 0.535, 0.338), (0.095, 0.068, 0.014), (0, 0, 0.06)),
        box(BLACK, (0.105, 0.535, 0.338), (0.095, 0.068, 0.014), (0, 0, -0.06)),
        box(BLUE_GLASS, (-0.105, 0.535, 0.348), (0.075, 0.048, 0.008), (0, 0, 0.06)),
        box(BLUE_GLASS, (0.105, 0.535, 0.348), (0.075, 0.048, 0.008), (0, 0, -0.06)),
    ]:
        tags["shades"].append(len(parts))
        parts.append(p)
    tags["cap"] = []
    for p in [
        sph(NAVY, (0, 0.665, 0.13), (0.19, 0.075, 0.18), M_SPHERE1),
        box(NAVY, (0, 0.635, 0.30), (0.32, 0.022, 0.13), (0.12, 0, 0)),
        box(GOLD, (0, 0.715, 0.13), (0.08, 0.025, 0.06)),
    ]:
        tags["cap"].append(len(parts))
        parts.append(p)
    return Instance(parts, shadow=0.36, shadow_height=0.0, name=name, tags=tags)


def make_cheese(name="cheese"):
    """Giant cheese wheel with a missing wedge and recessed holes."""
    r, h = 0.56, 0.28
    wheel = R.cylinder(28, r, r, h, start=0.55, sweep=2 * math.pi - 1.05, caps=True)
    wedge = R.cylinder(8, r, r, h, start=-0.45, sweep=1.0, caps=True)
    parts = [part(wheel, CHEESE), part(wedge, CHEESE_DARK, (0, 0, 0))]
    # holes as dark little dimples on both faces and rim
    rng = np.random.default_rng(7)
    for i in range(16):
        a = 0.8 + (2 * math.pi - 1.3) * rng.random()
        rad = 0.12 + 0.32 * rng.random()
        x, z = rad * math.cos(a), rad * math.sin(a)
        hr = 0.025 + 0.045 * rng.random()
        parts.append(cyl(CHEESE_DARK, (x, h / 2 + 0.002, z), (hr, 0.008, hr)))
        parts.append(cyl(CHEESE_DARK, (x, -h / 2 - 0.002, z), (hr, 0.008, hr)))
    for i in range(9):
        a = 0.9 + (2 * math.pi - 1.4) * rng.random()
        hr = 0.03 + 0.035 * rng.random()
        parts.append(sph(CHEESE_DARK, (r * math.cos(a), 0.05 * (rng.random() - 0.5), r * math.sin(a)),
                         (hr, hr, hr), M_SPHERE1))
    return Instance(parts, shadow=0.58, shadow_height=0.0, name=name)


def make_softbox(name="softbox"):
    parts = [
        box(BLACK, (0, 1.72, 0), (0.92, 0.68, 0.16), (0.25, 0, 0)),
        box(PANEL, (0, 1.72, 0.095), (0.82, 0.58, 0.02), (0.25, 0, 0)),
        cyl(BLACK, (0, 0.95, -0.08), (0.035, 1.35, 0.035)),
        cyl(GOLD_DARK, (0, 0.20, -0.08), (0.045, 0.20, 0.045)),
    ]
    for a in (0.2, 2.3, 4.4):
        parts.append(cyl(BLACK, (0.28 * math.cos(a), 0.10, -0.08 + 0.28 * math.sin(a)),
                         (0.022, 0.22, 0.022), (0.35 * math.sin(a), 0, -0.35 * math.cos(a))))
    return Instance(parts, shadow=0.25, shadow_height=0.0, name=name)


def make_physics_bot(name="physics"):
    parts = [
        box(TEAL, (0, 0.30, 0), (0.42, 0.42, 0.42)),
        box(NAVY, (0, 0.30, 0.215), (0.34, 0.30, 0.02)),
        sph(WHITE, (-0.09, 0.36, 0.232), (0.055, 0.065, 0.015), M_SPHERE1),
        sph(WHITE, (0.09, 0.36, 0.232), (0.055, 0.065, 0.015), M_SPHERE1),
        sph(BLACK, (-0.09, 0.355, 0.245), (0.024, 0.032, 0.010), M_SPHERE1),
        sph(BLACK, (0.09, 0.355, 0.245), (0.024, 0.032, 0.010), M_SPHERE1),
        box(BLACK, (-0.09, 0.425, 0.235), (0.09, 0.018, 0.012), (0, 0, -0.25)),
        box(BLACK, (0.09, 0.425, 0.235), (0.09, 0.018, 0.012), (0, 0, 0.25)),
        box(RED, (0, 0.23, 0.232), (0.20, 0.035, 0.012)),  # warning bar
        box(BEAK, (-0.27, 0.30, 0), (0.14, 0.06, 0.06), (0, 0, 0.4)),
        box(BEAK, (0.27, 0.30, 0), (0.14, 0.06, 0.06), (0, 0, -0.4)),
        box(NAVY, (-0.11, 0.03, 0), (0.08, 0.08, 0.08)),
        box(NAVY, (0.11, 0.03, 0), (0.08, 0.08, 0.08)),
    ]
    return Instance(parts, shadow=0.28, shadow_height=0.0, name=name)


def make_potato(name="potato"):
    rng = np.random.default_rng(21)
    v = R.M_SPHERE2.verts.copy()
    noise = 1.0 + 0.11 * np.sin(v[:, 0] * 5.2 + 0.4) * np.cos(v[:, 2] * 4.1) + 0.06 * np.sin(v[:, 1] * 7.0)
    v = v * noise[:, None] * np.array([0.32, 0.25, 0.27], dtype=np.float32)
    lump = R.Mesh.from_raw(v, R.M_SPHERE2.faces, smooth=True)
    parts = [
        part(lump, POTATO, (0, 0.25, 0)),
        sph(WHITE, (-0.09, 0.34, 0.22), (0.055, 0.062, 0.025), M_SPHERE1),
        sph(WHITE, (0.09, 0.34, 0.22), (0.055, 0.062, 0.025), M_SPHERE1),
        sph(BLACK, (-0.095, 0.335, 0.242), (0.022, 0.028, 0.010), M_SPHERE1),
        sph(BLACK, (0.085, 0.335, 0.242), (0.022, 0.028, 0.010), M_SPHERE1),
        box(BLACK, (0, 0.20, 0.24), (0.11, 0.022, 0.015)),  # exhausted mouth
        sph(SWEAT, (0.28, 0.44, 0.04), (0.025, 0.05, 0.025), M_SPHERE1),
        sph(SWEAT, (-0.26, 0.38, 0.10), (0.02, 0.04, 0.02), M_SPHERE1),
        # tiny cooling fan
        box(NAVY, (0.0, 0.03, 0.34), (0.22, 0.06, 0.12)),
        box(BLACK, (0, 0.06, 0.39), (0.17, 0.17, 0.02)),
        box(TEAL, (0, 0.06, 0.405), (0.04, 0.14, 0.01)),
        box(TEAL, (0, 0.06, 0.405), (0.14, 0.04, 0.01)),
        # flames (enabled when overheating)
        part(M_CONE, FLAME, (-0.08, 0.58, 0), (0, 0, 0.1), (0.09, 0.30, 0.09)),
        part(M_CONE, FLAME_CORE, (-0.08, 0.56, 0.02), (0, 0, 0.1), (0.05, 0.20, 0.05)),
        part(M_CONE, FLAME, (0.10, 0.62, -0.02), (0, 0, -0.15), (0.10, 0.36, 0.10)),
        part(M_CONE, FLAME_CORE, (0.10, 0.59, 0), (0, 0, -0.15), (0.05, 0.24, 0.05)),
    ]
    return Instance(parts, shadow=0.36, shadow_height=0.0, name=name,
                    tags={"flames": list(range(12, 16)), "fan": [10, 11]})


def make_progress_bar(name="bar"):
    parts = [
        box(NAVY, (0, 0, 0), (1.50, 0.24, 0.08)),
        box(BLACK, (0, 0, 0.045), (1.38, 0.14, 0.015)),
        box(GREEN, (-0.65, 0, 0.058), (1.30, 0.11, 0.018)),  # scale x by progress
    ]
    return Instance(parts, shadow=0.0, name=name, tags={"fill": 2})


def make_clapper(name="clapper"):
    parts = [
        box(BLACK, (0, 0.22, 0), (0.62, 0.44, 0.04)),
        box(Mat(R.rgb("fcfbf7"), spec=0.1, emissive=(0.18, 0.18, 0.16)), (0, 0.16, 0.025), (0.50, 0.22, 0.008)),
        box(NAVY, (-0.06, 0.19, 0.032), (0.24, 0.015, 0.005)),
        box(NAVY, (-0.10, 0.14, 0.032), (0.32, 0.015, 0.005)),
        box(NAVY, (-0.14, 0.09, 0.032), (0.24, 0.015, 0.005)),
    ]
    tags = {}
    tags["top"] = []
    tags["top"].append(len(parts))
    parts.append(box(BLACK, (0, 0.49, 0), (0.66, 0.10, 0.05), (0, 0, -0.16)))
    for i in range(4):
        tags["top"].append(len(parts))
        parts.append(box(WHITE, (-0.22 + i * 0.145, 0.49, 0.03), (0.055, 0.09, 0.008), (0, 0, -0.16)))
    return Instance(parts, shadow=0.0, name=name, tags=tags)


def set_group_visible(inst, key, visible):
    for idx in inst.tags.get(key, []):
        p = inst.parts[idx]
        inst.parts[idx] = Part(p.mesh, p.mat, p.pos, p.rot, p.scale, visible)


def set_part(inst, key, pos=None, rot=None, scale=None):
    idx = inst.tags[key]
    p = inst.parts[idx]
    inst.parts[idx] = Part(p.mesh, p.mat,
                           p.pos if pos is None else pos,
                           p.rot if rot is None else rot,
                           p.scale if scale is None else scale,
                           p.visible)


def make_camera_lens(name="lens"):
    parts = [
        cyl(BLACK, (0, 0, 0), (0.22, 0.55, 0.22), (math.pi / 2, 0, 0)),
        cyl(NAVY, (0, 0, 0.27), (0.26, 0.10, 0.26), (math.pi / 2, 0, 0)),
        cyl(BLUE_GLASS, (0, 0, 0.325), (0.19, 0.02, 0.19), (math.pi / 2, 0, 0)),
        box(RED, (0.20, 0.12, 0.0), (0.03, 0.05, 0.06)),
        box(NAVY, (0, 0.27, -0.04), (0.16, 0.18, 0.24)),
    ]
    return Instance(parts, shadow=0.0, name=name)


def make_gauge(name="gauge"):
    parts = [
        cyl(NAVY, (0, 0, 0), (0.36, 0.09, 0.36), (math.pi / 2, 0, 0)),
        cyl(WHITE, (0, 0, 0.05), (0.30, 0.015, 0.30), (math.pi / 2, 0, 0)),
        box(RED, (0, 0.20, 0.065), (0.04, 0.20, 0.01), (0, 0, -0.3)),
        box(BLACK, (0, 0.10, 0.07), (0.025, 0.22, 0.01), (0, 0, 0.55)),  # needle
        sph(RED, (0, 0, 0.08), (0.04, 0.04, 0.025), M_SPHERE1),
    ]
    return Instance(parts, shadow=0.0, name=name, tags={"needle": 3})


def make_exclamation(name="bang"):
    parts = [
        part(M_CONE, RED, (0, 0.22, 0), (0, 0, math.pi), (0.075, 0.30, 0.075)),
        sph(RED, (0, -0.06, 0), (0.075, 0.075, 0.075), M_SPHERE1),
    ]
    return Instance(parts, shadow=0.0, name=name)


def make_beam(name="beam"):
    # cone with tip up at y=0, flaring downward to y=-1
    parts = [part(M_CONE, BEAM, (0, -0.5, 0), (0, 0, 0), (1.0, 1.0, 1.0))]
    return Instance(parts, shadow=0.0, name=name)


def make_smoke(name="smoke"):
    return Instance([sph(Mat(R.rgb("888890"), spec=0.0, alpha=0.45), (0, 0, 0), (0.12, 0.12, 0.12), M_SPHERE1)],
                    shadow=0.0, name=name)


CONFETTI_MATS = [Mat(c, spec=0.3, shininess=30, double_sided=True) for c in [
    R.rgb("ff4d6d"), R.rgb("ffd21f"), R.rgb("2ec4b6"), R.rgb("4361ee"), R.rgb("f77f00"), R.rgb("fbfaf6")]]
