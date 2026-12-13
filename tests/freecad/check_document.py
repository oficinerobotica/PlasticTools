# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Headless regression test:  freecadcmd tests/freecad/check_document.py

Builds two shells (box and spherical bowl) and runs every Plastic feature on them.
"""

import os
import sys

import FreeCAD as App

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from plasticwb import geom, rules  # noqa: E402
from plasticwb.features import Boss, Groove, Lip, RibNetwork, SnapHook, SnapSlot  # noqa: E402
from plasticwb.features.base import make_feature  # noqa: E402

V = App.Vector
FAILS = []


def check(name, obj, grow=None):
    doc = obj.Document
    doc.recompute()
    ok = "Invalid" not in obj.State and obj.Shape.isValid() and len(obj.Shape.Solids) == 1
    vol0 = obj.BaseFeature.Shape.Volume
    dv = obj.Shape.Volume - vol0
    if grow is True and dv <= 1e-6:
        ok = False
    if grow is False and dv >= -1e-6:
        ok = False
    err = getattr(obj.Proxy, "last_error", "")
    print("%-34s %s  dV=%+9.2f mm3  %s" % (name, "ok  " if ok else "FAIL", dv, err))
    if not ok:
        FAILS.append(name)
    return ok


def box_shell(doc, name="Body"):
    body = doc.addObject("PartDesign::Body", name)
    box = body.newObject("PartDesign::AdditiveBox", name + "Box")
    box.Length, box.Width, box.Height = 60, 40, 20
    doc.recompute()
    th = body.newObject("PartDesign::Thickness", name + "Shell")
    th.Base = (box, ["Face6"])
    th.Value, th.Reversed, th.Join = 2, True, 0
    doc.recompute()
    assert th.Shape.isValid() and abs(th.Shape.Volume - (60 * 40 * 20 - 56 * 36 * 18)) < 1e-3
    return body


def bowl_shell(doc):
    body = doc.addObject("PartDesign::Body", "Bowl")
    sph = body.newObject("PartDesign::AdditiveSphere", "Sphere")
    sph.Radius, sph.Angle1, sph.Angle2 = 30, -90, 0   # lower half: flat face on top at z=0
    doc.recompute()
    flat = [i for i, f in enumerate(sph.Shape.Faces) if f.Surface.isPlanar()][0]
    th = body.newObject("PartDesign::Thickness", "BowlShell")
    th.Base = (sph, ["Face%d" % (flat + 1)])
    th.Value, th.Reversed, th.Join = 2, True, 0
    doc.recompute()
    assert th.Shape.isValid(), "bowl shell failed"
    return body


def sketch(body, z, geo):
    import Part
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    sk.Placement = App.Placement(V(0, 0, z), App.Rotation())
    for g in geo:
        sk.addGeometry(g, False)
    body.Document.recompute()
    return sk


def run():
    import Part
    doc = App.newDocument("PlasticTest")
    rule = rules.make_rule(doc)
    rule.Process = "FDM 3D printing"
    rule.Material = "PETG"
    r = rules.get_rule(doc)
    assert r.clearance == 0.2 and abs(r.strain - 0.03) < 1e-9, "rule presets"

    # ---------------- box shell ------------------------------------------------------
    body = box_shell(doc)
    floor = V(15, 12, 2)

    boss = make_feature(body, Boss, "Boss")
    boss.Positions = [floor, V(45, 28, 2)]
    boss.Fastener = "Insert M3"
    boss.Proxy.apply_defaults(boss, wall=boss.Proxy.measured_wall(boss))
    doc.recompute()
    assert abs(boss.WallThickness.Value - 2.0) < 1e-3, "measured wall %s" % boss.WallThickness
    check("boss / face / box", boss, True)
    # hole really open: a point on the axis just below the top is outside the solid
    top = floor + V(0, 0, boss.Height.Value - 0.5)
    assert not boss.Shape.isInside(top, 1e-6, True), "boss hole missing"
    assert boss.Shape.isInside(floor + V(boss.OuterDiameter.Value / 2 - 0.3, 0, 1), 1e-6, True), "boss wall missing"

    hook = make_feature(body, SnapHook, "Hook")
    hook.Positions = [V(30, 20, 2)]
    hook.Proxy.apply_defaults(hook, wall=hook.Proxy.measured_wall(hook))
    check("snap hook / box floor", hook, True)
    m = hook.Proxy.mechanics(hook)
    assert m["strain"] <= m["allowable"] * 0.85, "auto hook should be within allowable strain"
    hook.TipRatio = 0.5
    hook.RetentionAngle = 45
    hook.Angle = 90
    check("snap hook / tapered releasable", hook, True)

    # hook on the inside of a vertical wall (x = 2 plane), pointing to +x
    hook2 = make_feature(body, SnapHook, "HookWall")
    hook2.Positions = [V(2, 20, 12)]
    hook2.Proxy.apply_defaults(hook2)
    hook2.BeamLength = 6
    check("snap hook / side wall", hook2, True)

    slot = make_feature(body, SnapSlot, "Slot")
    slot.Positions = [V(58, 20, 12)]
    slot.HookName = "Hook"
    slot.Proxy.apply_defaults(slot)
    slot.Depth = 3
    check("snap slot / window", slot, False)

    sk = sketch(body, 14, [Part.LineSegment(V(8, 30, 0), V(30, 30, 0)), Part.LineSegment(V(30, 30, 0), V(30, 36, 0)),
                           Part.LineSegment(V(40, 8, 0), V(52, 8, 0))])
    rib = make_feature(body, RibNetwork, "RibSketch")
    rib.Profile = sk
    rib.Proxy.apply_defaults(rib, wall=2.0)
    check("ribs / sketch / box", rib, True)
    # extended to the walls: material right next to the x = 2 wall under the first line
    assert rib.Shape.isInside(V(2.5, 30, 8), 1e-6, True), "rib not extended to wall"
    assert abs(rib.Proxy._height - 12.0) < 1e-3, rib.Proxy._height

    lipface = [i for i, f in enumerate(rib.Shape.Faces)
               if f.Surface.isPlanar() and abs(f.CenterOfMass.z - 20) < 1e-6 and len(f.Wires) == 2][0]
    lip = make_feature(body, Lip, "Lip")
    lip.Support = (rib, ["Face%d" % (lipface + 1)])
    lip.Proxy.apply_defaults(lip, wall=lip.Proxy.measured_wall(lip))
    assert abs(lip.WallThickness.Value - 2.0) < 0.05, lip.WallThickness
    check("lip / box rim", lip, True)
    assert abs(lip.Shape.BoundBox.ZMax - (20 + lip.Height.Value)) < 1e-6

    # mating half with groove
    body2 = box_shell(doc, "Top")
    tip = body2.Tip
    gface = [i for i, f in enumerate(tip.Shape.Faces)
             if f.Surface.isPlanar() and abs(f.CenterOfMass.z - 20) < 1e-6 and len(f.Wires) == 2][0]
    groove = make_feature(body2, Groove, "Groove")
    groove.Support = (tip, ["Face%d" % (gface + 1)])
    groove.Proxy.apply_defaults(groove, wall=2.0)
    check("groove / box rim", groove, False)

    # groove on the inner edge reaching the outer wall: nothing may be left in the corners
    body3 = box_shell(doc, "Top2")
    tip3 = body3.Tip
    g3face = [i for i, f in enumerate(tip3.Shape.Faces)
              if f.Surface.isPlanar() and abs(f.CenterOfMass.z - 20) < 1e-6 and len(f.Wires) == 2][0]
    g3 = make_feature(body3, Groove, "GrooveInner")
    g3.Support = (tip3, ["Face%d" % (g3face + 1)])
    g3.Proxy.apply_defaults(g3, wall=2.0)
    g3.Reference, g3.Offset, g3.Width, g3.Height = "Inner", 1.0, 1.0, 1.5
    check("groove / inner ref to outer edge", g3, False)
    for cx, cy in ((0.05, 0.05), (59.95, 0.05), (0.05, 39.95), (59.95, 39.95), (30, 0.05)):
        assert not g3.Shape.isInside(V(cx, cy, 19.5), 1e-6, True), "groove left material at (%s, %s)" % (cx, cy)
    assert not g3.Shape.isInside(V(0.5, 20, 19.5), 1e-6, True), "groove not cut"
    assert g3.Shape.isInside(V(1.6, 20, 19.5), 1e-6, True) and g3.Shape.isInside(V(0.4, 20, 17), 1e-6, True)

    grid = make_feature(body2, RibNetwork, "RibGrid")
    ffloor = [i for i, f in enumerate(groove.Shape.Faces)
              if f.Surface.isPlanar() and abs(f.CenterOfMass.z - 2) < 1e-6][0]
    grid.Support = (groove, ["Face%d" % (ffloor + 1)])
    grid.Proxy.apply_defaults(grid, wall=2.0)
    grid.Pattern, grid.Height = "Grid", 4
    check("ribs / grid / box", grid, True)
    assert grid.Shape.BoundBox.XMax <= 60 + 1e-6 and grid.Shape.BoundBox.ZMin >= -1e-6, "grid leaked outside"
    grid.Height = 60          # far above the part: must still build (trimmed), never crash
    doc.recompute()
    assert "cut" not in grid.Proxy.last_error, grid.Proxy.last_error
    grid.Height = 4
    grid.Pattern = "Radial"
    check("ribs / radial / box", grid, True)
    grid.Pattern, grid.Angle = "Lines", 30
    check("ribs / lines 30deg / box", grid, True)

    # ---------------- spherical bowl (curved walls) -------------------------------------
    bowl = bowl_shell(doc)
    sk2 = sketch(bowl, -8, [Part.Point(V(0, 0, 0)), Part.Point(V(12, 6, 0)), Part.Circle(V(-12, -6, 0), V(0, 0, 1), 2)])
    b2 = make_feature(bowl, Boss, "BossBowl")
    b2.Profile = sk2
    b2.Fastener = "Screw 2.9"
    b2.Proxy.apply_defaults(b2, wall=2.0)
    check("boss / sketch / curved wall", b2, True)
    assert b2.Shape.BoundBox.ZMin >= -30 - 1e-6, "boss leaked through the wall"

    b3 = make_feature(bowl, Boss, "BossBowlFace")
    p = V(0, -14, 0)
    q = geom.nearest_face(b2.Shape, V(0, -14, -24))[2]
    b3.Positions = [q]
    b3.Proxy.apply_defaults(b3, wall=2.0)
    b3.Height = 9
    check("boss / face / curved wall", b3, True)

    sk3 = sketch(bowl, -10, [Part.LineSegment(V(-6, 14, 0), V(8, 14, 0)),
                             Part.ArcOfCircle(Part.Circle(V(0, 0, 0), V(0, 0, 1), 20), 3.6, 4.4)])
    r2 = make_feature(bowl, RibNetwork, "RibBowl")
    r2.Profile = sk3
    r2.Proxy.apply_defaults(r2, wall=2.0)
    check("ribs / sketch+arc / curved wall", r2, True)
    assert r2.Shape.BoundBox.ZMin >= -30 - 1e-6 and r2.Shape.BoundBox.XMax <= 30 + 1e-6, "rib leaked through the wall"

    rim = [i for i, f in enumerate(r2.Shape.Faces)
           if f.Surface.isPlanar() and abs(f.CenterOfMass.z) < 1e-6 and len(f.Wires) == 2][0]
    l2 = make_feature(bowl, Lip, "LipBowl")
    l2.Support = (r2, ["Face%d" % (rim + 1)])
    l2.Reference = "Inner"
    l2.Proxy.apply_defaults(l2, wall=2.0)
    l2.Offset = 0
    check("lip / round rim / inner ref", l2, True)

    # ---------------- save / reload ---------------------------------------------------------
    path = os.path.join(App.getUserCachePath() if hasattr(App, "getUserCachePath") else "/tmp", "plastic_test.FCStd")
    doc.saveAs(path)
    vols = {o.Name: o.Shape.Volume for o in doc.Objects if hasattr(o, "AddSubShape")}
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    for o in doc.Objects:
        if hasattr(o, "AddSubShape") and hasattr(o, "Proxy") and o.Proxy:
            o.touch()
    doc.recompute()
    for name, v in vols.items():
        o = doc.getObject(name)
        if abs(o.Shape.Volume - v) > 1e-3 or "Invalid" in o.State:
            FAILS.append("reload " + name)
    print("reload: %d features checked" % len(vols))
    doc.saveAs(path)

    print("\nRESULT:", "ALL PASSED" if not FAILS else "FAILED: " + ", ".join(FAILS))


try:
    run()
except Exception:
    import traceback
    traceback.print_exc()
    print("RESULT: CRASHED")
