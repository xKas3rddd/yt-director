"""Compact, dependency-light software 3D renderer used for the Bloodshot-style short.

Features: perspective camera (focal mm on 36mm full-frame sensor), quaternion-free
Euler transforms, smooth/flat per-vertex Gouraud + Blinn-Phong shading, 3-point
studio lighting, hemisphere ambient, z-buffer with analytic edge AA, soft contact
shadows, exponential distance haze, emissive bloom, and vignette/grain grade.
"""

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageFilter

F32 = np.float32


# --------------------------------------------------------------------------- #
# Matrix math
# --------------------------------------------------------------------------- #

def mat_identity():
    return np.eye(4, dtype=F32)


def mat_mul(a, b):
    return (a @ b).astype(F32)


def mat_translate(x, y, z):
    m = np.eye(4, dtype=F32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat_scale(x, y=None, z=None):
    y = x if y is None else y
    z = x if z is None else z
    m = np.eye(4, dtype=F32)
    m[0, 0], m[1, 1], m[2, 2] = x, y, z
    return m


def mat_rot_x(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype=F32)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def mat_rot_y(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype=F32)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def mat_rot_z(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype=F32)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def compose(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """T * Rz * Ry * Rx * S"""
    m = mat_translate(*pos)
    m = mat_mul(m, mat_rot_z(rot[2]))
    m = mat_mul(m, mat_rot_y(rot[1]))
    m = mat_mul(m, mat_rot_x(rot[0]))
    m = mat_mul(m, mat_scale(*scale) if not np.isscalar(scale) else mat_scale(scale))
    return m


def look_at(eye, target, roll=0.0):
    eye = np.asarray(eye, dtype=F32)
    target = np.asarray(target, dtype=F32)
    f = target - eye
    f /= max(np.linalg.norm(f), 1e-8)
    up0 = np.array([0.0, 1.0, 0.0], dtype=F32)
    if abs(float(np.dot(f, up0))) > 0.995:
        up0 = np.array([0.0, 0.0, -1.0], dtype=F32)
    r = np.cross(f, up0)
    r /= max(np.linalg.norm(r), 1e-8)
    u = np.cross(r, f)
    if abs(roll) > 1e-6:
        c, s = math.cos(roll), math.sin(roll)
        r2 = c * r + s * u
        u2 = -s * r + c * u
        r, u = r2, u2
    m = np.eye(4, dtype=F32)
    m[0, :3] = r
    m[1, :3] = u
    m[2, :3] = -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


# --------------------------------------------------------------------------- #
# Mesh builders
# --------------------------------------------------------------------------- #

@dataclass
class Mesh:
    verts: np.ndarray       # (V,3) float32
    faces: np.ndarray       # (F,3) int32
    normals: np.ndarray     # (V,3) float32 (smooth) or (F,3) when flat=True
    flat: bool = False
    uvs: np.ndarray = None
    _corners: tuple = None

    def as_corners(self):
        """Expand flat-shaded mesh into unique per-face corners."""
        if self._corners is None:
            f = np.arange(len(self.faces) * 3, dtype=np.int32).reshape(-1, 3)
            v = self.verts[self.faces.ravel()]
            n = np.repeat(self.normals, 3, axis=0) if self.flat else self.normals[self.faces.ravel()]
            self._corners = (v, n, f)
        return self._corners

    @staticmethod
    def from_raw(verts, faces, smooth=True, flip=False):
        verts = np.asarray(verts, dtype=F32)
        faces = np.asarray(faces, dtype=np.int32)
        if flip:
            faces = faces[:, [0, 2, 1]]
        v0, v1, v2 = verts[faces[:, 0]], verts[faces[:, 1]], verts[faces[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-8)
        if smooth:
            vn = np.zeros_like(verts)
            for k in range(3):
                np.add.at(vn, faces[:, k], fn)
            vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-8)
            return Mesh(verts, faces, vn, flat=False)
        return Mesh(verts, faces, fn, flat=True)


def icosphere(subdiv=2):
    t = (1 + math.sqrt(5)) / 2
    verts = np.array([
        [-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0],
        [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t],
        [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1],
    ], dtype=F32)
    verts /= np.linalg.norm(verts, axis=1, keepdims=True)
    faces = np.array([
        [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
        [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
        [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
        [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
    ], dtype=np.int32)
    for _ in range(subdiv):
        cache = {}
        new_faces = []
        def mid(i, j):
            key = (min(i, j), max(i, j))
            if key not in cache:
                v = (verts[i] + verts[j]) * 0.5
                v /= np.linalg.norm(v)
                cache[key] = len(verts_local)
                verts_local.append(v)
            return cache[key]
        verts_local = list(verts)
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            new_faces.extend([[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]])
        verts = np.asarray(verts_local, dtype=F32)
        faces = np.asarray(new_faces, dtype=np.int32)
    return Mesh.from_raw(verts, faces, smooth=True)


def uv_sphere(segs=16, rings=10):
    verts, faces = [], []
    for j in range(rings + 1):
        phi = math.pi * j / rings
        for i in range(segs):
            th = 2 * math.pi * i / segs
            verts.append([math.sin(phi) * math.cos(th), math.cos(phi), math.sin(phi) * math.sin(th)])
    for j in range(rings):
        for i in range(segs):
            a = j * segs + i
            b = j * segs + (i + 1) % segs
            c = (j + 1) * segs + i
            d = (j + 1) * segs + (i + 1) % segs
            if j != 0:
                faces.append([a, c, b])
            if j != rings - 1:
                faces.append([b, c, d])
    return Mesh.from_raw(verts, faces, smooth=True, flip=True)


def box_mesh():
    v = np.array([
        [-.5, -.5, -.5], [.5, -.5, -.5], [.5, .5, -.5], [-.5, .5, -.5],
        [-.5, -.5, .5], [.5, -.5, .5], [.5, .5, .5], [-.5, .5, .5],
    ], dtype=F32)
    f = np.array([
        [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
        [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7],
    ], dtype=np.int32)
    return Mesh.from_raw(v, f, smooth=False)


def cylinder(segs=20, r_top=1.0, r_bot=1.0, height=1.0, start=0.0, sweep=2 * math.pi, caps=True):
    verts, faces = [], []
    closed = abs(sweep - 2 * math.pi) < 1e-5
    n = segs if closed else segs + 1
    for i in range(n):
        th = start + sweep * i / segs
        c, s = math.cos(th), math.sin(th)
        verts.append([r_bot * c, -height / 2, r_bot * s])
        verts.append([r_top * c, height / 2, r_top * s])
    for i in range(segs):
        a = 2 * i
        b = 2 * ((i + 1) % n if closed else i + 1)
        faces.append([a, b, b + 1])
        faces.append([a, b + 1, a + 1])
    if caps:
        cb = len(verts); verts.append([0, -height / 2, 0])
        ct = len(verts); verts.append([0, height / 2, 0])
        for i in range(segs):
            a = 2 * i
            b = 2 * ((i + 1) % n if closed else i + 1)
            faces.append([cb, b, a])
            faces.append([ct, a + 1, b + 1])
        if not closed:
            faces.append([cb, 0, 1])
            j = 2 * segs
            faces.append([cb, j + 1, j])
            faces.append([ct, 1, 0])
            faces.append([ct, j, j + 1])
    return Mesh.from_raw(verts, faces, smooth=False, flip=True)


def lathe(profile, segs=20, smooth=True):
    """profile: list of (radius, y) from bottom to top"""
    verts, faces = [], []
    m = len(profile)
    for r, y in profile:
        for i in range(segs):
            th = 2 * math.pi * i / segs
            verts.append([r * math.cos(th), y, r * math.sin(th)])
    for j in range(m - 1):
        for i in range(segs):
            a = j * segs + i
            b = j * segs + (i + 1) % segs
            c = (j + 1) * segs + i
            d = (j + 1) * segs + (i + 1) % segs
            faces.append([a, b, d])
            faces.append([a, d, c])
    cb = len(verts); verts.append([0, profile[0][1], 0])
    ct = len(verts); verts.append([0, profile[-1][1], 0])
    for i in range(segs):
        faces.append([cb, (i + 1) % segs, i])
        j = (m - 1) * segs
        faces.append([ct, j + i, j + (i + 1) % segs])
    return Mesh.from_raw(verts, faces, smooth=smooth, flip=True)


def torus(major=1.0, minor=0.25, segs=24, tube_segs=8):
    verts, faces = [], []
    for i in range(segs):
        u = 2 * math.pi * i / segs
        cu, su = math.cos(u), math.sin(u)
        for j in range(tube_segs):
            v = 2 * math.pi * j / tube_segs
            r = major + minor * math.cos(v)
            verts.append([r * cu, minor * math.sin(v), r * su])
    for i in range(segs):
        for j in range(tube_segs):
            a = i * tube_segs + j
            b = ((i + 1) % segs) * tube_segs + j
            c = ((i + 1) % segs) * tube_segs + (j + 1) % tube_segs
            d = i * tube_segs + (j + 1) % tube_segs
            faces.append([a, b, c])
            faces.append([a, c, d])
    return Mesh.from_raw(verts, faces, smooth=True, flip=True)


def extrude_polygon(pts, depth=0.1):
    """Extrude 2D polygon (x,y) along z from -depth/2 to +depth/2."""
    n = len(pts)
    verts = [[x, y, -depth / 2] for x, y in pts] + [[x, y, depth / 2] for x, y in pts]
    faces = []
    for i in range(1, n - 1):
        faces.append([0, i + 1, i])
        faces.append([n, n + i, n + i + 1])
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j])
        faces.append([i, n + j, n + i])
    return Mesh.from_raw(verts, faces, smooth=False)


def quad_mesh():
    v = np.array([[-.5, -.5, 0], [.5, -.5, 0], [.5, .5, 0], [-.5, .5, 0]], dtype=F32)
    return Mesh.from_raw(v, np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32), smooth=False)


# Cached shared meshes
M_SPHERE2 = icosphere(2)
M_SPHERE3 = icosphere(3)
M_SPHERE1 = icosphere(1)
M_UV_SPHERE = uv_sphere(18, 12)
M_BOX = box_mesh()
M_CYL = cylinder(18)
M_CONE = cylinder(16, 0.0, 1.0, 1.0)
M_QUAD = quad_mesh()
M_TORUS = torus(1.0, 0.25, 22, 8)


# --------------------------------------------------------------------------- #
# Materials & renderable instances
# --------------------------------------------------------------------------- #

@dataclass
class Material:
    color: tuple = (0.8, 0.8, 0.8)
    spec: float = 0.25
    shininess: float = 24.0
    emissive: tuple = (0.0, 0.0, 0.0)
    alpha: float = 1.0
    double_sided: bool = False


@dataclass
class Part:
    mesh: Mesh
    mat: Material
    pos: tuple = (0, 0, 0)
    rot: tuple = (0, 0, 0)
    scale: tuple = (1, 1, 1)
    visible: bool = True


@dataclass
class Instance:
    parts: list
    pos: tuple = (0, 0, 0)
    rot: tuple = (0, 0, 0)
    scale: tuple = (1, 1, 1)
    shadow: float = 1.0        # shadow radius multiplier (0 disables)
    shadow_height: float = 0.0
    name: str = ""
    tags: dict = field(default_factory=dict)


Mat = Material


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


# --------------------------------------------------------------------------- #
# Renderer
# --------------------------------------------------------------------------- #

class Renderer:
    def __init__(self, width=1920, height=1080, focal=45.0, bpm=120.0,
                 bg_top=(0.20, 0.24, 0.36), bg_bot=(0.97, 0.88, 0.78),
                 key_dir=(-0.55, 0.78, 0.45), key_col=(1.0, 0.93, 0.82),
                 fill_dir=(0.7, 0.35, 0.55), fill_col=(0.62, 0.78, 1.0),
                 rim_dir=(0.15, 0.5, -0.9), rim_col=(1.0, 0.80, 0.58),
                 ambient=(0.34, 0.36, 0.44)):
        self.W, self.H = width, height
        self.focal = focal
        self.bpm = bpm
        self.bg_top = np.array(bg_top, dtype=F32)
        self.bg_bot = np.array(bg_bot, dtype=F32)
        self.key_dir = self._norm(key_dir)
        self.key_col = np.array(key_col, dtype=F32)
        self.fill_dir = self._norm(fill_dir)
        self.fill_col = np.array(fill_col, dtype=F32)
        self.rim_dir = self._norm(rim_dir)
        self.rim_col = np.array(rim_col, dtype=F32)
        self.ambient = np.array(ambient, dtype=F32)
        self.fx = self.W * focal / 36.0
        self.fy = self.H * focal / 20.25
        self._bg = self._make_bg()
        self.floor_tiles = self._make_floor()

    @staticmethod
    def _norm(v):
        a = np.asarray(v, dtype=F32)
        return a / max(np.linalg.norm(a), 1e-8)

    def _make_bg(self):
        y = np.linspace(0, 1, self.H, dtype=F32)[:, None, None]
        t = y ** 0.85
        bg = self.bg_top[None, None, :] * (1 - t) + self.bg_bot[None, None, :] * t
        # soft studio glow behind the subject
        x = np.linspace(-1, 1, self.W, dtype=F32)[None, :, None]
        yy = np.linspace(-1, 1, self.H, dtype=F32)[:, None, None]
        glow = np.exp(-((x * 0.85) ** 2 + ((yy + 0.05) * 1.15) ** 2) * 2.4) * 0.10
        bg = np.clip(bg + glow, 0, 1)
        return np.broadcast_to(bg, (self.H, self.W, 3)).copy()

    def _make_floor(self):
        """Tiled studio floor on y=0, 2m tiles from -14 to 14."""
        parts = []
        for ix in range(-7, 7):
            for iz in range(-7, 7):
                x0, x1 = ix * 2.0, (ix + 1) * 2.0
                z0, z1 = iz * 2.0, (iz + 1) * 2.0
                v = np.array([[x0, 0, z0], [x1, 0, z0], [x1, 0, z1], [x0, 0, z1]], dtype=F32)
                # checker alternates very subtly; tiny bevel border via darker edges
                shade = 0.90 if (ix + iz) % 2 == 0 else 0.875
                col = np.array([0.94, 0.89, 0.82], dtype=F32) * shade
                n = np.array([[0, 1, 0]] * 4, dtype=F32)
                parts.append((v, n, np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32), col))
        return parts

    def set_camera(self, eye, target, roll=0.0, focal=None):
        if focal is not None and abs(focal - self.focal) > 1e-4:
            self.focal = focal
            self.fx = self.W * focal / 36.0
            self.fy = self.H * focal / 20.25
        self.view = look_at(eye, target, roll)
        self.eye = np.asarray(eye, dtype=F32)

    def _project(self, V):
        """V: (N,3) world -> (N,3) screen coords (x,y,z_view)"""
        P = (V @ self.view[:3, :3].T) + self.view[:3, 3]
        z = -P[:, 2]
        zc = np.maximum(z, 0.05)
        sx = self.W * 0.5 + self.fx * (P[:, 0] / zc)
        sy = self.H * 0.5 - self.fy * (P[:, 1] / zc)
        return np.stack([sx, sy, z], axis=1), z

    def _shade(self, V, N, mat):
        """Per-vertex lighting -> (V,3) linear-ish RGB"""
        key = np.maximum(N @ self.key_dir, 0.0)[:, None]
        fill = np.maximum(N @ self.fill_dir, 0.0)[:, None]
        rim = np.maximum(N @ self.rim_dir, 0.0)[:, None]
        # hemisphere ambient (upward facing slightly warmer/brighter)
        hemi = (0.5 + 0.5 * N[:, 1:2]) * self.ambient[None, :] * 0.65 + self.ambient[None, :] * 0.35
        def norm_rows(a):
            return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-8)
        view_dir = norm_rows(self.eye[None, :] - V)
        hk = norm_rows(self.key_dir[None, :] + view_dir)
        hf = norm_rows(self.fill_dir[None, :] + view_dir)
        spec = (np.maximum(np.sum(N * hk, axis=1), 0.0) ** mat.shininess)[:, None] * mat.spec * self.key_col[None, :]
        spec += (np.maximum(np.sum(N * hf, axis=1), 0.0) ** (mat.shininess * 0.6))[:, None] * (mat.spec * 0.35) * self.fill_col[None, :]
        albedo = np.array(mat.color, dtype=F32)[None, :] if np.isscalar(mat.color[0]) else np.asarray(mat.color, dtype=F32)
        c = albedo * (hemi + key * self.key_col[None, :] * 0.85
                      + fill * self.fill_col[None, :] * 0.28
                      + (rim ** 2) * self.rim_col[None, :] * 0.45)
        c += spec
        c += np.array(mat.emissive, dtype=F32)[None, :]
        # subtle contact AO near floor
        ao = 0.78 + 0.22 * np.clip(V[:, 1:2] / 0.45, 0.0, 1.0)
        c *= ao
        return np.clip(c, 0.0, 1.6).astype(F32)


# --------------------------------------------------------------------------- #
# C-accelerated 2x2 MSAA rasterizer bridge
# --------------------------------------------------------------------------- #

import ctypes
import os
import shutil
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TARGET = os.path.join(_HERE, "..", "target")
os.makedirs(_TARGET, exist_ok=True)
_NAMES = ("libraster.so", "libraster.dll", "libraster.dylib")
_LIB_PATH = next((os.path.join(_TARGET, n) for n in _NAMES
                  if os.path.exists(os.path.join(_TARGET, n))), None)

if _LIB_PATH is None:
    # First run on a fresh machine: compile the rasterizer from src/raster.c.
    cc = next((c for c in ("gcc", "clang", "cc") if shutil.which(c)), None)
    if cc is None:
        raise OSError(
            "target/libraster.* is missing and no C compiler (gcc/clang/cc) "
            "was found on PATH. Install one (Windows: MSYS2/WinLibs gcc; "
            "macOS: xcode-select --install; Linux: apt install gcc), or "
            "compile manually: gcc -O3 -shared -fPIC -o target/libraster.so src/raster.c"
        )
    ext = ".dll" if os.name == "nt" else (".dylib" if sys.platform == "darwin" else ".so")
    _LIB_PATH = os.path.join(_TARGET, "libraster" + ext)
    subprocess.run([cc, "-O3", "-shared", "-fPIC", "-o", _LIB_PATH,
                    os.path.join(_HERE, "raster.c")], check=True)

_LIB = ctypes.CDLL(_LIB_PATH)
_LIB.raster_frame.argtypes = [
    ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
    ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
]
_LIB.raster_frame.restype = None


class Renderer:
    def __init__(self, width=1920, height=1080, focal=45.0, bpm=120.0,
                 bg_top=(0.20, 0.24, 0.36), bg_bot=(0.97, 0.88, 0.78),
                 key_dir=(-0.55, 0.78, 0.45), key_col=(1.0, 0.93, 0.82),
                 fill_dir=(0.7, 0.35, 0.55), fill_col=(0.62, 0.78, 1.0),
                 rim_dir=(0.15, 0.5, -0.9), rim_col=(1.0, 0.80, 0.58),
                 ambient=(0.34, 0.36, 0.44), ss=2):
        self.W, self.H = width, height
        self.focal = focal
        self.bpm = bpm
        self.ss = ss
        self.bg_top = np.array(bg_top, dtype=F32)
        self.bg_bot = np.array(bg_bot, dtype=F32)
        self.key_dir = self._norm(key_dir)
        self.key_col = np.array(key_col, dtype=F32)
        self.fill_dir = self._norm(fill_dir)
        self.fill_col = np.array(fill_col, dtype=F32)
        self.rim_dir = self._norm(rim_dir)
        self.rim_col = np.array(rim_col, dtype=F32)
        self.ambient = np.array(ambient, dtype=F32)
        self.fx = self.W * focal / 36.0
        self.fy = self.H * focal / 20.25
        self._bg = self._make_bg()
        self.floor_tiles = self._make_floor()
        self._tris = np.empty((20000, 19), dtype=F32)
        self._blobs = np.empty((256, 6), dtype=F32)
        self._out = np.empty((self.H, self.W, 3), dtype=np.uint8)
        self._vx = np.linspace(-1, 1, self.W, dtype=F32)[None, :]
        self._vy = np.linspace(-1, 1, self.H, dtype=F32)[:, None]
        self._vig = (1.0 - 0.18 * np.clip(self._vx * self._vx * 0.65 + self._vy * self._vy * 0.75, 0, 1.5))[:, :, None]

    @staticmethod
    def _norm(v):
        a = np.asarray(v, dtype=F32)
        return a / max(np.linalg.norm(a), 1e-8)

    def _make_bg(self):
        y = np.linspace(0, 1, self.H, dtype=F32)[:, None, None]
        t = y ** 0.85
        bg = self.bg_top[None, None, :] * (1 - t) + self.bg_bot[None, None, :] * t
        x = np.linspace(-1, 1, self.W, dtype=F32)[None, :, None]
        yy = np.linspace(-1, 1, self.H, dtype=F32)[:, None, None]
        glow = np.exp(-((x * 0.85) ** 2 + ((yy + 0.05) * 1.15) ** 2) * 2.4) * 0.10
        bg = np.clip(bg + glow, 0, 1)
        return np.ascontiguousarray(np.broadcast_to(bg, (self.H, self.W, 3)))

    def _make_floor(self):
        parts = []
        for ix in range(-7, 7):
            for iz in range(-7, 7):
                x0, x1 = ix * 2.0, (ix + 1) * 2.0
                z0, z1 = iz * 2.0, (iz + 1) * 2.0
                v = np.array([[x0, 0, z0], [x1, 0, z0], [x1, 0, z1], [x0, 0, z1]], dtype=F32)
                shade = 0.91 if (ix + iz) % 2 == 0 else 0.885
                col = np.array([0.95, 0.90, 0.83], dtype=F32) * shade
                n = np.array([[0, 1, 0]] * 4, dtype=F32)
                parts.append((v, n, np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32), col))
        return parts

    def set_camera(self, eye, target, roll=0.0, focal=None):
        if focal is not None and abs(focal - self.focal) > 1e-4:
            self.focal = focal
            self.fx = self.W * focal / 36.0
            self.fy = self.H * focal / 20.25
        self.view = look_at(eye, target, roll)
        self.eye = np.asarray(eye, dtype=F32)

    def _project(self, V):
        P = (V @ self.view[:3, :3].T) + self.view[:3, 3]
        z = -P[:, 2]
        zc = np.maximum(z, 0.05)
        sx = self.W * 0.5 + self.fx * (P[:, 0] / zc)
        sy = self.H * 0.5 - self.fy * (P[:, 1] / zc)
        return np.stack([sx, sy, z], axis=1)

    def _shade(self, V, N, mat):
        key = np.maximum(N @ self.key_dir, 0.0)[:, None]
        fill = np.maximum(N @ self.fill_dir, 0.0)[:, None]
        rim = np.maximum(N @ self.rim_dir, 0.0)[:, None]
        hemi = (0.5 + 0.5 * N[:, 1:2]) * self.ambient[None, :] * 0.65 + self.ambient[None, :] * 0.35
        def norm_rows(a):
            return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-8)
        view_dir = norm_rows(self.eye[None, :] - V)
        hk = norm_rows(self.key_dir[None, :] + view_dir)
        hf = norm_rows(self.fill_dir[None, :] + view_dir)
        spec = (np.maximum(np.sum(N * hk, axis=1), 0.0) ** mat.shininess)[:, None] * mat.spec * self.key_col[None, :]
        spec += (np.maximum(np.sum(N * hf, axis=1), 0.0) ** (mat.shininess * 0.6))[:, None] * (mat.spec * 0.35) * self.fill_col[None, :]
        albedo = np.array(mat.color, dtype=F32)[None, :] if np.isscalar(mat.color[0]) else np.asarray(mat.color, dtype=F32)
        c = albedo * (hemi + key * self.key_col[None, :] * 0.85
                      + fill * self.fill_col[None, :] * 0.28
                      + (rim ** 2) * self.rim_col[None, :] * 0.45)
        c += spec
        c += np.array(mat.emissive, dtype=F32)[None, :]
        ao = 0.78 + 0.22 * np.clip(V[:, 1:2] / 0.45, 0.0, 1.0)
        c *= ao
        return np.clip(c, 0.0, 1.6).astype(F32)

    def _push_mesh(self, mesh, PM, mat, ntri, opaque_first=True):
        PNM = np.linalg.inv(PM[:3, :3]).T
        if mesh.flat:
            lv, ln, F = mesh.as_corners()
        else:
            lv, ln, F = mesh.verts, mesh.normals, mesh.faces
        V = lv @ PM[:3, :3].T + PM[:3, 3]
        N = ln @ PNM
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-8)
        S = self._project(V)
        C = self._shade(V, N, mat)
        if not mat.double_sided:
            a, b, c = F[:, 0], F[:, 1], F[:, 2]
            area = (S[b, 0] - S[a, 0]) * (S[c, 1] - S[a, 1]) - (S[c, 0] - S[a, 0]) * (S[b, 1] - S[a, 1])
            F = F[area < 0]
        if len(F) == 0:
            return ntri
        n = len(F)
        if ntri + n > len(self._tris):
            grow = np.empty((ntri + n + 4000, 19), dtype=F32)
            grow[:ntri] = self._tris[:ntri]
            self._tris = grow
        t = self._tris[ntri:ntri + n]
        i0, i1, i2 = F[:, 0], F[:, 1], F[:, 2]
        t[:, 0:3] = S[i0]
        t[:, 3:6] = S[i1]
        t[:, 6:9] = S[i2]
        t[:, 9:12] = C[i0]
        t[:, 12:15] = C[i1]
        t[:, 15:18] = C[i2]
        t[:, 18] = mat.alpha
        return ntri + n

    def render(self, instances, eye, target, roll=0.0, focal=45.0,
               grade=True, motion_blur=0.0, flash=0.0, vignette=True,
               bloom=True, bg_override=None):
        self.set_camera(eye, target, roll, focal)
        ntri = 0
        nblob = 0

        # Floor tiles
        for v, n, f, col in self.floor_tiles:
            P = (v @ self.view[:3, :3].T) + self.view[:3, 3]
            if float(np.max(-P[:, 2])) < 0.15 or float(np.min(-P[:, 2])) > 42.0:
                continue
            S = self._project(v)
            if S[:, 2].min() < 0.15:
                continue
            cols = np.broadcast_to(col[None, :], (4, 3)).astype(F32)
            cols = self._shade(v, n, Material(color=tuple(col), spec=0.06, shininess=10))
            haze = np.clip((S[:, 2] - 5.0) / 24.0, 0, 0.75)[:, None]
            cols = cols * (1 - haze) + self.bg_bot[None, :] * haze
            t = self._tris[ntri:ntri + len(f)]
            for k, tri in enumerate(f):
                t[k, 0:3] = S[tri[0]]
                t[k, 3:6] = S[tri[1]]
                t[k, 6:9] = S[tri[2]]
                t[k, 9:12] = cols[tri[0]]
                t[k, 12:15] = cols[tri[1]]
                t[k, 15:18] = cols[tri[2]]
                t[k, 18] = 1.0
            ntri += len(f)

        # Soft contact shadows
        for inst in instances:
            if inst.shadow <= 0:
                continue
            pos = np.asarray(inst.pos, dtype=F32)
            rad = inst.shadow
            h = max(0.0, float(pos[1]) - inst.shadow_height)
            lx, ly, lz = self.key_dir
            sx = pos[0] - lx / max(ly, 0.2) * h
            sz = pos[2] - lz / max(ly, 0.2) * h
            sp = self._project(np.array([[sx, 0.004, sz]], dtype=F32))
            if sp[0, 2] < 0.15 or nblob >= len(self._blobs):
                continue
            spread = 1.0 + h * 0.35
            r_px = self.fx * rad * spread / max(sp[0, 2], 0.3)
            c_px = max(self.fx * rad * spread * 0.55 / max(sp[0, 2], 0.3), 3.0)
            alpha = 0.30 * math.exp(-h * 0.35)
            self._blobs[nblob] = (sp[0, 0], sp[0, 1], r_px, c_px, alpha, 0.0)
            nblob += 1

        # Opaque meshes, then translucent meshes
        transl = []
        for inst in instances:
            M = compose(inst.pos, inst.rot, inst.scale)
            for part in inst.parts:
                if not part.visible:
                    continue
                PM = mat_mul(M, compose(part.pos, part.rot, part.scale))
                if part.mat.alpha < 0.99:
                    transl.append((part.mesh, PM, part.mat))
                else:
                    ntri = self._push_mesh(part.mesh, PM, part.mat, ntri)
        for mesh, PM, mat in transl:
            ntri = self._push_mesh(mesh, PM, mat, ntri)

        bg = self._bg if bg_override is None else np.ascontiguousarray(bg_override, dtype=F32)
        _LIB.raster_frame(
            self.W, self.H, self.ss,
            bg.ctypes.data, self._blobs.ctypes.data, nblob,
            self._tris.ctypes.data, ntri, self._out.ctypes.data,
        )
        out = self._out.astype(F32) / 255.0

        if grade:
            out = out * out * (3 - 2 * out) * 0.30 + out * 0.70
            out[..., 0] *= 1.02
            out[..., 2] *= 0.985
            if bloom:
                bright = np.clip((out.max(axis=2) - 0.84) / 0.24, 0, 1)
                if bright.max() > 0.05:
                    bm = bright[:, :, None] * out
                    small = Image.fromarray((np.clip(bm, 0, 1) * 255).astype(np.uint8)).resize((self.W // 4, self.H // 4))
                    blur = small.filter(ImageFilter.GaussianBlur(6)).resize((self.W, self.H), Image.BILINEAR)
                    out = np.clip(out + np.asarray(blur, dtype=F32) / 255.0 * 0.32, 0, 1)
            if vignette:
                out *= self._vig
            if motion_blur > 0.01:
                k = min(21, max(3, int(motion_blur * 19)) | 1)
                acc = np.zeros_like(out)
                for d in range(-(k // 2), k // 2 + 1):
                    acc += np.roll(out, d, axis=1)
                w = min(0.75, motion_blur)
                out = out * (1 - w) + (acc / k) * w
            if flash > 0.005:
                out = out * (1 - flash) + flash
        return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
