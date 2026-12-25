"""Bake vanilla Minecraft JSON block models for the exact palette states of Qionghua36.

Reads the local 1.21.4 client jar (read-only). Produces, for each palette state, a list of
textured quads in block-local coordinates (0..1, y up, z south) with cull-direction metadata.
"""
from __future__ import annotations
import json, math, zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

JAR = Path(r"E:\.minecraft\versions\1.21.4-Fabric\1.21.4-Fabric.jar")
DIRS = {
    "down": (0, -1, 0), "up": (0, 1, 0),
    "north": (0, 0, -1), "south": (0, 0, 1),
    "west": (-1, 0, 0), "east": (1, 0, 0),
}
DIR_INDEX = {"down": 0, "up": 1, "north": 2, "south": 3, "west": 4, "east": 5}
# Neighbor offset in array axis order (y, z, x) for each cull direction
CULL_OFF_YZX = {d: (v[1], v[2], v[0]) for d, v in DIRS.items()}


@dataclass
class Quad:
    v: list                 # 4 vertices (x,y,z) in blocks, order [TL,TR,BR,BL] or reversed to be CCW
    uv: list                # 4 (u,v) sprite UV in 0..1, same order as v
    normal: tuple           # outward normal in block space (x, y, z)
    cull: Optional[tuple]   # neighbor offset (dy, dz, dx) in array axes, or None
    tex: Optional[str]      # texture resource id, None only for water
    tint: int               # tintindex (-1 = untinted)
    face: str               # original face direction
    shade: float = 1.0      # face brightness factor baked into vertex colour
    emit_hint: Optional[str] = None   # for water: face direction


def _rot_x(p, deg):
    """Rotate about +X: +Y -> +Z for +90 degrees."""
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    x, y, z = p
    return (x, y * c - z * s, y * s + z * c)


def _rot_y(p, deg):
    """Minecraft y-rotation: +90 maps east (+X) -> south (+Z)."""
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    x, y, z = p
    return (x * c - z * s, y, x * s + z * c)


def _rot_z(p, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    x, y, z = p
    return (x * c - y * s, x * s + y * c, z)


def _rot_axis(p, axis, deg):
    return {"x": _rot_x, "y": _rot_y, "z": _rot_z}[axis](p, deg)


def rotate_vec(v, deg_x=0, deg_y=0):
    x, y, z = v
    if deg_x:
        x, y, z = _rot_x((x, y, z), deg_x)
    if deg_y:
        x, y, z = _rot_y((x, y, z), deg_y)
    return (x, y, z)


def shade_for_normal(n):
    """Minecraft-like fixed directional shading (unlit material bakes this into vertex colours)."""
    nx, ny, nz = n
    # use dominant axis
    ax = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
    if ax == 1:
        return 1.0 if ny > 0 else 0.55
    if ax == 2:
        return 0.86 if abs(nz) > 0 else 0.86
    return 0.74


def _default_uv(face, frm, to):
    x1, y1, z1 = frm; x2, y2, z2 = to
    if face == "down":  return [x1, 16 - z2, x2, 16 - z1]
    if face == "up":    return [x1, z1, x2, z2]
    if face == "north": return [16 - x2, 16 - y2, 16 - x1, 16 - y1]
    if face == "south": return [x1, 16 - y2, x2, 16 - y1]
    if face == "west":  return [z1, 16 - y2, z2, 16 - y1]
    if face == "east":  return [16 - z2, 16 - y2, 16 - z1, 16 - y1]
    raise KeyError(face)


def _face_corners(face, frm, to):
    """Return 3D positions (model units) for TL, TR, BL, BR of the default UV layout."""
    x1, y1, z1 = frm; x2, y2, z2 = to
    if face == "up":    return (x1, y2, z1), (x2, y2, z1), (x1, y2, z2), (x2, y2, z2)
    if face == "down":  return (x1, y1, z2), (x2, y1, z2), (x1, y1, z1), (x2, y1, z1)
    if face == "north": return (x2, y2, z1), (x1, y2, z1), (x2, y1, z1), (x1, y1, z1)
    if face == "south": return (x1, y2, z2), (x2, y2, z2), (x1, y1, z2), (x2, y1, z2)
    if face == "west":  return (x1, y2, z1), (x1, y2, z2), (x1, y1, z1), (x1, y1, z2)
    if face == "east":  return (x2, y2, z2), (x2, y2, z1), (x2, y1, z2), (x2, y1, z1)
    raise KeyError(face)


def _rotate_uv_clockwise(uv, rotation):
    u, v = uv
    for _ in range((rotation // 90) % 4):
        u, v = 1.0 - v, u
    return (u, v)


class ModelBaker:
    def __init__(self, jar_path=JAR):
        self.jar = zipfile.ZipFile(jar_path)
        self.names = set(self.jar.namelist())
        self._json_cache = {}
        self.missing = set()

    def _json(self, path):
        if path not in self._json_cache:
            if path not in self.names:
                self._json_cache[path] = None
            else:
                self._json_cache[path] = json.loads(self.jar.read(path).decode("utf-8"))
        return self._json_cache[path]

    @staticmethod
    def _split_rl(rl):
        if ":" in rl:
            ns, p = rl.split(":", 1)
        else:
            ns, p = "minecraft", rl
        return ns, p

    def blockstate(self, block):
        ns, p = self._split_rl(block)
        return self._json(f"assets/{ns}/blockstates/{p}.json")

    def model(self, modelid):
        ns, p = self._split_rl(modelid)
        return self._json(f"assets/{ns}/models/{p}.json")

    def _resolve_variant(self, block, props):
        bs = self.blockstate(block)
        if bs is None:
            raise KeyError(f"no blockstate for {block}")
        variants = None
        if "variants" in bs:
            best = None; best_n = -1
            for key, val in bs["variants"].items():
                cond = {}
                if key:
                    for part in key.split(","):
                        k, v = part.split("=", 1)
                        cond[k] = v
                if all(props.get(k) == v for k, v in cond.items()):
                    if len(cond) > best_n:
                        best, best_n = val, len(cond)
            if best is None:
                raise KeyError(f"no variant match {block} {props}")
            variants = best if isinstance(best, list) else [best]
            variants = [variants[0]]
        elif "multipart" in bs:
            variants = []
            for part in bs["multipart"]:
                when = part.get("when")
                ok = True
                if when is not None:
                    conds = when if isinstance(when, list) else [when]
                    def one(c):
                        for k, v in c.items():
                            if props.get(k) not in v.split("|"):
                                return False
                        return True
                    ok = any(one(c) for c in conds)
                if not ok:
                    continue
                ap = part["apply"]
                if isinstance(ap, list):
                    ap = ap[0]
                variants.append(ap)
        else:
            raise KeyError(f"unsupported blockstate {block}")
        return variants

    def _flatten_model(self, modelid):
        """Return (elements, textures) after resolving parent chain."""
        chain = []
        cur = modelid
        seen = set()
        while cur:
            if cur in seen:
                raise ValueError("model parent cycle " + cur)
            seen.add(cur)
            m = self.model(cur)
            if m is None:
                raise KeyError(f"missing model {cur}")
            chain.append(m)
            cur = m.get("parent")
        textures = {}
        for m in reversed(chain):
            textures.update(m.get("textures", {}))
        elements = None
        for m in chain:
            if "elements" in m:
                elements = m["elements"]
                break
        return elements or [], textures

    def _resolve_tex(self, ref, textures):
        seen = 0
        while isinstance(ref, str) and ref.startswith("#"):
            ref = textures.get(ref[1:])
            seen += 1
            if ref is None or seen > 20:
                raise KeyError(f"unresolved texture var {ref}")
        if not ref:
            raise KeyError("empty texture")
        ns, p = self._split_rl(ref)
        return f"{ns}:{p}"

    def bake_state(self, state, tint=None):
        """state: palette entry string like 'oak_stairs[facing=south,...]'; returns list[Quad]."""
        block, _, rest = state.partition("[")
        props = {}
        if rest:
            for part in rest[:-1].split(","):
                k, v = part.split("=", 1)
                props[k] = v
        if block == "water":
            return self._bake_water()
        variants = self._resolve_variant(block, props)
        quads = []
        for var in variants:
            modelid = var["model"]
            rx = var.get("x", 0); ry = var.get("y", 0)
            elements, textures = self._flatten_model(modelid)
            for el in elements:
                frm = el["from"]; to = el["to"]
                erot = el.get("rotation")
                for face, fdef in el.get("faces", {}).items():
                    if not isinstance(fdef, dict):
                        continue
                    tex = self._resolve_tex(fdef.get("texture"), textures)
                    uv = fdef.get("uv") or _default_uv(face, frm, to)
                    u1, v1, u2, v2 = [c / 16.0 for c in uv]
                    tl, tr, bl, br = _face_corners(face, frm, to)
                    corners = [tl, tr, bl, br]
                    uvs = [(u1, v1), (u2, v1), (u1, v2), (u2, v2)]
                    normal = DIRS[face]
                    cull = fdef.get("cullface")
                    cull_vec = DIRS[cull] if cull else None
                    # element rotation (around its origin)
                    if erot:
                        o = tuple(erot.get("origin", [8, 8, 8])); ax = erot["axis"]; ang = erot["angle"]
                        def elem_rot(p):
                            rel = (p[0] - o[0], p[1] - o[1], p[2] - o[2])
                            rel = _rot_axis(rel, ax, ang)
                            return (rel[0] + o[0], rel[1] + o[1], rel[2] + o[2])
                        corners = [elem_rot(c) for c in corners]
                        normal = _rot_axis(normal, ax, ang)
                        if cull_vec:
                            cull_vec = _rot_axis(cull_vec, ax, ang)
                    # variant rotation around block centre (8,8,8); apply X then Y
                    def var_rot(p):
                        rel = (p[0] - 8, p[1] - 8, p[2] - 8)
                        rel = rotate_vec(rel, rx, ry)
                        return (rel[0] + 8, rel[1] + 8, rel[2] + 8)
                    if rx or ry:
                        corners = [var_rot(c) for c in corners]
                        normal = rotate_vec(normal, rx, ry)
                        if cull_vec:
                            cull_vec = rotate_vec(cull_vec, rx, ry)
                    # sprite UV rotation (face rotation property)
                    frot = fdef.get("rotation", 0)
                    if frot:
                        uvs = [_rotate_uv_clockwise(uv, frot) for uv in uvs]
                    # to block coordinates 0..1 (already y up; z south)
                    P = [(p[0] / 16.0, p[1] / 16.0, p[2] / 16.0) for p in corners]
                    n = tuple(float(x) for x in normal)
                    tl_p, tr_p, bl_p, br_p = P
                    U = [uvs[0], uvs[1], uvs[3], uvs[2]]  # TL,TR,BR,BL
                    V = [tl_p, tr_p, br_p, bl_p]
                    # ensure CCW viewed from outside
                    e1 = tuple(V[1][i] - V[0][i] for i in range(3))
                    e2 = tuple(V[3][i] - V[0][i] for i in range(3))
                    cx = e1[1] * e2[2] - e1[2] * e2[1]
                    cy = e1[2] * e2[0] - e1[0] * e2[2]
                    cz = e1[0] * e2[1] - e1[1] * e2[0]
                    if cx * n[0] + cy * n[1] + cz * n[2] < 0:
                        V = [V[0], V[3], V[2], V[1]]
                        U = [U[0], U[3], U[2], U[1]]
                    cull_off = None
                    if cull_vec is not None:
                        cv = tuple(int(round(x)) for x in cull_vec)
                        cull_off = (cv[1], cv[2], cv[0])  # array (y,z,x)
                    ti = fdef.get("tintindex", -1)
                    if ti is None:
                        ti = -1
                        ti = -1
                    quads.append(Quad(v=V, uv=U, normal=n, cull=cull_off, tex=tex, tint=ti, face=face,
                                      shade=shade_for_normal(n), emit_hint=None))
        # dedupe identical overlapping quads from multipart? keep as vanilla does
        return quads

    def _bake_water(self):
        # Full source-block water. Top is lowered slightly to 0.875 like vanilla fluid rendering.
        quads = []
        h = 0.875
        faces = {
            "up":    [(0, h, 1), (1, h, 1), (0, h, 0), (1, h, 0)],
            "down":  [(0, 0, 0), (1, 0, 0), (0, 0, 1), (1, 0, 1)],
            "north": [(1, h, 0), (0, h, 0), (1, 0, 0), (0, 0, 0)],
            "south": [(0, h, 1), (1, h, 1), (0, 0, 1), (1, 0, 1)],
            "west":  [(0, h, 0), (0, h, 1), (0, 0, 0), (0, 0, 1)],
            "east":  [(1, h, 1), (1, h, 0), (1, 0, 1), (1, 0, 0)],
        }
        for face, corners in faces.items():
            tl, tr, bl, br = [tuple(float(c) for c in p) for p in corners]
            tl = [tl[0], h if tl[1] else 0.0, tl[2]]
            V = [(tl[0], tl[1], tl[2])]
            P = [tuple(float(c) for c in p) for p in corners]
            P[0] = (P[0][0], h, P[0][2]); P[1] = (P[1][0], h, P[1][2])
            P[2] = (P[2][0], 0.0, P[2][2]); P[3] = (P[3][0], 0.0, P[3][2])
            V = [P[0], P[1], P[3], P[2]]
            U = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
            n = tuple(float(x) for x in DIRS[face])
            e1 = tuple(V[1][i] - V[0][i] for i in range(3)); e2 = tuple(V[3][i] - V[0][i] for i in range(3))
            cross = (e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0])
            if sum(cross[i]*n[i] for i in range(3)) < 0:
                V = [V[0], V[3], V[2], V[1]]; U = [U[0], U[3], U[2], U[1]]
            quads.append(Quad(v=V, uv=U, normal=n, cull=CULL_OFF_YZX[face], tex=None, tint=-1, face=face,
                              shade=1.0 if face == "up" else 0.86, emit_hint=face))
        return quads

    def read_texture_png(self, tex_id):
        ns, p = self._split_rl(tex_id)
        path = f"assets/{ns}/textures/{p}.png"
        if path not in self.names:
            return None
        return self.jar.read(path)


def parse_state(state):
    block, _, rest = state.partition("[")
    props = {}
    if rest:
        for part in rest[:-1].split(","):
            k, v = part.split("=", 1)
            props[k] = v
    return block, props
