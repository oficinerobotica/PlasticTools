# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Mounting boss: screw / heat-set insert boss with gussets and lead-in chamfer."""

import math

import FreeCAD as App
import Part

from .. import geom, rules
from .base import PlasticFeature, sketch_points, val

V = App.Vector

# name: (hole diameter, boss outer diameter, hole depth). Typical values, check the
# datasheet of the screw / insert actually used.
FASTENERS = {
    "Custom": None,
    "Screw 2.2": (1.8, 4.5, 6.0),
    "Screw 2.9": (2.3, 6.0, 8.0),
    "Screw 3.5": (2.8, 7.0, 9.5),
    "Screw 4.2": (3.4, 8.5, 11.0),
    "Insert M2": (3.2, 6.4, 5.0),
    "Insert M2.5": (4.0, 8.0, 6.7),
    "Insert M3": (4.0, 8.0, 6.7),
    "Insert M4": (5.6, 10.4, 9.1),
    "Insert M5": (6.4, 12.0, 10.5),
}


class Boss(PlasticFeature):
    TYPE = "PlasticBoss"
    TITLE = "Mounting boss"
    ICON = "Plastic_Boss"
    ADDITIVE = True
    USES_POSITIONS = True
    USES_PROFILE = True
    ACTIONS = ["auto", "positions"]
    PARAMS = [
        dict(name="Fastener", kind="enum", options=list(FASTENERS), default="Screw 2.9",
             label="Fastener", section="Fastener"),
        dict(name="WallThickness", kind="length", default=2.0, min=0.4, max=6.0, step=0.1,
             label="Wall thickness", section="Fastener",
             tip="Reference wall thickness used for automatic proportions"),
        dict(name="Height", kind="length", default=10.0, min=1.0, max=60.0, step=0.5,
             label="Height", section="Boss", tip="Boss height above the picked face (face mode)",
             when=lambda o: o.Profile is None),
        dict(name="OuterDiameter", kind="length", default=6.0, min=2.0, max=30.0, step=0.1,
             label="Outer diameter", section="Boss", tip="Outer diameter at the top of the boss"),
        dict(name="DraftAngle", kind="angle", default=1.0, min=0.0, max=5.0, step=0.25,
             label="Draft angle", section="Boss"),
        dict(name="Reversed", kind="bool", default=False, label="Reversed", section="Boss",
             when=lambda o: o.Profile is not None),
        dict(name="MaxLength", kind="length", default=0.0, min=0.0, max=200.0, step=1.0,
             label="Max length", section="Boss",
             tip="Search distance for the wall in sketch mode (0 = automatic)",
             when=lambda o: o.Profile is not None),
        dict(name="HoleDiameter", kind="length", default=2.3, min=0.0, max=20.0, step=0.1,
             label="Hole diameter", section="Hole"),
        dict(name="HoleDepth", kind="length", default=8.0, min=0.0, max=60.0, step=0.5,
             label="Hole depth", section="Hole"),
        dict(name="LeadIn", kind="length", default=0.3, min=0.0, max=2.0, step=0.05,
             label="Lead-in chamfer", section="Hole"),
        dict(name="Gussets", kind="int", default=4, min=0, max=8, step=1,
             label="Count", section="Gussets", tip="Number of gussets (0 = none)"),
        dict(name="GussetThickness", kind="length", default=1.1, min=0.3, max=5.0, step=0.1,
             label="Gusset thickness", section="Gussets"),
        dict(name="GussetLength", kind="length", default=3.0, min=0.5, max=30.0, step=0.5,
             label="Gusset length", section="Gussets", tip="Radial length of the gusset at the wall"),
        dict(name="GussetTopOffset", kind="length", default=2.0, min=0.0, max=30.0, step=0.5,
             label="Top offset", section="Gussets", tip="Distance between the boss top and the gusset top"),
        dict(name="GussetRotation", kind="angle", default=0.0, min=0.0, max=180.0, step=5.0,
             label="Rotation", section="Gussets"),
    ]

    def defaults(self, obj, rule, wall):
        d = {"WallThickness": wall, "DraftAngle": rule.draft,
             "GussetThickness": round(max(0.4, rule.rib_ratio * wall), 2)}
        preset = FASTENERS.get(obj.Fastener)
        if preset:
            hole, od, depth = preset
            d.update(HoleDiameter=hole, OuterDiameter=od, HoleDepth=depth,
                     Height=max(val(obj, "Height"), depth + 1.0),
                     GussetLength=round(od * 0.5, 2),
                     GussetTopOffset=round(max(1.0, od * 0.3), 2))
        return d

    def onChanged(self, obj, prop):
        if prop != "Fastener" or getattr(self, "_busy", False) or "Restore" in obj.State:
            return
        preset = FASTENERS.get(getattr(obj, "Fastener", "Custom"))
        if not preset or "GussetTopOffset" not in obj.PropertiesList:
            return
        self._busy = True
        try:
            hole, od, depth = preset
            obj.HoleDiameter, obj.OuterDiameter, obj.HoleDepth = hole, od, depth
            if val(obj, "Height") < depth + 1.0:
                obj.Height = depth + 1.0
        finally:
            self._busy = False

    # -- geometry --------------------------------------------------------------------------
    def anchors(self, obj, base):
        """[(top_point, direction_towards_wall, height or None)]"""
        out = []
        if obj.Profile is not None:
            sk = obj.Profile
            n = sk.Placement.Rotation.multVec(V(0, 0, 1))
            d = n if obj.Reversed else n * -1
            for p in sketch_points(sk):
                out.append((p, d, None))
            if not out:
                raise RuntimeError("the sketch has no points or circles to place bosses on")
        else:
            h = val(obj, "Height")
            for q, n in self.face_anchors(obj, base):
                out.append((q + n * h, n * -1, h))
        if not out:
            raise RuntimeError("pick at least one position on the model or select a sketch with points")
        return out

    def build(self, obj, base):
        od, hd = val(obj, "OuterDiameter"), val(obj, "HoleDiameter")
        if hd >= od - 0.2:
            raise RuntimeError("the hole is too large for the boss diameter")
        r_top, r_hole = od / 2.0, hd / 2.0
        tan = math.tan(geom.deg(val(obj, "DraftAngle")))
        lmax = val(obj, "MaxLength") or (base.BoundBox.DiagonalLength + 1.0)
        tools, holes = [], []
        for top, d, h in self.anchors(obj, base):
            free = geom.probe(base, top, d, lmax)
            if free is None:
                raise RuntimeError("no wall found under a boss position (try 'Reversed')")
            if free <= 1e-6:
                raise RuntimeError("a boss position lies inside the material")
            h = free
            length = h + od + 2.0 * val(obj, "WallThickness")
            pl = geom.frame(top, d)
            if tan > 1e-9:
                outer = Part.makeCone(r_top, r_top + length * tan, length)
            else:
                outer = Part.makeCylinder(r_top, length)
            parts = [outer]
            n_g = int(obj.Gussets)
            z0 = min(val(obj, "GussetTopOffset"), h * 0.9)
            if n_g > 0 and h - z0 > 0.2:
                t, gl = val(obj, "GussetThickness"), val(obj, "GussetLength")
                r_in = r_hole + (r_top - r_hole) * 0.5
                prof = [V(r_in, 0, z0), V(r_top + z0 * tan + t * 0.5, 0, z0),
                        V(r_top + h * tan + gl, 0, h), V(r_top + h * tan + gl, 0, length), V(r_in, 0, length)]
                plate = geom.prism(prof, V(0, t, 0))
                plate.translate(V(0, -t / 2.0, 0))
                for k in range(n_g):
                    g = plate.copy()
                    g.rotate(V(), V(0, 0, 1), val(obj, "GussetRotation") + k * 360.0 / n_g)
                    parts.append(g)
            solid = geom.fuse_all(parts)
            solid.Placement = pl
            kept = geom.trim_keep(solid, base, [top + d * min(0.05, h * 0.5)])
            if kept is None:
                raise RuntimeError("could not trim a boss against the walls")
            tools.append(kept)
            depth = val(obj, "HoleDepth")
            if r_hole > 0 and depth > 0:
                hole = Part.makeCylinder(r_hole, depth + 0.01, V(0, 0, -0.01))
                c = min(val(obj, "LeadIn"), r_top - r_hole - 0.1)
                if c > 0.01:
                    hole = hole.fuse(Part.makeCone(r_hole + c + 0.01, r_hole, c + 0.01, V(0, 0, -0.01)))
                hole.Placement = pl
                holes.append(hole)
        tool = geom.fuse_all(tools)
        if holes:
            tool = tool.cut(geom.fuse_all(holes))
        self._holes = geom.fuse_all(holes) if holes else None
        return tool

    def execute(self, obj):
        super().execute(obj)
        # the screw hole may reach into the base wall: remove it from the final solid too
        holes = getattr(self, "_holes", None)
        if holes is not None:
            try:
                cut = obj.Shape.cut(holes)
                if len(cut.Solids) == 1:
                    obj.Shape = cut.Solids[0]
            except Exception:
                pass

    # -- feedback --------------------------------------------------------------------------
    def info(self, obj):
        od, hd, w = val(obj, "OuterDiameter"), val(obj, "HoleDiameter"), val(obj, "WallThickness")
        ring = (od - hd) / 2.0
        ratio = ring / w if w else 0
        molded = rules.get_rule(obj.Document).process == "Injection molding"
        out = [dict(label="Wall around hole", value="%.2f mm" % ring,
                    status="ok" if ring >= 0.8 else "bad"),
               dict(label="Boss wall / part wall", value="%.0f %%" % (ratio * 100),
                    status=("ok" if ratio <= 0.75 else "warn") if molded else "none")]
        if hd > 0:
            k = val(obj, "HoleDepth") / hd
            screw = obj.Fastener.startswith("Screw")
            out.append(dict(label="Hole depth / diameter", value="%.1f" % k,
                            status=("ok" if k >= 2 else "warn") if screw else "none"))
        return out

    def diagram(self, obj):
        od, hd, w = val(obj, "OuterDiameter"), val(obj, "HoleDiameter"), val(obj, "WallThickness")
        h, depth = val(obj, "Height"), val(obj, "HoleDepth")
        tan = math.tan(geom.deg(val(obj, "DraftAngle")))
        rt, rb, rh = od / 2, od / 2 + h * tan, hd / 2
        gl, z0, c = val(obj, "GussetLength"), min(val(obj, "GussetTopOffset"), h * 0.9), val(obj, "LeadIn")
        half = rb + gl + od * 0.6
        shapes = [dict(role="wall", pts=[[-half, 0], [half, 0], [half, -w], [-half, -w]])]
        if int(obj.Gussets) > 0:
            for s in (1, -1):
                shapes.append(dict(role="soft", pts=[[s * rt, h - z0], [s * (rt + z0 * tan + 0.3), h - z0],
                                                     [s * (rb + gl), 0], [s * rb, 0]]))
        shapes.append(dict(role="part", pts=[[-rb, 0], [-rt, h], [rt, h], [rb, 0]]))
        if rh > 0 and depth > 0:
            shapes.append(dict(role="void", pts=[[-rh - c, h], [-rh, h - c], [-rh, h - depth], [rh, h - depth],
                                                 [rh, h - c], [rh + c, h]]))
        dims = [dict(a=[-rt, h], b=[rt, h], text="Ø%.1f" % od, off=1),
                dict(a=[half, 0], b=[half, h], text="%.1f" % h, off=0)]
        return dict(shapes=shapes, dims=dims)
