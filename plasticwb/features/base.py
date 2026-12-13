# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Common machinery for the Plastic Part Design features."""

import FreeCAD as App
import Part

from .. import geom, rules

V = App.Vector

_PROP_TYPES = {
    "length": "App::PropertyLength",
    "angle": "App::PropertyAngle",
    "float": "App::PropertyFloat",
    "int": "App::PropertyInteger",
    "bool": "App::PropertyBool",
    "enum": "App::PropertyEnumeration",
}


def ensure_properties(obj, params, group):
    """Create the properties described by the parameter schema (idempotent)."""
    for p in params:
        name = p["name"]
        if name in obj.PropertiesList:
            continue
        obj.addProperty(_PROP_TYPES[p["kind"]], name, p.get("section", group), p.get("tip", p.get("label", name)))
        if p["kind"] == "enum":
            setattr(obj, name, p["options"])
        setattr(obj, name, p["default"])


def val(obj, name):
    """Plain Python value of a property (quantities become floats in mm / deg)."""
    v = getattr(obj, name)
    return v.Value if hasattr(v, "Value") else v


class PlasticFeature:
    """Base proxy for PartDesign::FeatureAdditivePython / FeatureSubtractivePython objects."""

    TYPE = "PlasticFeature"
    TITLE = "Plastic"
    ICON = "Plastic"
    ADDITIVE = True
    PARAMS = []
    ACTIONS = []          # panel buttons: "auto", "positions", "support"
    USES_POSITIONS = False
    USES_PROFILE = False
    USES_SUPPORT = False

    def __init__(self, obj):
        self.Type = self.TYPE
        self.last_error = ""
        obj.Proxy = self
        self.setup(obj)

    # -- persistence ---------------------------------------------------------------------
    def dumps(self):
        return {"Type": self.TYPE}

    def loads(self, state):
        self.Type = self.TYPE
        self.last_error = ""

    __getstate__ = dumps
    __setstate__ = loads

    def onDocumentRestored(self, obj):
        self.setup(obj)

    # -- properties ----------------------------------------------------------------------
    def setup(self, obj):
        if self.USES_POSITIONS and "Positions" not in obj.PropertiesList:
            obj.addProperty("App::PropertyVectorList", "Positions", "Reference",
                            "Picked positions on the model, in Body coordinates")
        if self.USES_PROFILE and "Profile" not in obj.PropertiesList:
            obj.addProperty("App::PropertyLink", "Profile", "Reference", "Sketch driving the feature")
        if self.USES_SUPPORT and "Support" not in obj.PropertiesList:
            obj.addProperty("App::PropertyLinkSub", "Support", "Reference", "Planar face the feature is built on")
        ensure_properties(obj, self.PARAMS, self.TITLE)

    def apply_defaults(self, obj, rule=None, wall=None):
        """Set rule driven proportions. Called at creation and by the 'Auto' button."""
        rule = rule or rules.get_rule(obj.Document)
        for name, value in self.defaults(obj, rule, wall or rule.wall).items():
            if name in obj.PropertiesList:
                setattr(obj, name, value)

    def defaults(self, obj, rule, wall):
        return {}

    # -- recompute -----------------------------------------------------------------------
    def base_shape(self, obj):
        base = obj.BaseFeature
        if base is None or base.Shape.isNull() or not base.Shape.Solids:
            raise RuntimeError("Plastic features need a solid base feature in the Body")
        return base.Shape

    def execute(self, obj):
        self.last_error = ""
        try:
            base = self.base_shape(obj)
            tool = self.build(obj, base)
            if tool is None or tool.isNull() or not tool.Solids:
                raise RuntimeError("nothing to build: check the reference and the dimensions")
            result = base.fuse(tool) if self.ADDITIVE else base.cut(tool)
            if getattr(obj, "Refine", False):
                try:
                    result = result.removeSplitter()
                except Exception:
                    pass
            solid = geom.single_solid(result)
            obj.AddSubShape = tool
            obj.Shape = solid
        except Exception as exc:
            self.last_error = str(exc)
            raise

    def build(self, obj, base):
        raise NotImplementedError

    # -- helpers -------------------------------------------------------------------------
    def face_anchors(self, obj, base):
        """[(point_on_surface, outward_normal)] for the picked Positions, snapped onto *base*."""
        out = []
        for p in obj.Positions:
            _, _, q, n = geom.nearest_face(base, V(p))
            out.append((q, n))
        return out

    def measured_wall(self, obj):
        """Wall thickness measured under the first picked position, or None."""
        try:
            base = self.base_shape(obj)
            if self.USES_POSITIONS and obj.Positions:
                q, n = self.face_anchors(obj, base)[0]
                w = geom.wall_at(base, q, n)
                if w and w < base.BoundBox.DiagonalLength * 0.5:
                    return round(w, 3)
        except Exception:
            pass
        return None

    def support_face(self, obj):
        sup = obj.Support
        if not sup or not sup[0] or not sup[1]:
            raise RuntimeError("select a planar face as reference")
        face = sup[0].Shape.getElement(sup[1][0])
        if face.ShapeType != "Face" or not face.Surface.isPlanar():
            raise RuntimeError("the reference must be a planar face")
        return face

    # -- panel feedback (overridden) -------------------------------------------------------
    def info(self, obj):
        return []

    def diagram(self, obj):
        return None


def sketch_points(sketch):
    """Points and circle centres of a sketch, in the coordinates of its container."""
    pts = []
    pl = sketch.Placement
    for i, g in enumerate(sketch.Geometry):
        try:
            if sketch.getConstruction(i):
                continue
        except Exception:
            pass
        tid = getattr(g, "TypeId", "")
        if tid == "Part::GeomPoint":
            pts.append(pl.multVec(V(g.X, g.Y, g.Z)))
        elif tid == "Part::GeomCircle":
            pts.append(pl.multVec(g.Center))
    return pts


def make_feature(body, cls, name):
    """Create a Plastic feature of class *cls* inside *body* (headless safe)."""
    doc = body.Document
    typ = "PartDesign::FeatureAdditivePython" if cls.ADDITIVE else "PartDesign::FeatureSubtractivePython"
    obj = doc.addObject(typ, name)
    cls(obj)
    body.addObject(obj)
    if App.GuiUp:
        from ..gui import viewprovider
        viewprovider.attach(obj)
    return obj
