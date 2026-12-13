# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Rib network: ribs / webs from a sketch or a generated pattern, extended to the walls."""

import math

import FreeCAD as App
import Part

from .. import geom
from .base import PlasticFeature, val

V = App.Vector


class RibNetwork(PlasticFeature):
    TYPE = "PlasticRib"
    TITLE = "Rib network"
    ICON = "Plastic_Rib"
    ADDITIVE = True
    USES_PROFILE = True
    USES_SUPPORT = True
    USES_POSITIONS = True
    ACTIONS = ["auto", "support"]
    PARAMS = [
        dict(name="Pattern", when=lambda o: o.Profile is None, kind="enum", options=["Lines", "Grid", "Radial"], default="Grid",
             label="Pattern", section="Pattern"),
        dict(name="SpacingX", when=lambda o: o.Profile is None and o.Pattern != "Radial", kind="length", default=10.0, min=1.0, max=100.0, step=0.5,
             label="Spacing X", section="Pattern"),
        dict(name="SpacingY", when=lambda o: o.Profile is None and o.Pattern == "Grid", kind="length", default=10.0, min=1.0, max=100.0, step=0.5,
             label="Spacing Y", section="Pattern"),
        dict(name="Spokes", when=lambda o: o.Profile is None and o.Pattern == "Radial", kind="int", default=6, min=2, max=24, step=1, label="Spokes", section="Pattern"),
        dict(name="Angle", when=lambda o: o.Profile is None, kind="angle", default=0.0, min=0.0, max=180.0, step=5.0,
             label="Angle", section="Pattern"),
        dict(name="Height", when=lambda o: o.Profile is None, kind="length", default=5.0, min=0.5, max=60.0, step=0.5,
             label="Height", section="Pattern", tip="Rib height above the picked face (pattern modes)"),
        dict(name="WallThickness", kind="length", default=2.0, min=0.4, max=6.0, step=0.1,
             label="Wall thickness", section="Rib",
             tip="Reference wall thickness used for automatic proportions"),
        dict(name="Thickness", kind="length", default=1.1, min=0.3, max=6.0, step=0.05,
             label="Thickness", section="Rib", tip="Thickness at the wall (root)"),
        dict(name="DraftAngle", kind="angle", default=1.0, min=0.0, max=5.0, step=0.25,
             label="Draft angle", section="Rib"),
        dict(name="ExtendToWalls", when=lambda o: o.Profile is not None, kind="bool", default=True, label="Extend to walls", section="Rib",
             tip="Extend the free ends of the ribs until they meet the walls"),
        dict(name="Reversed", when=lambda o: o.Profile is not None, kind="bool", default=False, label="Reversed", section="Rib"),
    ]

    def defaults(self, obj, rule, wall):
        return {"WallThickness": wall, "DraftAngle": rule.draft,
                "Thickness": round(max(0.4, rule.rib_ratio * wall), 2)}

    def sketch_mode(self, obj):
        return obj.Profile is not None

    # -- inputs ----------------------------------------------------------------------------
    def layout(self, obj, base):
        """Return (edges, direction_towards_wall, nominal_height or None, touch_face or None)."""
        if self.sketch_mode(obj):
            sk = obj.Profile
            n = sk.Placement.Rotation.multVec(V(0, 0, 1))
            d = n if obj.Reversed else n * -1
            edges = list(sk.Shape.Edges)
            if not edges:
                raise RuntimeError("the sketch has no geometry")
            return edges, d, None, None
        face = self.support_face(obj)
        centre = V(obj.Positions[0]) if obj.Positions else face.CenterOfMass
        u, v = face.Surface.parameter(centre)
        n = face.normalAt(u, v)
        centre = face.Surface.value(u, v)
        h = val(obj, "Height")
        pl = geom.frame(centre + n * h, n, val(obj, "Angle"))
        reach = base.BoundBox.DiagonalLength
        lines = []
        if obj.Pattern == "Radial":
            k = max(2, int(obj.Spokes))
            for i in range(k):
                a = 2 * math.pi * i / k
                lines.append((V(0, 0, 0), V(math.cos(a) * reach, math.sin(a) * reach, 0)))
        else:
            sx, sy = val(obj, "SpacingX"), val(obj, "SpacingY")
            nx = min(200, int(reach / sx) + 1)
            for i in range(-nx, nx + 1):
                lines.append((V(i * sx, -reach, 0), V(i * sx, reach, 0)))
            if obj.Pattern == "Grid":
                ny = min(200, int(reach / sy) + 1)
                for j in range(-ny, ny + 1):
                    lines.append((V(-reach, j * sy, 0), V(reach, j * sy, 0)))
        # keep only the lines that pass over the base
        bb = base.BoundBox
        bb.enlarge(h + 1.0)
        edges = []
        for a, b in lines:
            e = Part.makeLine(pl.multVec(a), pl.multVec(b))
            if e.BoundBox.intersect(bb):
                edges.append(e)
        return edges, n * -1, h, face

    # -- geometry --------------------------------------------------------------------------
    def build(self, obj, base):
        edges, d, h_nom, touch = self.layout(obj, base)
        diag = base.BoundBox.DiagonalLength + 1.0
        t_root = val(obj, "Thickness")
        tan = math.tan(geom.deg(val(obj, "DraftAngle")))

        samples = []
        for e in edges:
            f, l = e.FirstParameter, e.LastParameter
            for k in (0.1, 0.3, 0.5, 0.7, 0.9):
                samples.append(e.valueAt(f + (l - f) * k))
        if h_nom is None:
            depths = [x for x in (geom.probe(base, p, d, diag) for p in samples[2::5]) if x]
            if not depths:
                raise RuntimeError("no wall found under the sketch (try 'Reversed')")
            height = max(depths)
            length = diag
        else:
            height = h_nom
            length = h_nom + 1.0
        t_top = max(0.3 * t_root, t_root - 2.0 * height * tan)
        self._height, self._t_top = height, t_top
        t_end = t_top + 2.0 * length * tan

        # count how many edges share each end point to find the free ends
        def key(p):
            return (round(p.x, 4), round(p.y, 4), round(p.z, 4))
        usage = {}
        for e in edges:
            for vx in (e.Vertexes[0], e.Vertexes[-1]):
                usage[key(vx.Point)] = usage.get(key(vx.Point), 0) + 1

        extend = diag if (obj.ExtendToWalls and h_nom is None) else 0.0
        solids = []
        for e in edges:
            if e.Curve.TypeId == "Part::GeomLine":
                a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
                u = (b - a)
                u.normalize()
                s = d.cross(u)
                ea = extend if usage[key(a)] == 1 else t_end / 2.0
                eb = extend if usage[key(b)] == 1 else t_end / 2.0
                a2, b2 = a - u * ea, b + u * eb
                sec = [a2 + s * (t_top / 2), a2 + d * length + s * (t_end / 2),
                       a2 + d * length - s * (t_end / 2), a2 - s * (t_top / 2)]
                solids.append(geom.prism(sec, b2 - a2))
            else:
                solids.append(self._curved(e, d, t_root, length))
        tool = geom.fuse_all(solids)
        if tool is None:
            raise RuntimeError("no rib lines fall on the model: check the reference face and the spacing")
        keep = [p + d * min(0.05, height * 0.5) for p in samples] if touch is None else []
        kept = geom.trim_keep(tool, base, keep, touch)
        if kept is None:
            raise RuntimeError("the ribs do not reach the walls")
        return kept

    @staticmethod
    def _curved(edge, d, t, length):
        """Constant thickness rib along a curved edge (no draft)."""
        wire = Part.Wire([edge])
        if wire.isClosed():
            face = Part.Face(wire)
            ring = face.makeOffset2D(t / 2.0).cut(face.makeOffset2D(-t / 2.0))
        else:
            ring = Part.Face(wire.makeOffset2D(t / 2.0, 0, False, False, True))
        return ring.extrude(d * length)

    # -- feedback --------------------------------------------------------------------------
    def info(self, obj):
        w, t = val(obj, "WallThickness"), val(obj, "Thickness")
        ratio = t / w if w else 0
        out = [dict(label="Root / wall", value="%.0f %%" % (ratio * 100),
                    status="ok" if ratio <= 0.62 else ("warn" if ratio <= 0.8 else "bad"),
                    gauge=min(1.5, ratio / 0.6))]
        h = getattr(self, "_height", None)
        if h:
            out.append(dict(label="Rib height", value="%.1f mm" % h, status="none"))
            out.append(dict(label="Tip thickness", value="%.2f mm" % self._t_top,
                            status="ok" if self._t_top >= 0.6 else "warn"))
            out.append(dict(label="Height / thickness", value="%.1f" % (h / t),
                            status="ok" if h / t <= 5 else "warn"))
        return out

    def diagram(self, obj):
        w, t = val(obj, "WallThickness"), val(obj, "Thickness")
        h = getattr(self, "_height", None) or val(obj, "Height")
        tt = getattr(self, "_t_top", None) or max(0.3 * t, t - 2 * h * math.tan(geom.deg(val(obj, "DraftAngle"))))
        half = max(t * 3, h * 0.6)
        return dict(shapes=[dict(role="wall", pts=[[-half, 0], [half, 0], [half, -w], [-half, -w]]),
                            dict(role="part", pts=[[-t / 2, 0], [-tt / 2, h], [tt / 2, h], [t / 2, 0]])],
                    dims=[dict(a=[-t / 2, 0], b=[t / 2, 0], text="%.2f" % t, off=-1),
                          dict(a=[half, 0], b=[half, h], text="%.1f" % h, off=0),
                          dict(a=[-half, -w], b=[-half, 0], text="%.1f" % w, off=0)])
