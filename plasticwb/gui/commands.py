# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""FreeCAD commands of the Plastic add-on."""

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets

from .. import rules
from ..features import Boss, Groove, Lip, RibNetwork, SnapHook, SnapSlot
from ..features.base import make_feature
from ..i18n import tr
from . import icon

TOOLTIPS = {
    Boss: "Screw boss for self-tapping screws or heat-set inserts, with gussets and lead-in",
    SnapHook: "Cantilever snap-fit hook sized from the wall thickness, with strain check",
    SnapSlot: "Window / pocket that receives a snap hook, with clearance",
    RibNetwork: "Ribs and webs from a sketch or as a grid, extended to the walls with draft",
    Lip: "Lip along the parting edge of a half shell (male side)",
    Groove: "Groove along the parting edge of a half shell (female side), with clearance",
}


def _warn(text):
    QtWidgets.QMessageBox.information(Gui.getMainWindow(), "Plastic", text)


def _bodies(doc):
    return [o for o in doc.Objects if o.isDerivedFrom("PartDesign::Body")]


def find_body(doc, selection):
    """Active Body, else the Body owning the selection, else the only Body of the document."""
    try:
        body = Gui.ActiveDocument.ActiveView.getActiveObject("pdbody")
        if body is not None and body.Document is doc:
            return body
    except Exception:
        pass
    bodies = _bodies(doc)
    for s in selection:
        for b in bodies:
            if s.Object is b or s.Object in b.Group:
                return b
    return bodies[0] if len(bodies) == 1 else None


def create(cls):
    from . import panel
    doc = App.ActiveDocument
    sel = Gui.Selection.getSelectionEx()
    body = find_body(doc, sel)
    if body is None:
        _warn(tr("No active Body") + "\n\n" + tr(
            "Activate a Part Design Body (double-click it) or select a face or sketch belonging to one."))
        return None
    if body.Tip is None:
        _warn(tr("The Body is empty: create the base shape first (pad, shell...)."))
        return None
    try:
        Gui.ActiveDocument.ActiveView.setActiveObject("pdbody", body)
    except Exception:
        pass

    sketch, faces, hook = None, [], None
    for s in sel:
        o = s.Object
        if o.isDerivedFrom("Sketcher::SketchObject"):
            if o in body.Group:
                sketch = o
            continue
        if getattr(getattr(o, "Proxy", None), "Type", "") == SnapHook.TYPE:
            hook = o
        pts = list(s.PickedPoints)
        for i, sub in enumerate(s.SubElementNames):
            if sub.startswith("Face"):
                faces.append((o, sub, pts[i] if i < len(pts) else None))

    doc.openTransaction("Create %s" % cls.TITLE)
    try:
        obj = make_feature(body, cls, cls.TYPE.replace("Plastic", ""))
        obj.Label = tr(cls.TITLE)
        proxy = obj.Proxy
        base = obj.BaseFeature
        if cls.USES_PROFILE and sketch is not None:
            obj.Profile = sketch
            sketch.ViewObject.Visibility = False
        elif cls.USES_SUPPORT and faces:
            o, sub, pt = faces[0]
            if pt is not None:
                q = panel.set_support_from_point(obj, panel.to_local(obj, pt))
                if cls.USES_POSITIONS:
                    obj.Positions = [q]
            elif o is base:
                obj.Support = (o, [sub])
        elif cls.USES_POSITIONS:
            obj.Positions = [panel.to_local(obj, pt) for _, _, pt in faces if pt is not None]
        if cls is SnapSlot and hook is not None:
            obj.HookName = hook.Name
        proxy.apply_defaults(obj, wall=proxy.measured_wall(obj))
        # behave like a Part Design feature: the new tip replaces the previous one on screen
        if base is not None:
            try:
                for prop in ("ShapeAppearance", "LineColor", "PointColor", "Transparency", "DisplayMode"):
                    setattr(obj.ViewObject, prop, getattr(base.ViewObject, prop))
            except Exception:
                pass
            base.ViewObject.Visibility = False
        obj.ViewObject.Visibility = True
        Gui.Selection.clearSelection()
        panel.mark_new(obj)
        doc.recompute()
        Gui.ActiveDocument.setEdit(obj.Name, 0)
        return obj
    except Exception as exc:
        doc.abortTransaction()
        App.Console.PrintError("Plastic: %s\n" % exc)
        _warn(str(exc))
        return None


class _FeatureCommand:
    def __init__(self, cls):
        self.cls = cls

    def GetResources(self):
        return {"Pixmap": icon(self.cls.ICON), "MenuText": tr(self.cls.TITLE), "ToolTip": tr(TOOLTIPS[self.cls])}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        create(self.cls)


class _RuleCommand:
    def GetResources(self):
        return {"Pixmap": icon("Plastic_Rule"), "MenuText": tr("Plastic rule"),
                "ToolTip": tr("Material, process and default proportions used by the Plastic tools")}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        from . import panel, viewprovider
        doc = App.ActiveDocument
        obj = rules.find_rule_object(doc)
        if obj is None:
            doc.openTransaction("Create Plastic rule")
            obj = rules.make_rule(doc)
            viewprovider.attach(obj)
            panel.mark_new(obj)
        Gui.ActiveDocument.setEdit(obj.Name, 0)


COMMANDS = [("Plastic_Rule", None), ("Plastic_Boss", Boss), ("Plastic_SnapHook", SnapHook),
            ("Plastic_SnapSlot", SnapSlot), ("Plastic_Rib", RibNetwork), ("Plastic_Lip", Lip),
            ("Plastic_Groove", Groove)]
NAMES = [n for n, _ in COMMANDS]
_registered = False


def register():
    global _registered
    if _registered:
        return
    for name, cls in COMMANDS:
        Gui.addCommand(name, _RuleCommand() if cls is None else _FeatureCommand(cls))
    _registered = True
