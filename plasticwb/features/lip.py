# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Lip and groove along the parting edge of two half shells."""

import FreeCAD as App
import Part

from .. import geom
from .base import PlasticFeature, val

V = App.Vector

_COMMON = [
    dict(name="Reference", kind="enum", options=["Outer", "Inner"], default="Outer",
         label="Reference edge", section="Reference"),
    dict(name="WallThickness", kind="length", default=2.0, min=0.4, max=6.0, step=0.1,
         label="Wall thickness", section="Reference",
         tip="Reference wall thickness used for automatic proportions"),
    dict(name="Offset", kind="length", default=1.0, min=0.0, max=6.0, step=0.05,
         label="Offset", section="Dimensions", tip="Distance of the lip from the reference edge"),
    dict(name="Width", kind="length", default=1.0, min=0.3, max=6.0, step=0.05,
         label="Width", section="Dimensions"),
    dict(name="Height", kind="length", default=1.5, min=0.3, max=10.0, step=0.1,
         label="Height", section="Dimensions"),
]


def _grow(face, d):
    """Offset a planar face by *d* (> 0 grows, < 0 shrinks) whatever its orientation."""
    if abs(d) < 1e-6:
        return face
    # join=2 (intersection) keeps sharp corners sharp: with the default arc join an outward
    # offset rounds them and leaves small posts of material in the corners of the wall
    def off(v):
        try:
            return face.makeOffset2D(v, 2)
        except Exception:
            return face.makeOffset2D(v)
    out = off(d)
    if (out.Area > face.Area) != (d > 0):
        out = off(-d)
    return out


class _LipBase(PlasticFeature):
    USES_SUPPORT = True
    ACTIONS = ["auto", "support"]

    def defaults(self, obj, rule, wall):
        return {"WallThickness": wall, "Offset": round(wall / 2.0, 2), "Width": round(wall / 2.0, 2),
                "Height": round(max(1.0, 0.75 * wall), 2)}

    def measured_wall(self, obj):
        try:
            face = self.support_face(obj)
            inner = [w for w in face.Wires if not w.isSame(face.OuterWire)]
            if inner:
                perim = face.OuterWire.Length + max(w.Length for w in inner)
                return round(2.0 * face.Area / perim, 2)
        except Exception:
            pass
        return None

    def ring(self, obj, face, near, far):
        """Planar ring between the offsets *near* and *far* measured from the reference edge."""
        try:
            if obj.Reference == "Inner":
                inner = [w for w in face.Wires if not w.isSame(face.OuterWire)]
                if not inner:
                    raise RuntimeError("the reference face has no inner edge")
                disc = Part.Face(max(inner, key=lambda w: w.Length))
                big = _grow(disc, far)
                small = _grow(disc, near)
            else:
                disc = Part.Face(face.OuterWire)
                big = _grow(disc, -near)
                small = _grow(disc, -far)
        except RuntimeError:
            raise
        except Exception:
            raise RuntimeError("offset + width is larger than the part")
        ring = big.cut(small)
        if not ring.Faces:
            raise RuntimeError("the lip profile is empty: check offset and width")
        return ring

    def normal(self, face):
        u, v = face.Surface.parameter(face.Vertexes[0].Point)
        return face.normalAt(u, v)

    def _section(self, obj, groove):
        w, a, lw, h = val(obj, "WallThickness"), val(obj, "Offset"), val(obj, "Width"), val(obj, "Height")
        c = val(obj, "Clearance") if groove else 0.0
        if obj.Reference == "Inner":
            x0 = w - a - lw
        else:
            x0 = a
        return w, x0, lw, h, c

    def diagram(self, obj):
        groove = not self.ADDITIVE
        w, x0, lw, h, c = self._section(obj, groove)
        body = max(3.0, h * 2.2)
        if groove:
            shapes = [dict(role="wall", pts=[[0, -body], [w, -body], [w, 0], [0, 0]]),
                      dict(role="void", pts=[[x0 - c, 0], [x0 + lw + c, 0], [x0 + lw + c, -h - c], [x0 - c, -h - c]]),
                      dict(role="ghost", pts=[[x0, 0.3], [x0 + lw, 0.3], [x0 + lw, -h + 0.3], [x0, -h + 0.3]])]
            dims = [dict(a=[x0 - c, -h - c], b=[x0 + lw + c, -h - c], text="%.2f" % (lw + 2 * c), off=-1)]
        else:
            shapes = [dict(role="wall", pts=[[0, -body], [w, -body], [w, 0], [0, 0]]),
                      dict(role="part", pts=[[x0, 0], [x0 + lw, 0], [x0 + lw, h], [x0, h]])]
            dims = [dict(a=[x0, h], b=[x0 + lw, h], text="%.2f" % lw, off=1),
                    dict(a=[w, 0], b=[w, h], text="%.1f" % h, off=0)]
        return dict(shapes=shapes, dims=dims)


class Lip(_LipBase):
    TYPE = "PlasticLip"
    TITLE = "Lip"
    ICON = "Plastic_Lip"
    ADDITIVE = True
    PARAMS = _COMMON + [
        dict(name="Chamfer", kind="length", default=0.2, min=0.0, max=2.0, step=0.05,
             label="Chamfer", section="Dimensions", tip="Lead-in chamfer on the lip top"),
        dict(name="KeepInsideWall", kind="bool", default=True, label="Keep inside wall", section="Dimensions",
             tip="Trim the lip so it never overhangs the rim face"),
    ]

    def defaults(self, obj, rule, wall):
        d = super().defaults(obj, rule, wall)
        d["Chamfer"] = round(min(0.3, wall / 2.0 * 0.25), 2)
        return d

    def build(self, obj, base):
        face = self.support_face(obj)
        n = self.normal(face)
        a, w, h = val(obj, "Offset"), val(obj, "Width"), val(obj, "Height")
        ring = self.ring(obj, face, a, a + w)
        if obj.KeepInsideWall:
            ring = ring.common(face)
            if not ring.Faces:
                raise RuntimeError("the lip falls outside the rim face: reduce the offset")
        solid = ring.extrude(n * h)
        c = min(val(obj, "Chamfer"), w * 0.45, h * 0.9)
        if c > 0.01:
            top = face.Vertexes[0].Point.dot(n) + h
            edges = [e for e in solid.Edges
                     if all(abs(vx.Point.dot(n) - top) < 1e-6 for vx in e.Vertexes)
                     and abs(e.CenterOfMass.dot(n) - top) < 1e-6]
            try:
                ch = solid.makeChamfer(c, edges)
                if ch.isValid() and ch.Solids:
                    solid = ch
            except Exception:
                pass
        return solid

    def info(self, obj):
        w, x0, lw, h, _ = self._section(obj, False)
        return [dict(label="Outer wall left", value="%.2f mm" % x0, status="ok" if x0 >= 0.4 or x0 < 1e-6 else "warn"),
                dict(label="Inner wall left", value="%.2f mm" % (w - x0 - lw),
                     status="ok" if (w - x0 - lw) > -1e-6 else "warn")]


class Groove(_LipBase):
    TYPE = "PlasticGroove"
    TITLE = "Groove"
    ICON = "Plastic_Groove"
    ADDITIVE = False
    PARAMS = _COMMON + [
        dict(name="Clearance", kind="length", default=0.1, min=0.0, max=1.0, step=0.05,
             label="Clearance", section="Dimensions", tip="Clearance between mating parts"),
    ]

    def defaults(self, obj, rule, wall):
        d = super().defaults(obj, rule, wall)
        d["Clearance"] = rule.clearance
        return d

    def build(self, obj, base):
        face = self.support_face(obj)
        n = self.normal(face)
        a, w, h, c = val(obj, "Offset"), val(obj, "Width"), val(obj, "Height"), val(obj, "Clearance")
        near, far = a - c, a + w + c
        wall = self.measured_wall(obj) or val(obj, "WallThickness")
        # when the groove reaches an edge of the rim, cut well past it so no sliver is left
        if near <= 0.02:
            near = -1.0
        if far >= wall - 0.02:
            far += 1.0
        ring = self.ring(obj, face, near, far)
        ring.translate(n * 0.01)
        return ring.extrude(n * -(h + c + 0.01))

    def info(self, obj):
        w, x0, lw, h, c = self._section(obj, True)
        outer, inner = x0 - c, w - x0 - lw - c
        return [dict(label="Groove width", value="%.2f mm" % (lw + 2 * c), status="none"),
                dict(label="Groove depth", value="%.2f mm" % (h + c), status="none"),
                dict(label="Outer wall left", value="%.2f mm" % max(0, outer),
                     status="ok" if outer >= 0.6 or outer <= 1e-6 else "warn"),
                dict(label="Inner wall left", value="%.2f mm" % max(0, inner),
                     status="ok" if inner >= 0.6 or inner <= 1e-6 else "warn")]
