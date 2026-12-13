# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Cantilever snap-fit hook (with strain check) and the matching slot / window."""

import math

import FreeCAD as App
import Part

from .. import geom, rules
from .base import PlasticFeature, val

V = App.Vector


def _k_factor(ratio):
    """Deflection factor: 0.67 for a constant section, 1.09 when the tip is half the root."""
    ratio = min(1.0, max(0.5, ratio))
    return 0.67 + (1.0 - ratio) / 0.5 * 0.42


class SnapHook(PlasticFeature):
    TYPE = "PlasticSnapHook"
    TITLE = "Snap hook"
    ICON = "Plastic_SnapHook"
    ADDITIVE = True
    USES_POSITIONS = True
    ACTIONS = ["auto", "positions"]
    PARAMS = [
        dict(name="WallThickness", kind="length", default=2.0, min=0.4, max=6.0, step=0.1,
             label="Wall thickness", section="Beam",
             tip="Reference wall thickness used for automatic proportions"),
        dict(name="BeamLength", kind="length", default=9.0, min=2.0, max=60.0, step=0.5,
             label="Beam length", section="Beam"),
        dict(name="Thickness", kind="length", default=1.2, min=0.4, max=6.0, step=0.1,
             label="Root thickness", section="Beam"),
        dict(name="TipRatio", kind="float", default=1.0, min=0.5, max=1.0, step=0.05,
             label="Tip ratio", section="Beam",
             tip="Tip thickness / root thickness (0.5 = tapered beam, lower strain)"),
        dict(name="Width", kind="length", default=5.0, min=1.0, max=40.0, step=0.5,
             label="Width", section="Beam"),
        dict(name="RootRadius", kind="length", default=0.6, min=0.0, max=3.0, step=0.1,
             label="Root radius", section="Beam"),
        dict(name="Angle", kind="angle", default=0.0, min=0.0, max=360.0, step=15.0,
             label="Angle", section="Beam"),
        dict(name="Undercut", kind="length", default=0.8, min=0.1, max=6.0, step=0.05,
             label="Undercut", section="Head", tip="Hook overhang = deflection needed during assembly"),
        dict(name="InsertionAngle", kind="angle", default=30.0, min=15.0, max=60.0, step=5.0,
             label="Insertion angle", section="Head"),
        dict(name="RetentionAngle", kind="angle", default=90.0, min=30.0, max=90.0, step=5.0,
             label="Retention angle", section="Head",
             tip="90 = permanent joint, lower values make it releasable"),
        dict(name="HeadLand", kind="length", default=0.4, min=0.0, max=3.0, step=0.1,
             label="Head land", section="Head"),
    ]

    # -- sizing ----------------------------------------------------------------------------
    def defaults(self, obj, rule, wall):
        t = round(max(0.8, rule.rib_ratio * wall), 2)
        length = round(8.0 * t, 1)
        ratio = val(obj, "TipRatio")
        ymax = _k_factor(ratio) * rule.strain * length ** 2 / t
        return {"WallThickness": wall, "Thickness": t, "BeamLength": length,
                "Width": round(max(4.0, 4.0 * t), 1), "RootRadius": round(0.5 * t, 2),
                "HeadLand": round(0.3 * t, 2),
                "Undercut": max(0.3, math.floor(0.8 * ymax * 20.0) / 20.0)}

    def mechanics(self, obj, rule=None):
        rule = rule or rules.get_rule(obj.Document)
        t, length, b, y = val(obj, "Thickness"), val(obj, "BeamLength"), val(obj, "Width"), val(obj, "Undercut")
        k = _k_factor(val(obj, "TipRatio"))
        strain = y * t / (k * length ** 2)
        force = b * t ** 2 * rule.modulus * strain / (6.0 * length)
        ta = math.tan(geom.deg(val(obj, "InsertionAngle")))
        den = 1.0 - rule.friction * ta
        mating = force * (rule.friction + ta) / den if den > 0.05 else float("inf")
        return dict(strain=strain, allowable=rule.strain, force=force, mating=mating,
                    ymax=k * rule.strain * length ** 2 / t)

    # -- geometry --------------------------------------------------------------------------
    def profile(self, obj, embed=0.0):
        """Key points of the hook profile in the local (x, z) plane, beam centred on x = 0."""
        t, length, y = val(obj, "Thickness"), val(obj, "BeamLength"), val(obj, "Undercut")
        tip = t * min(1.0, max(0.3, val(obj, "TipRatio")))
        xb = t - tip
        yr = y / math.tan(geom.deg(min(90.0, max(30.0, val(obj, "RetentionAngle"))))) if val(obj, "RetentionAngle") < 89.9 else 0.0
        land = val(obj, "HeadLand")
        flat = 0.4 * tip
        ztop = length + yr + land + (t + y - xb - flat) / math.tan(geom.deg(val(obj, "InsertionAngle")))
        s = -t / 2.0
        return dict(t=t, xb=xb, ztop=ztop, s=s,
                    head=[(t + s, length), (t + y + s, length + yr), (t + y + s, length + yr + land),
                          (xb + flat + s, ztop), (xb + s, ztop), (xb + s, length)])

    def hook_solid(self, obj, embed):
        pr = self.profile(obj)
        t, xb, s, length = pr["t"], pr["xb"], pr["s"], val(obj, "BeamLength")
        r = min(val(obj, "RootRadius"), length * 0.4)
        k = 1.0 / math.sqrt(2.0)
        P = lambda x, z: V(x + s, 0, z)
        edges = []

        def line(a, b):
            if a.distanceToPoint(b) > 1e-7:
                edges.append(Part.makeLine(a, b))

        head = [V(x, 0, z) for x, z in pr["head"]]
        if r > 0.02:
            xr = xb * r / length
            line(P(t + r, -embed), P(t + r, 0))
            edges.append(Part.Arc(P(t + r, 0), P(t + r - r * k, r - r * k), P(t, r)).toShape())
            line(P(t, r), head[0])
            for a, b in zip(head[:-1], head[1:]):
                line(a, b)
            line(head[-1], P(xr, r))
            edges.append(Part.Arc(P(xr, r), P(-r + r * k + xr / 2.0, r - r * k), P(-r, 0)).toShape())
            line(P(-r, 0), P(-r, -embed))
            line(P(-r, -embed), P(t + r, -embed))
        else:
            pts = [P(t, -embed)] + head + [P(0, 0), P(0, -embed), P(t, -embed)]
            for a, b in zip(pts[:-1], pts[1:]):
                line(a, b)
        face = Part.Face(Part.Wire(edges))
        b = val(obj, "Width")
        solid = face.extrude(V(0, b, 0))
        solid.translate(V(0, -b / 2.0, 0))
        return solid, V((xb * 0.5 + t) / 2.0 + s, 0, length * 0.5)

    def build(self, obj, base):
        anchors = self.face_anchors(obj, base)
        if not anchors:
            raise RuntimeError("pick at least one position on the model")
        embed = max(1.0, val(obj, "Thickness")) + val(obj, "WallThickness")
        tools = []
        for q, n in anchors:
            solid, keep = self.hook_solid(obj, embed)
            pl = geom.frame(q, n, val(obj, "Angle"))
            solid.Placement = pl
            kept = geom.trim_keep(solid, base, [pl.multVec(keep)])
            if kept is None:
                raise RuntimeError("could not trim a hook against the wall")
            tools.append(kept)
        return geom.fuse_all(tools)

    # -- feedback --------------------------------------------------------------------------
    def info(self, obj):
        m = self.mechanics(obj)
        use = m["strain"] / m["allowable"] if m["allowable"] else 9
        status = "ok" if use <= 0.85 else ("warn" if use <= 1.0 else "bad")
        return [dict(label="Strain", value="%.2f %% / %.2f %%" % (m["strain"] * 100, m["allowable"] * 100),
                     status=status, gauge=min(1.5, use)),
                dict(label="Max undercut", value="%.2f mm" % m["ymax"], status=status),
                dict(label="Deflection force", value="%.1f N" % m["force"], status="none"),
                dict(label="Mating force", value="%.1f N" % m["mating"], status="none")]

    def diagram(self, obj):
        pr = self.profile(obj)
        t, s, xb, length, w = pr["t"], pr["s"], pr["xb"], val(obj, "BeamLength"), val(obj, "WallThickness")
        y = val(obj, "Undercut")
        half = max(t * 2.5, t + y + 1.0)
        pts = [[t + s, 0]] + [list(p) for p in pr["head"]] + [[s, 0]]
        return dict(shapes=[dict(role="wall", pts=[[-half, 0], [half, 0], [half, -w], [-half, -w]]),
                            dict(role="part", pts=pts)],
                    dims=[dict(a=[-half, 0], b=[-half, length], text="%.1f" % length, off=0),
                          dict(a=[t + s, length], b=[t + s + y, length], text="%.2f" % y, off=-1)])


class SnapSlot(PlasticFeature):
    TYPE = "PlasticSnapSlot"
    TITLE = "Snap slot"
    ICON = "Plastic_SnapSlot"
    ADDITIVE = False
    USES_POSITIONS = True
    ACTIONS = ["auto", "positions"]
    PARAMS = [
        dict(name="Width", kind="length", default=5.4, min=1.0, max=40.0, step=0.1,
             label="Width", section="Opening"),
        dict(name="Height", kind="length", default=3.0, min=0.5, max=40.0, step=0.1,
             label="Height", section="Opening"),
        dict(name="Depth", kind="length", default=2.5, min=0.2, max=20.0, step=0.1,
             label="Depth", section="Opening"),
        dict(name="Angle", kind="angle", default=0.0, min=0.0, max=360.0, step=15.0,
             label="Angle", section="Opening"),
        dict(name="Clearance", kind="length", default=0.2, min=0.0, max=1.0, step=0.05,
             label="Clearance", section="Opening"),
    ]

    def setup(self, obj):
        super().setup(obj)
        if "HookName" not in obj.PropertiesList:
            obj.addProperty("App::PropertyString", "HookName", "Reference",
                            "Name of the snap hook this slot is sized from")

    def find_hook(self, obj):
        doc = obj.Document
        hook = doc.getObject(obj.HookName) if obj.HookName else None
        if hook is None:
            hooks = [o for o in doc.Objects if getattr(getattr(o, "Proxy", None), "Type", "") == SnapHook.TYPE]
            hook = hooks[-1] if hooks else None
        return hook

    def defaults(self, obj, rule, wall):
        d = {"Clearance": rule.clearance, "Depth": round(wall + 0.5, 2)}
        hook = self.find_hook(obj)
        if hook is not None:
            c = rule.clearance
            pr = hook.Proxy.profile(hook)
            d.update(Width=round(val(hook, "Width") + 2 * c, 2),
                     Height=round(pr["ztop"] - val(hook, "BeamLength") + 2 * c, 2),
                     Depth=round(val(hook, "Undercut") + c, 2))
        return d

    def build(self, obj, base):
        anchors = self.face_anchors(obj, base)
        if not anchors:
            raise RuntimeError("pick at least one position on the model")
        w, h, d = val(obj, "Width"), val(obj, "Height"), val(obj, "Depth")
        tools = []
        for q, n in anchors:
            box = Part.makeBox(h, w, d + 0.01, V(-h / 2.0, -w / 2.0, -d))
            box.Placement = geom.frame(q, n, val(obj, "Angle"))
            tools.append(box)
        return geom.fuse_all(tools)

    def diagram(self, obj):
        w, h = val(obj, "Width"), val(obj, "Height")
        m = max(w, h) * 0.5 + 1.5
        return dict(shapes=[dict(role="wall", pts=[[-m - w / 2, -m - h / 2], [m + w / 2, -m - h / 2],
                                                   [m + w / 2, m + h / 2], [-m - w / 2, m + h / 2]]),
                            dict(role="void", pts=[[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])],
                    dims=[dict(a=[-w / 2, h / 2], b=[w / 2, h / 2], text="%.1f" % w, off=1),
                          dict(a=[w / 2, -h / 2], b=[w / 2, h / 2], text="%.1f" % h, off=0)])
