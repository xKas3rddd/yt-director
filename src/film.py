"""'Blockbuster in 60 Seconds' — a 19-shot, 1080p 3D comedy short.

All timing derives from target/audio/timeline.json (the actual narration clips).
Run:
  .venv/bin/python src/film.py --stills 1.0,6.2,12.0,14.5,21.0,28.5,35.5,39.0,45.0,52.0,58.0
  .venv/bin/python src/film.py --render
"""

import argparse
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render3d as R
import models as M

W, H, FPS, DURATION = 1920, 1080, 30, 60.0

# Cross-platform font candidates: DejaVu on Linux, Arial/Helvetica on
# macOS, Arial/Segoe on Windows, PIL builtin as last resort.
_FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arial.ttf",
]
_FONT_CANDIDATES_MONO = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono-Bold.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/courbd.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _find_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


FONT_BOLD = _find_font(_FONT_CANDIDATES_BOLD)
FONT_MONO = _find_font(_FONT_CANDIDATES_MONO)
_FONTS = {}


def font(size, mono=False):
    key = (size, mono)
    if key not in _FONTS:
        path = FONT_MONO if mono else FONT_BOLD
        if path:
            _FONTS[key] = ImageFont.truetype(path, size)
        else:
            try:
                _FONTS[key] = ImageFont.load_default(size=size)
            except TypeError:
                _FONTS[key] = ImageFont.load_default()
    return _FONTS[key]


# --------------------------------------------------------------------------- #
# Easing & interpolation
# --------------------------------------------------------------------------- #

def c01(x):
    return max(0.0, min(1.0, x))


def smooth(x):
    x = c01(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = c01(x)
    return 1 - (1 - x) ** 3


def spring(x, freq=10.0, damp=5.5):
    x = c01(x)
    return 1 - math.exp(-damp * x) * math.cos(freq * x)


def overshoot(x):
    x = c01(x)
    return 1 + 2.0 * (x - 1) ** 3 + 1.3 * (x - 1) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return tuple(lerp(a[i], b[i], t) for i in range(len(a)))


def seg(t, a, b):
    return c01((t - a) / max(b - a, 1e-6))


def shake(t, amp=0.03, freq=19.0):
    return (amp * math.sin(t * freq) + amp * 0.55 * math.sin(t * freq * 1.73 + 1.2),
            amp * 0.7 * math.cos(t * freq * 1.31 + 0.4),
            amp * 0.35 * math.sin(t * freq * 2.11))


# --------------------------------------------------------------------------- #
# Scene kit (created once, reused every frame)
# --------------------------------------------------------------------------- #

class Kit:
    def __init__(self):
        self.ped = M.make_pedestal()
        self.bust = M.make_bust()
        self.duck = M.make_duck()
        self.cheese = M.make_cheese()
        self.boxes = [M.make_softbox(f"sb{i}") for i in range(3)]
        self.bot = M.make_physics_bot()
        self.potato = M.make_potato()
        self.bar = M.make_progress_bar()
        self.clapper = M.make_clapper()
        self.lens = M.make_camera_lens()
        self.gauge = M.make_gauge()
        self.bangs = [M.make_exclamation("bangL"), M.make_exclamation("bangR")]
        self.beam = M.make_beam()
        self.confetti = []
        rng = np.random.default_rng(99)
        for i in range(80):
            mat = M.CONFETTI_MATS[i % len(M.CONFETTI_MATS)]
            inst = R.Instance([R.Part(R.M_QUAD, mat, scale=(0.075, 0.11, 1.0))], shadow=0, name=f"c{i}")
            inst.data = {
                "delay": float(rng.random() * 0.45),
                "vx": float(rng.uniform(-3.4, 3.4)),
                "vy": float(rng.uniform(3.6, 6.8)),
                "vz": float(rng.uniform(-1.6, 2.4)),
                "spin": (float(rng.uniform(-9, 9)), float(rng.uniform(-9, 9)), float(rng.uniform(-9, 9))),
                "origin": (float(rng.uniform(-0.5, 0.5)), float(rng.uniform(0.1, 0.6)), float(rng.uniform(-0.3, 0.3))),
            }
            self.confetti.append(inst)
        self.smoke = [M.make_smoke(f"sm{i}") for i in range(7)]
        for i, s in enumerate(self.smoke):
            s.data = {"delay": i * 0.28, "vx": float((i % 3 - 1) * 0.25), "vz": float((i % 2 - 0.5) * 0.3)}
        self.all = ([self.ped, self.bust, self.duck, self.cheese, self.bot, self.potato,
                     self.bar, self.clapper, self.lens, self.gauge, self.beam] + self.boxes
                    + self.bangs + self.confetti + self.smoke)

    def reset(self):
        for o in self.all:
            o.pos = (0, -60, 0)
            o.rot = (0, 0, 0)
            o.scale = (1, 1, 1)
            o.shadow = 0.0
        M.set_group_visible(self.duck, "shades", False)
        M.set_group_visible(self.duck, "cap", False)
        M.set_group_visible(self.bust, "intern", False)
        M.set_group_visible(self.potato, "flames", False)
        # default poses
        M.set_part(self.duck, "beak_bot", pos=(0, 0.405, 0.315))
        M.set_part(self.duck, "wing_l", rot=(0, 0, -0.18))
        M.set_part(self.duck, "wing_r", rot=(0, 0, 0.18))
        M.set_part(self.bust, "eyebrow", rot=(0, 0, -0.28))
        M.set_part(self.gauge, "needle", rot=(0, 0, 0.55))

    def stage_base(self, duck_pos=(0.80, 0, 0.30), bust_on_ped=True, duck_shadow=0.36):
        self.ped.pos = (-0.85, 0, 0)
        self.ped.shadow = 0.55
        if bust_on_ped:
            self.bust.pos = (-0.85, 1.0, 0)
            self.bust.shadow = 0.0
        self.duck.pos = duck_pos
        self.duck.shadow = duck_shadow

    def confetti_burst(self, t, origin=(0, 1.2, 0), active=True):
        if not active:
            return
        for c in self.confetti:
            d = c.data
            dt = t - d["delay"]
            if dt < 0:
                continue
            x = origin[0] + d["origin"][0] + d["vx"] * dt
            y = origin[1] + d["origin"][1] + d["vy"] * dt - 3.6 * dt * dt
            z = origin[2] + d["origin"][2] + d["vz"] * dt
            if y < -0.4:
                continue
            c.pos = (x, y, z)
            c.rot = (d["spin"][0] * dt, d["spin"][1] * dt, d["spin"][2] * dt)
            c.shadow = 0.0

    def smoke_rise(self, t, origin=(-0.05, 0.55, 0.0), active=True):
        if not active:
            return
        for s in self.smoke:
            dt = t - s.data["delay"]
            if dt < 0 or dt > 3.0:
                continue
            s.pos = (origin[0] + s.data["vx"] * dt, origin[1] + dt * 0.75, origin[2] + s.data["vz"] * dt)
            sc = 0.6 + dt * 0.9
            s.scale = (sc, sc, sc)
            s.shadow = 0.0


def billboard(inst, eye):
    dx, dz = eye[0] - inst.pos[0], eye[2] - inst.pos[2]
    inst.rot = (inst.rot[0], math.atan2(dx, dz), inst.rot[2])


def face_cam_yaw(pos, eye):
    return math.atan2(eye[0] - pos[0], eye[2] - pos[2])


def duck_pose(kit, flap=0.0, chomp=0.0, squash=0.0, head_tilt=0.0, shades=False, cap=False):
    d = kit.duck
    if shades:
        M.set_group_visible(d, "shades", True)
    if cap:
        M.set_group_visible(d, "cap", True)
    d.scale = (1 + squash * 0.22, 1 - squash * 0.26, 1 + squash * 0.16) if squash != 0 else (1, 1, 1)
    d.rot = (0, 0, head_tilt)
    M.set_part(d, "wing_l", rot=(0, 0, -0.18 - flap * 1.15))
    M.set_part(d, "wing_r", rot=(0, 0, 0.18 + flap * 1.15))
    M.set_part(d, "beak_bot", pos=(0, 0.405 - chomp * 0.055, 0.315 + chomp * 0.02),
               rot=(chomp * 0.35, 0, 0))


def bust_pose(kit, eyebrow=0.0, sweat=False, intern=False):
    b = kit.bust
    M.set_part(b, "eyebrow", rot=(0, 0, -0.28 - eyebrow * 0.48))
    M.set_part(b, "sweat", pos=(0.24, 0.76 if sweat else -10.0, 0.09))
    if intern:
        M.set_group_visible(b, "intern", True)


def bar_fill(kit, progress, eye, pos=(0, 1.25, 0.1)):
    kit.bar.pos = pos
    billboard(kit.bar, eye)
    p = max(0.02, min(1.0, progress))
    M.set_part(kit.bar, "fill", pos=(-0.65 + 0.65 * p, 0, 0.058), scale=(1.30 * p, 0.11, 0.018))


# --------------------------------------------------------------------------- #
# Camera rigs
# --------------------------------------------------------------------------- #

def cam_orbit(t, center, radius, az0, az1, elev=0.32, roll=0.0, focal=45.0,
              elev1=None, roll1=None, focal1=None, ease_fn=smooth, jitter=0.0):
    u = ease_fn(t)
    az = lerp(az0, az1, u)
    el = lerp(elev, elev if elev1 is None else elev1, u)
    eye = (center[0] + radius * math.sin(az) * math.cos(el),
           center[1] + radius * math.sin(el),
           center[2] + radius * math.cos(az) * math.cos(el))
    if jitter:
        j = shake(t * 8, jitter, 23.0)
        eye = (eye[0] + j[0], eye[1] + j[1], eye[2] + j[2])
    return (eye, center, lerp(roll, roll if roll1 is None else roll1, u),
            lerp(focal, focal if focal1 is None else focal1, u))


def cam_dolly(t, eye0, eye1, target0, target1, roll=0.0, roll1=None,
              focal=45.0, focal1=None, ease_fn=smooth, jitter=0.0):
    u = ease_fn(t)
    eye = vlerp(eye0, eye1, u)
    if jitter:
        j = shake(t * 7, jitter, 21.0)
        eye = (eye[0] + j[0], eye[1] + j[1], eye[2] + j[2])
    return (eye, vlerp(target0, target1, u), lerp(roll, roll if roll1 is None else roll1, u),
            lerp(focal, focal if focal1 is None else focal1, u))

# --------------------------------------------------------------------------- #
# Shots: exact timing from target/audio/timeline.json + SFX hits
# --------------------------------------------------------------------------- #

def cam_s01(u, t):
    return cam_dolly(u, (0.0, 1.15, 4.0), (0.0, 0.85, 2.0), (0, 0.7, 0), (0, 0.7, 0),
                     roll=-0.07, roll1=0.04, focal=28, focal1=68, ease_fn=ease_out)

def stage_s01(kit, u, t, eye):
    kit.clapper.pos = (0, 0.65, 0)
    kit.clapper.scale = (1.75, 1.75, 1.75)
    kit.clapper.shadow = 0.55
    snap = seg(t, 0.12, 0.32)
    for idx in kit.clapper.tags["top"]:
        p = kit.clapper.parts[idx]
        # rotate the top bar around its hinge via simple slamming angle
        ang = lerp(-0.65, -0.16, overshoot(snap))
        kit.clapper.parts[idx] = R.Part(p.mesh, p.mat, (p.pos[0], p.pos[1], p.pos[2]), (0, 0, ang), p.scale, p.visible)
    if t > 2.15:
        k = ease_out(seg(t, 2.15, 2.60))
        kit.clapper.pos = (1.8 * k, 0.65 + 1.6 * k, 0.4 * k)
        kit.clapper.rot = (0, 0, -3.0 * k)
    return [kit.clapper]

def cam_s02(u, t):
    return cam_orbit(u, (-0.85, 1.15, 0), 4.6, -0.38, 0.16, elev=0.20, elev1=0.28,
                     roll=0.0, roll1=0.08, focal=40, focal1=52)

def stage_s02(kit, u, t, eye):
    kit.stage_base()
    k = overshoot(seg(t, 4.95, 5.86))
    kit.bust.pos = (-0.85, lerp(4.6, 1.0, k), 0)
    kit.bust.scale = (1 + 0.12 * (1 - k), 1 - 0.10 * (1 - k), 1 + 0.12 * (1 - k))
    bust_pose(kit, eyebrow=0.2)
    kit.beam.pos = (-0.85, 4.2, 0)
    kit.beam.scale = (1.0, 3.8, 1.0)
    return [kit.ped, kit.bust, kit.beam]

def cam_s03(u, t):
    return cam_orbit(u, (-0.85, 1.62, 0), 2.55, 0.15, -0.30, elev=0.04, elev1=0.16,
                     roll=-0.05, roll1=0.02, focal=76, focal1=68)

def stage_s03(kit, u, t, eye):
    kit.stage_base()
    settle = math.exp(-(t - 5.86) * 6.0) * math.sin((t - 5.86) * 22)
    kit.bust.scale = (1 + settle * 0.08, 1 - settle * 0.10, 1 + settle * 0.08)
    kit.bust.rot = (0, 0.18 * math.sin((t - 5.86) * 1.4), 0)
    bust_pose(kit, eyebrow=0.15)
    kit.beam.pos = (-0.85, 3.9, -0.2)
    kit.beam.scale = (0.95, 3.0, 0.95)
    return [kit.ped, kit.bust, kit.beam]

def cam_s04(u, t):
    return cam_dolly(u, (0.15, 1.65, 4.7), (0.45, 1.45, 4.0), (0.0, 1.1, 0), (0.5, 0.9, 0),
                     roll=0.13, roll1=0.16, focal=40, focal1=44)

def stage_s04(kit, u, t, eye):
    kit.stage_base()
    bust_pose(kit, eyebrow=0.15 + 0.75 * seg(t, 10.55, 11.16), sweat=(t > 10.8))
    kit.duck.pos = (lerp(4.6, 2.9, smooth(seg(t, 10.4, 11.16))), 0.0, 0.8)
    kit.duck.rot = (0, -0.2, 0.12)
    return [kit.ped, kit.bust, kit.duck]

def cam_s05(u, t):
    e = ease_out(u * 2.2)
    return cam_dolly(u, (1.4, 1.15, 3.6), (1.5, 0.85, 2.6), (0.8, 0.35, 0.3), (0.8, 0.45, 0.3),
                     roll=-0.12, roll1=-0.08, focal=lerp(32, 62, e), focal1=62,
                     jitter=0.025 * math.exp(-max(0, t - 11.51) * 4))

def stage_s05(kit, u, t, eye):
    kit.stage_base()
    k = spring(seg(t, 11.16, 11.62), freq=11, damp=5.2)
    kit.duck.pos = (lerp(2.9, 0.80, k), lerp(1.9, 0.0, k), lerp(0.8, 0.30, k))
    sq = 0.45 * math.exp(-max(0, t - 11.51) * 7.0) * math.sin(max(0, t - 11.51) * 24)
    duck_pose(kit, flap=0.5 + 0.5 * math.sin(t * 15), squash=sq, head_tilt=0.10)
    bust_pose(kit, eyebrow=1.0, sweat=(t > 12.2))
    return [kit.ped, kit.bust, kit.duck]

def cam_s06(u, t):
    return cam_dolly(u, (-0.1, 1.45, 3.25), (0.0, 1.35, 2.9), (0.0, 0.95, 0.2), (0.0, 1.0, 0.2),
                     roll=0.19, roll1=0.11, focal=46, focal1=56,
                     jitter=0.035 * math.exp(-(t - 13.71) * 5))

def stage_s06(kit, u, t, eye):
    kit.stage_base()
    duck_pose(kit, flap=0.25 * math.sin(t * 18), squash=0.15 * math.sin(t * 12), head_tilt=-0.08)
    bust_pose(kit, eyebrow=1.0, sweat=True)
    dt = t - 13.71
    if dt < 0.55:
        kit.gauge.pos = (0.0, 1.15, 0.62)
        billboard(kit.gauge, eye)
        M.set_part(kit.gauge, "needle", rot=(0, 0, lerp(0.55, 3.0, ease_out(dt / 0.5))))
        kit.gauge.scale = (1 + dt * 0.7,) * 3
    for i, b in enumerate(kit.bangs):
        kk = overshoot(seg(dt, 0.1 + i * 0.12, 0.55 + i * 0.12))
        b.pos = (-0.85 if i == 0 else 0.80, (2.25 if i == 0 else 1.05) + 0.15 * math.sin(t * 8 + i), 0.3)
        b.scale = (kk * 0.85,) * 3
        b.rot = (0, 0, (-0.2 if i == 0 else 0.2) * math.sin(t * 6))
    kit.confetti_burst(dt, origin=(0.0, 1.15, 0.6), active=(dt < 3.0))
    return [kit.ped, kit.bust, kit.duck] + ([kit.gauge] if dt < 0.55 else []) + kit.bangs + kit.confetti

def cam_s07(u, t):
    return cam_orbit(u, (0.0, 0.95, 0), 5.7, -0.65, 0.45, elev=0.26, elev1=0.18,
                     roll=-0.05, roll1=0.06, focal=36, focal1=40)

def stage_s07(kit, u, t, eye):
    kit.stage_base()
    duck_pose(kit, flap=0.3)
    bust_pose(kit, eyebrow=0.6, sweat=True)
    targets = [(-2.05, 0, -0.55), (2.15, 0, -0.55), (0.0, 0, -2.35)]
    starts = [(-4.2, 2.8, -0.6), (4.2, 2.8, -0.6), (0.0, 3.6, -4.2)]
    for i, sb in enumerate(kit.boxes):
        k = spring(seg(t, 16.85 + i * 0.14, 17.55 + i * 0.14), freq=9, damp=4.6)
        sb.pos = vlerp(starts[i], targets[i], k)
        sb.rot = (0, lerp(0, (-0.35 if i == 0 else 0.35 if i == 1 else 0.0), k), lerp(0.5, 0, k))
        sb.shadow = 0.25
    kit.beam.pos = (0.0, 4.2, 0)
    kit.beam.scale = (1.4, 3.8, 1.4)
    return [kit.ped, kit.bust, kit.duck] + kit.boxes + [kit.beam]

def cam_s08(u, t):
    return cam_dolly(u, (2.85, 0.55, 4.6), (2.05, 0.75, 2.95), (1.35, 0.75, -0.2), (1.35, 0.65, -0.3),
                     roll=0.07, roll1=-0.04, focal=48, focal1=60,
                     jitter=0.02 * math.exp(-(t - 20.13) * 4))

def stage_s08(kit, u, t, eye):
    kit.stage_base()
    for i, sb in enumerate(kit.boxes):
        sb.pos = [(-2.05, 0, -0.55), (2.15, 0, -0.55), (0.0, 0, -2.35)][i]
        sb.rot = (0, (-0.35 if i == 0 else 0.35 if i == 1 else 0.0), 0)
        sb.shadow = 0.25
    dt = t - 20.13
    k = ease_out(seg(dt, 0.0, 1.15))
    kit.cheese.pos = (lerp(5.2, 1.85, k), 0.56 + 0.35 * math.exp(-dt * 7) * abs(math.sin(dt * 12)), -0.60)
    kit.cheese.rot = (math.pi / 2, 0, -3.2 * k)
    kit.cheese.shadow = 0.58
    kit.beam.pos = (1.85, 3.1, -0.6)
    kit.beam.scale = (0.88, 2.9, 0.88)
    duck_pose(kit, flap=0.7, head_tilt=0.08, shades=(t > 21.1))
    bust_pose(kit, eyebrow=0.9, sweat=True)
    return [kit.ped, kit.bust, kit.duck, kit.cheese] + kit.boxes + [kit.beam]

def cam_s09(u, t):
    whip = seg(t, 25.80, 26.60)
    return cam_dolly(u, (0.3, 1.05, 4.3), (0.4, 1.85, 4.0),
                     (0.95, 0.80, -0.1), (1.45, lerp(0.9, 3.6, smooth(whip)), -1.0),
                     roll=-0.06, roll1=0.10, focal=42, focal1=34)

def stage_s09(kit, u, t, eye):
    kit.stage_base()
    for i, sb in enumerate(kit.boxes):
        sb.pos = [(-2.05, 0, -0.55), (2.15, 0, -0.55), (0.0, 0, -2.35)][i]
        sb.rot = (0, (-0.35 if i == 0 else 0.35 if i == 1 else 0.0), 0)
        sb.shadow = 0.25
    dt = t - 25.56
    if dt < 0:
        crouch = smooth(seg(t, 24.4, 25.5))
        duck_pose(kit, squash=0.32 * crouch, flap=0.1)
        kit.cheese.pos = (2.0, 0.56, -0.9)
        kit.cheese.rot = (math.pi / 2, 0, -3.2)
    else:
        duck_pose(kit, squash=-0.35 * math.exp(-dt * 6), flap=1.0)
        kit.cheese.pos = (2.0 + 2.2 * dt, 0.56 + 5.4 * dt - 1.7 * dt * dt, -0.9 - 1.3 * dt)
        kit.cheese.rot = (math.pi / 2, 0, -3.2 + 9.0 * dt)
    kit.cheese.shadow = 0.58
    bust_pose(kit, eyebrow=1.0, sweat=True)
    return [kit.ped, kit.bust, kit.duck, kit.cheese] + kit.boxes

def cam_s10(u, t):
    return cam_orbit(u, (0.25, 0.75, 0.85), 3.9, 0.24, -0.28, elev=0.20, elev1=0.26,
                     roll=-0.07, roll1=0.09, focal=44, focal1=50,
                     jitter=0.028 + 0.05 * math.exp(-max(0, t - 29.05) * 6))

def stage_s10(kit, u, t, eye):
    kit.stage_base()
    duck_pose(kit, flap=0.35, head_tilt=-0.12)
    bust_pose(kit, eyebrow=0.7, sweat=True)
    for i, sb in enumerate(kit.boxes):
        sb.pos = [(-2.05, 0, -0.55), (2.15, 0, -0.55), (0.0, 0, -2.35)][i]
        sb.rot = (0, (-0.35 if i == 0 else 0.35 if i == 1 else 0.0), 0)
        sb.shadow = 0.25
    dt = t - 28.50
    if dt < 0:
        walk = seg(t, 26.20, 28.30)
        kit.bot.pos = (lerp(-1.7, 0.15, walk), 0.06 * abs(math.sin(t * 10)), 1.35 - 0.35 * walk)
        kit.bot.rot = (0, 0, 0.08 * math.sin(t * 10))
        kit.bot.shadow = 0.28
    elif dt < 1.35:
        kit.bot.pos = (0.15 + 4.6 * dt, 0.3 + 5.8 * dt - 4.2 * dt * dt, 1.0 + 0.8 * dt)
        kit.bot.rot = (2.2 * dt, 3.1 * dt, 7.5 * dt)
        kit.bot.shadow = 0.28
    return [kit.ped, kit.bust, kit.duck, kit.bot] + kit.boxes

def cam_s11(u, t):
    c = cam_orbit(u, (0.80, 0.42, 0.30), 2.55, -1.25, 0.95, elev=0.12, elev1=0.42,
                  roll=0.0, roll1=0.20, focal=55, focal1=42, ease_fn=smooth)
    return c

def stage_s11(kit, u, t, eye):
    kit.stage_base()
    k = overshoot(seg(t, 31.45, 31.95))
    duck_pose(kit, flap=0.45 * math.sin(t * 9), head_tilt=0.12, cap=(t > 31.45))
    if t > 31.45:
        kit.duck.scale = (k, 2 - k, k) if k < 1.2 else (1, 1, 1)
    bust_pose(kit, eyebrow=0.3, intern=(t > 32.4))
    return [kit.ped, kit.bust, kit.duck]

def cam_s12(u, t):
    return cam_dolly(u, (0.95, 0.95, 2.35), (0.85, 0.68, 1.55), (0.8, 0.48, 0.35), (0.8, 0.46, 0.35),
                     roll=-0.08, roll1=0.05, focal=82, focal1=90,
                     jitter=0.045 * math.exp(-max(0, t - 35.49) * 5))

def stage_s12(kit, u, t, eye):
    kit.stage_base()
    bite = seg(t, 35.32, 35.49)
    chomp = 1.0 if 35.49 <= t < 35.72 else (0.85 * (1 - seg(t, 35.72, 36.0)))
    duck_pose(kit, cap=True, chomp=chomp, head_tilt=0.06 * math.sin(t * 20) if t > 35.49 else 0,
              flap=0.3 if t > 35.49 else 0)
    kit.lens.pos = (0.82, 0.44, lerp(3.7, 0.62, ease_out(seg(t, 33.5, 35.46))))
    if t >= 35.49:
        rk = ease_out(seg(t, 35.49, 36.2))
        kit.lens.pos = (0.82 + 0.3 * rk, 0.44 + 2.0 * rk, 0.62 + 1.8 * rk)
        kit.lens.rot = (0.4 * rk, 1.2 * rk, 2.5 * rk)
    bust_pose(kit, eyebrow=0.8, intern=True)
    return [kit.duck, kit.lens]

def cam_s13(u, t):
    return cam_dolly(u, (0.0, 1.15, 3.55), (0.0, 0.90, 2.85), (0, 0.62, 0), (0, 0.62, 0),
                     roll=0.03, roll1=-0.02, focal=48, focal1=52, jitter=0.012)

def stage_s13(kit, u, t, eye):
    kit.potato.pos = (0, 0, 0)
    kit.potato.rot = (0, 0, 0.05 * math.sin(t * 2))
    kit.potato.shadow = 0.36
    M.set_group_visible(kit.potato, "flames", False)
    for idx in kit.potato.tags["fan"]:
        p = kit.potato.parts[idx]
        kit.potato.parts[idx] = R.Part(p.mesh, p.mat, p.pos, (0, 0, t * 22), p.scale, p.visible)
    kit.bar.scale = (1.15, 1.15, 1.15)
    bar_fill(kit, 0.03 + 0.005 * math.sin(t * 6), eye, pos=(0, 0.78, 0.55))
    return [kit.potato, kit.bar]

def cam_s14(u, t):
    return cam_dolly(u, (0.0, 1.35, 1.85), (0.0, 1.10, 3.65), (0, 1.0, 0), (0, 0.68, 0),
                     roll=-0.04, roll1=0.06, focal=72, focal1=38,
                     jitter=0.015 + 0.03 * seg(t, 42.0, 44.3))

def stage_s14(kit, u, t, eye):
    kit.potato.pos = (0, 0, 0)
    kit.potato.rot = (0, 0, 0.08 * math.sin(t * 16))
    kit.potato.shadow = 0.36
    M.set_group_visible(kit.potato, "flames", (t > 41.2))
    for idx in kit.potato.tags["fan"]:
        p = kit.potato.parts[idx]
        kit.potato.parts[idx] = R.Part(p.mesh, p.mat, p.pos, (0, 0, t * 36), p.scale, p.visible)
    done = seg(t, 44.22, 44.32)
    bar_fill(kit, lerp(0.035, 1.0, overshoot(done)), eye, pos=(0, 1.42, 0.05))
    kit.smoke_rise(t - 40.6, origin=(0.0, 0.55, 0.0), active=(t > 41.2))
    kit.confetti_burst(t - 44.32, origin=(0, 1.4, 0), active=(t >= 44.32))
    return [kit.potato, kit.bar] + kit.smoke + kit.confetti

def cam_s15(u, t):
    return cam_orbit(u, (0.0, 1.05, 0), 4.35, 0.20, 0.92, elev=0.19, elev1=0.24,
                     roll=-0.12, roll1=0.05, focal=40, focal1=48, jitter=0.012)

def stage_s15(kit, u, t, eye):
    kit.stage_base()
    hop = abs(math.sin((t - 44.32) * 6.5))
    kit.duck.pos = (0.80, 0.42 * hop, 0.30)
    kit.bust.pos = (-0.85, 1.0 + 0.22 * abs(math.sin((t - 44.32) * 6.5 + 1.4)), 0)
    duck_pose(kit, cap=True, flap=0.8 * hop, squash=-0.08 * hop)
    bust_pose(kit, eyebrow=0.4, intern=True)
    bar_fill(kit, 1.0, eye, pos=(0.0, 2.55, 0.0))
    kit.confetti_burst(t - 44.32, origin=(0.0, 1.8, 0.0), active=True)
    kit.cheese.pos = (2.6, 0.56, -1.7)
    kit.cheese.rot = (math.pi / 2, 0, 1.0 + (t - 44.32) * 1.2)
    kit.cheese.shadow = 0.58
    return [kit.ped, kit.bust, kit.duck, kit.bar, kit.cheese] + kit.boxes + kit.confetti

def cam_s16(u, t):
    return cam_dolly(u, (-0.30, 1.30, 3.85), (-0.05, 1.35, 3.40), (-0.25, 1.20, 0), (-0.25, 1.20, 0),
                     roll=0.16, roll1=0.10, focal=44, focal1=40)

def stage_s16(kit, u, t, eye):
    kit.ped.pos = (-0.85, 0, 0)
    kit.ped.shadow = 0.55
    kit.duck.pos = (-0.85, 1.0, 0)
    kit.duck.shadow = 0.0
    kit.duck.rot = (0, 0.12 * math.sin(t * 2), 0)
    duck_pose(kit, cap=True, flap=0.12 * math.sin(t * 3))
    kit.bust.pos = (0.70, 0, 0.15)
    kit.bust.shadow = 0.42
    kit.bust.rot = (0, -0.25, -0.05)
    bust_pose(kit, eyebrow=-0.3, intern=True)
    kit.beam.pos = (-0.85, 3.9, 0)
    kit.beam.scale = (0.75, 3.1, 0.75)
    kit.cheese.pos = (2.3, 0.56, -1.8)
    kit.cheese.rot = (math.pi / 2, 0, t * 0.6)
    kit.cheese.shadow = 0.58
    return [kit.ped, kit.duck, kit.bust, kit.cheese, kit.beam]

def cam_s17(u, t):
    return cam_orbit(u, (-0.30, 1.15, 0), 3.80, -0.28, 0.36, elev=0.13, elev1=0.17,
                     roll=-0.05, roll1=0.03, focal=50, focal1=46)

def stage_s17(kit, u, t, eye):
    kit.ped.pos = (-0.85, 0, 0)
    kit.ped.shadow = 0.55
    k = overshoot(seg(t, 50.59, 51.05))
    hop = 0.42 * math.sin(math.pi * c01((t - 50.59) / 0.46)) if t > 50.59 else 0
    kit.duck.pos = (-0.85, 1.0 + hop, 0)
    kit.duck.shadow = 0.0
    kit.duck.rot = (0, 0.18 * math.sin((t - 50.29) * 1.8), 0.05 * math.sin(t * 9))
    duck_pose(kit, cap=True, flap=0.45 * math.sin(t * 11), squash=-0.12 * hop)
    kit.bust.pos = (0.70, 0, 0.15)
    kit.bust.shadow = 0.42
    kit.bust.rot = (0, -0.25, -0.06 - 0.08 * seg(t, 50.6, 52.0))
    bust_pose(kit, eyebrow=-0.4, sweat=True, intern=True)
    kit.beam.pos = (-0.85, 3.9, 0)
    kit.beam.scale = (0.78, 3.1, 0.78)
    return [kit.ped, kit.duck, kit.bust, kit.beam]

def cam_s18(u, t):
    return cam_dolly(u, (-0.75, 1.78, 2.05), (-0.85, 1.72, 1.75), (-0.85, 1.55, 0), (-0.85, 1.55, 0),
                     roll=-0.04, roll1=0.03, focal=90, focal1=76)

def stage_s18(kit, u, t, eye):
    kit.ped.pos = (-0.85, 0, 0)
    kit.ped.shadow = 0.55
    kit.duck.pos = (-0.85, 1.0, 0)
    kit.duck.shadow = 0.0
    duck_pose(kit, cap=True, flap=0.65 + 0.25 * math.sin(t * 10), head_tilt=0.10 * math.sin(t * 3))
    kit.confetti_burst(t - 53.4, origin=(-0.85, 2.0, 0.1), active=(t > 53.4))
    return [kit.ped, kit.duck] + kit.confetti

def cam_s19(u, t):
    if t < 58.30:
        return cam_dolly(smooth(seg(t, 56.65, 58.30)), (0.0, 0.95, 4.2), (0.0, 0.85, 3.1),
                         (0.0, 0.8, 0), (0.0, 0.8, 1.8), roll=-0.06, roll1=0.10,
                         focal=40, focal1=46, jitter=0.028 + 0.08 * seg(t, 57.7, 57.85))
    return cam_orbit(smooth(seg(t, 58.30, 60.0)), (1.15, 0.72, -0.6), 3.2, -0.25, 0.15,
                     elev=0.18, roll=-0.06, focal=52)

def stage_s19(kit, u, t, eye):
    if t < 58.30:
        kit.stage_base()
        duck_pose(kit, cap=True, flap=1.0)
        bust_pose(kit, eyebrow=1.0, sweat=True, intern=True)
        dive = ease_out(seg(t, 57.15, 57.75))
        kit.duck.pos = (0.80 - 2.4 * dive, -0.8 * dive, 0.30)
        kit.bust.pos = (-0.85, 1.0 - 1.5 * dive, -1.5 * dive)
        k = ease_out(seg(t, 56.65, 57.77))
        kit.cheese.pos = (lerp(4.6, 0.0, k), 0.56, lerp(-0.8, 2.55, k))
        kit.cheese.rot = (math.pi / 2, 0, -8.5 * k)
        kit.cheese.scale = (1, 1, 1)
        kit.cheese.shadow = 0.58
        return [kit.ped, kit.bust, kit.duck, kit.cheese]
    # End card: cheese wheel hero against dark backdrop
    kit.cheese.pos = (1.15, 0.72, -0.6)
    kit.cheese.rot = (math.pi / 2 + 0.25, 0, (t - 58.3) * 1.1)
    kit.cheese.scale = (1.35, 1.35, 1.35)
    kit.cheese.shadow = 0.0
    kit.beam.pos = (1.15, 3.6, -0.6)
    kit.beam.scale = (1.2, 3.2, 1.2)
    kit.confetti_burst(t - 58.07, origin=(0.0, 1.5, 0.3), active=True)
    return [kit.cheese, kit.beam] + kit.confetti

END_BG = np.ascontiguousarray(np.broadcast_to(np.array([0.06, 0.08, 0.16], dtype=np.float32)[None, None, :], (H, W, 3)))

SHOTS = [
    dict(id="S01", start=0.00, end=2.60, rig="crash_zoom", label="Cold open: clapperboard",
         gag="clapper slam_in + yeet_out", cam=cam_s01, stage=stage_s01,
         overlay=dict(text="60 SECONDS", sub="OF UNNECESSARY 3D", style="impact_slam", start=0.20, end=2.45, color="ffd21f")),
    dict(id="S02", start=2.60, end=5.86, rig="orbit", label="Pedestal reveal & bust slam",
         gag="bust slam_in", cam=cam_s02, stage=stage_s02,
         overlay=dict(text="STEP 1", sub="A SERIOUS, EXPENSIVE 3D ASSET", style="kinetic_pop", start=2.90, end=5.70, color="f5b942")),
    dict(id="S03", start=5.86, end=8.80, rig="orbit", label="Hero bust close-up",
         gag="spring settle + dramatic turn", cam=cam_s03, stage=stage_s03,
         overlay=dict(text="$999,999 OF ART", style="caption_card", start=6.20, end=8.55, color="fbfaf6")),
    dict(id="S04", start=8.80, end=11.16, rig="dutch_tilt", label="Duck approaches",
         gag="eyebrow raise + sweat", cam=cam_s04, stage=stage_s04,
         overlay=dict(text="AND THEN...", style="caption_card", start=9.15, end=11.00, color="ffd21f")),
    dict(id="S05", start=11.16, end=13.71, rig="crash_zoom", label="Duck slams in",
         gag="duck slam_in + squash & stretch", cam=cam_s05, stage=stage_s05,
         overlay=dict(text="THE RUBBER DUCK", style="impact_slam", start=11.48, end=13.60, color="ffd21f")),
    dict(id="S06", start=13.71, end=16.71, rig="dutch_tilt", label="Artisanal tension",
         gag="gauge scale_pop + confetti explosion", cam=cam_s06, stage=stage_s06,
         overlay=dict(text="ARTISANAL TENSION", style="kinetic_pop", start=13.85, end=16.55, color="e93c46")),
    dict(id="S07", start=16.71, end=20.13, rig="orbit", label="Softboxes swing in",
         gag="3x softbox slam_in", cam=cam_s07, stage=stage_s07,
         overlay=dict(text="STEP 2", sub="CINEMATIC LIGHTING", style="kinetic_pop", start=16.90, end=19.95, color="19b8b0")),
    dict(id="S08", start=20.13, end=24.18, rig="crash_zoom", label="Cheese wheel rolls in",
         gag="cheese roll + duck shades scale_pop", cam=cam_s08, stage=stage_s08,
         overlay=dict(text="ONE MILDLY DRAMATIC CHEESE WHEEL", style="caption_card", start=20.45, end=24.00, color="ffc836")),
    dict(id="S09", start=24.18, end=26.20, rig="whip_pan", label="Keyframe something bold",
         gag="duck squash -> cheese yeet_out", cam=cam_s09, stage=stage_s09,
         overlay=dict(text="STEP 3", sub="KEYFRAME BOLD", style="kinetic_pop", start=24.30, end=26.05, color="e93c46")),
    dict(id="S10", start=26.20, end=30.70, rig="handheld_shake", label="Yeet the physics engine",
         gag="physics bot yeet_out + spin", cam=cam_s10, stage=stage_s10,
         overlay=dict(text="PHYSICS ENGINE: FIRED", style="impact_slam", start=28.48, end=30.55, color="19b8b0")),
    dict(id="S11", start=30.70, end=33.40, rig="orbit", label="Director duck",
         gag="director cap scale_pop + fast orbit", cam=cam_s11, stage=stage_s11,
         overlay=dict(text="STEP 4", sub="DYNAMIC CAMERA WORK", style="kinetic_pop", start=30.90, end=33.25, color="f5b942")),
    dict(id="S12", start=33.40, end=36.95, rig="crash_zoom", label="Never touch the duck",
         gag="lens slide_in + duck chomp + recoil", cam=cam_s12, stage=stage_s12,
         overlay=dict(text="CHOMP!", style="impact_slam", start=35.49, end=36.80, color="e93c46")),
    dict(id="S13", start=36.95, end=40.60, rig="handheld_shake", label="Render on a potato",
         gag="potato wobble + spinning fan + 3% bar", cam=cam_s13, stage=stage_s13,
         overlay=dict(text="STEP 5", sub="RENDER ON A POTATO", style="kinetic_pop", start=37.15, end=40.40, color="35d47a")),
    dict(id="S14", start=40.60, end=44.32, rig="crash_zoom", label="Potato overheating",
         gag="flames + smoke + 3% -> 100% slam", cam=cam_s14, stage=stage_s14,
         overlay=dict(text="3%... 3%... 3%...", style="caption_card", start=40.90, end=44.20, color="ff7a18")),
    dict(id="S15", start=44.32, end=47.30, rig="orbit", label="Render done celebration",
         gag="confetti burst + duck/bust bounce", cam=cam_s15, stage=stage_s15,
         overlay=dict(text="WAIT... IT'S DONE?!", sub="1080p · 60 SECONDS", style="impact_slam", start=44.42, end=47.15, color="35d47a")),
    dict(id="S16", start=47.30, end=50.29, rig="dutch_tilt", label="Hire a duck",
         gag="duck on pedestal + bust intern scale_pop", cam=cam_s16, stage=stage_s16,
         overlay=dict(text="THE SECRET: HIRE A DUCK", style="kinetic_pop", start=47.50, end=50.10, color="ffd21f")),
    dict(id="S17", start=50.29, end=53.20, rig="orbit", label="Smug duck bounce",
         gag="duck bounce + intern bow", cam=cam_s17, stage=stage_s17,
         overlay=dict(text="THE BUST IS NOW ITS INTERN", style="caption_card", start=50.55, end=53.05, color="fbfaf6")),
    dict(id="S18", start=53.20, end=56.65, rig="crash_zoom", label="Subscribe ask",
         gag="duck wing point + confetti", cam=cam_s18, stage=stage_s18,
         overlay=dict(text="LIKE & SUBSCRIBE", style="kinetic_pop", start=53.40, end=56.50, color="ffd21f")),
    dict(id="S19", start=56.65, end=60.00, rig="handheld_shake", label="Cheese wheel finds you / end card",
         gag="cheese slam_in + end card", cam=cam_s19, stage=stage_s19,
         overlay=dict(text="SUBSCRIBE", sub="OR THE CHEESE WHEEL FINDS YOU", style="end_card", start=58.30, end=60.00, color="ffd21f")),
]

# --------------------------------------------------------------------------- #
# Kinetic typography & camera HUD
# --------------------------------------------------------------------------- #

NAVY = (16, 22, 40)


def _txt_layer(size, text, fnt, fill, outline=NAVY, ow=9, shadow=True):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bbox = d.textbbox((0, 0), text, font=fnt, stroke_width=ow)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    return layer, d, tw, th, bbox


def _paste_rot(img, layer, cx, cy, angle):
    if abs(angle) > 0.15:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=False, center=(cx, cy))
    img.paste(layer, (0, 0), layer)


def draw_overlay(img, t, shot):
    # Re-scale coordinates from reference 1920x1080 if rendering previews smaller
    W, H = img.size
    sc = W / 1920.0
    def S(v):
        return int(v * sc)
    fsc = lambda n: max(10, int(n * sc))

    # Camera HUD (mockumentary flavour), hidden on end card
    if t < 58.30:
        hud = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hud)
        x0, y0, x1, y1 = S(1560), S(36), S(1884), S(94)
        hd.rounded_rectangle([x0, y0, x1, y1], radius=S(14), fill=(14, 18, 32, 165))
        blink = 180 + 75 * math.sin(t * 7)
        hd.ellipse([S(1582), S(55), S(1604), S(77)], fill=(235, 55, 65, int(blink)))
        tc = f"00:{int(t):02d}:{int((t % 1) * 30):02d}"
        hd.text((S(1620), S(48)), tc + "   1080p", font=font(fsc(26), mono=True), fill=(250, 248, 240, 235))
        img.paste(hud, (0, 0), hud)

    ov = shot.get("overlay")
    if not ov or not (ov["start"] <= t <= ov["end"]):
        return img
    style = ov["style"]
    text = ov["text"]
    sub = ov.get("sub")
    col = ov.get("color", "ffd21f")
    fill = tuple(int(col[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    a = seg(t, ov["start"], ov["start"] + 0.24)
    out_a = seg(t, ov["end"] - 0.16, ov["end"])

    if style == "end_card":
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        pop = overshoot(a)
        f1 = font(fsc(int(138 * min(1.12, pop))))
        x, y = S(105), S(310)
        d.text((x + S(8), y + S(10)), text, font=f1, fill=(0, 0, 0, 150), stroke_width=S(14), stroke_fill=(0, 0, 0, 150))
        d.text((x, y), text, font=f1, fill=fill, stroke_width=S(12), stroke_fill=NAVY + (255,))
        if sub:
            f2 = font(fsc(42))
            d.text((S(115), S(500)), sub, font=f2, fill=(250, 248, 240, 240), stroke_width=S(5), stroke_fill=NAVY + (255,))
        d.rounded_rectangle([S(115), S(600), S(560), S(660)], radius=S(14), fill=(245, 185, 66, 235))
        d.text((S(140), S(611)), "60s · 1080p · 3D", font=font(fsc(28), mono=True), fill=NAVY + (255,))
        img.paste(layer, (0, 0), layer)
        return img

    if style == "caption_card":
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        f = font(fsc(52))
        bb = d.textbbox((0, 0), text, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pad_x, pad_y = S(34), S(18)
        cx, cy = W // 2, S(940)
        box = [cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y]
        d.rounded_rectangle(box, radius=S(22), fill=NAVY + (225,), outline=fill, width=S(4))
        d.text((box[0] + pad_x, box[1] + pad_y - bb[1]), text, font=f, fill=(252, 250, 244, 255))
        if out_a > 0:
            overlay_alpha = int(255 * (1 - out_a))
            layer.putalpha(Image.eval(layer.getchannel("A"), lambda v: v * overlay_alpha // 255))
        img.paste(layer, (0, 0), layer)
        return img

    # kinetic_pop / impact_slam
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if style == "impact_slam":
        pop = lerp(1.65, 1.0, ease_out(a))
        fsize = int(118 * pop)
        cx, cy = W // 2, S(760)
        angle = 3.5 * (1 - ease_out(a)) - 1.5
        if sub:
            fsub = font(fsc(42))
            sb = d.textbbox((0, 0), sub, font=fsub)
            sw = sb[2] - sb[0]
            d.rounded_rectangle([cx - sw // 2 - S(30), cy + S(95), cx + sw // 2 + S(30), cy + S(165)],
                                radius=S(16), fill=NAVY + (225,))
            d.text((cx - sw // 2, cy + S(105) - sb[1]), sub, font=fsub, fill=(252, 250, 244, 255))
    else:
        pop = max(0.05, overshoot(a))
        fsize = int(78 * min(1.15, pop))
        cx, cy = W // 2, S(170)
        angle = -2.0 * math.sin(a * math.pi)
        if sub:
            fsub = font(fsc(40))
            sb = d.textbbox((0, 0), sub, font=fsub)
            sw = sb[2] - sb[0]
            bx0, by0 = cx - sw // 2 - S(28), cy + S(88)
            d.rounded_rectangle([bx0, by0, bx0 + sw + S(56), by0 + S(66)],
                                radius=S(16), fill=NAVY + (220,), outline=fill, width=S(3))
            d.text((cx - sw // 2, by0 + S(11) - sb[1]), sub, font=fsub, fill=(252, 250, 244, 255))
    f = font(fsc(fsize))
    bb = d.textbbox((0, 0), text, font=f, stroke_width=S(10))
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = cx - tw // 2 - bb[0], cy - th // 2 - bb[1]
    d.text((tx + S(7), ty + S(9)), text, font=f, fill=(0, 0, 0, 120), stroke_width=S(11), stroke_fill=(0, 0, 0, 100))
    d.text((tx, ty), text, font=f, fill=fill, stroke_width=S(10), stroke_fill=NAVY + (255,))
    if out_a > 0:
        alpha = int(255 * (1 - out_a))
        layer.putalpha(Image.eval(layer.getchannel("A"), lambda v: v * alpha // 255))
    _paste_rot(img, layer, cx, cy, angle)
    return img


def find_shot(t):
    for s in SHOTS:
        if s["start"] <= t < s["end"]:
            return s
    return SHOTS[-1]


def render_frame(t, renderer, kit, overlays=True):
    shot = find_shot(t)
    u = c01((t - shot["start"]) / (shot["end"] - shot["start"]))
    kit.reset()
    eye, target, roll, focal = shot["cam"](u, t)
    insts = shot["stage"](kit, u, t, eye)
    mb = 0.0
    if shot["rig"] == "whip_pan" and 25.50 <= t <= 25.98:
        mb = 0.42 * math.sin(math.pi * seg(t, 25.50, 25.98))
    if shot["id"] == "S11" and 32.10 <= t <= 32.50:
        mb = 0.22
    flash = 0.0
    if 35.49 <= t < 35.85:
        flash = 0.45 * math.exp(-(t - 35.49) * 13)
    if 57.77 <= t < 58.15:
        flash = 0.65 * math.exp(-(t - 57.77) * 9)
    if 44.32 <= t < 44.60:
        flash = 0.30 * math.exp(-(t - 44.32) * 12)
    bg = END_BG if t >= 58.30 else None
    img = renderer.render(insts, eye, target, roll, focal,
                          motion_blur=mb, flash=flash, bg_override=bg)
    if overlays:
        img = draw_overlay(img, t, shot)
    return img


# --------------------------------------------------------------------------- #
# CLI: diagnostic stills / contact sheet / full 1080p render
# --------------------------------------------------------------------------- #

def make_stills(times, width=1920, height=1080):
    os.makedirs("target/stills", exist_ok=True)
    renderer = R.Renderer(width, height, ss=2 if width >= 1280 else 1)
    kit = Kit()
    paths = []
    for t in times:
        img = render_frame(t, renderer, kit)
        p = f"target/stills/t_{t:06.2f}.png"
        img.save(p)
        paths.append(p)
        print("still", t, "->", p, flush=True)
    # contact sheet
    tw, th = 480, 270
    cols = 4
    rows = math.ceil(len(paths) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 34)), (18, 22, 34))
    sd = ImageDraw.Draw(sheet)
    for i, p in enumerate(paths):
        im = Image.open(p).resize((tw, th), Image.LANCZOS)
        x, y = (i % cols) * tw, (i // cols) * (th + 34)
        sheet.paste(im, (x, y + 34))
        sd.text((x + 10, y + 6), f"t={os.path.basename(p)[2:8]}s  {find_shot(float(os.path.basename(p)[2:8]))['id']}",
                font=font(20, mono=True), fill=(245, 200, 90))
    sheet.save("target/stills/contact_sheet.png")
    print("contact sheet -> target/stills/contact_sheet.png")


def render_chunk(start_frame, end_frame, out_path):
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    W, H = 1920, 1080
    renderer = R.Renderer(W, H, ss=2)
    kit = Kit()
    cmd = [ffmpeg, "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-threads", "1", out_path]
    proc = __import__("subprocess").Popen(cmd, stdin=__import__("subprocess").PIPE)
    for f in range(start_frame, end_frame):
        t = f / FPS
        img = render_frame(t, renderer, kit)
        proc.stdin.write(img.tobytes())
        if f % 150 == 0:
            print(f"frame {f}/{end_frame} ({t:.1f}s)", flush=True)
    proc.stdin.close()
    assert proc.wait() == 0, "ffmpeg chunk failed"


def render_full():
    import subprocess
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    if not os.path.exists("target/libraster.so"):
        cc = next((c for c in ("gcc", "clang", "cc") if shutil.which(c)), None)
        if cc is None:
            raise SystemExit("No C compiler found (need gcc, clang, or cc on PATH). "
                             "On Windows install MSYS2/WinLibs gcc; on macOS: xcode-select --install.")
        subprocess.run([cc, "-O3", "-shared", "-fPIC", "-o", "target/libraster.so", "src/raster.c"], check=True)
    mid = 900
    p1 = subprocess.Popen([sys.executable, __file__, "--chunk", "0", str(mid), "target/chunk0.mp4"])
    p2 = subprocess.Popen([sys.executable, __file__, "--chunk", str(mid), "1800", "target/chunk1.mp4"])
    assert p1.wait() == 0 and p2.wait() == 0, "chunk render failed"
    with open("target/concat.txt", "w") as fp:
        fp.write("file 'chunk0.mp4'\nfile 'chunk1.mp4'\n")
    out = "target/blockbuster-in-60-seconds.mp4"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", "target/concat.txt", "-i", "target/audio/narration.wav",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", out], check=True)
    print("FINAL VIDEO:", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", type=str)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--chunk", nargs=3)
    args = ap.parse_args()
    if args.chunk:
        render_chunk(int(args.chunk[0]), int(args.chunk[1]), args.chunk[2])
    elif args.render:
        render_full()
    elif args.stills:
        make_stills([float(x) for x in args.stills.split(",")], args.width, int(args.width * 9 / 16))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
