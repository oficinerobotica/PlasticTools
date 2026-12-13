# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""GUI smoke test (needs the add-on installed in the user's Mod folder):

    QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software freecad tests/freecad/check_gui.py

Runs every command through its task panel and saves a screenshot of each panel
in $PLASTIC_SHOTS (default: /tmp/plastic_shots).
"""

import os
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

OUT = os.environ.get("PLASTIC_SHOTS", "/tmp/plastic_shots")
os.makedirs(OUT, exist_ok=True)
V = App.Vector
log = []


def pump(ms=250):
    loop = QtCore.QEventLoop()
    QtCore.QTimer.singleShot(ms, loop.quit)
    loop.exec()


def panel_of():
    from plasticwb.gui import panel as P
    return P


def run_cmd(name, shot, tweak=None, accept=True):
    """Run a command, optionally tweak values through the bridge, screenshot, accept."""
    import plasticwb.gui.panel as P
    made = {}
    orig = P.show

    def spy(obj):
        made["panel"] = orig(obj)
        return made["panel"]
    P.show = spy
    try:
        Gui.runCommand(name)
        pump()
        tp = made.get("panel")
        assert tp is not None, "no task panel opened by " + name
        if tweak:
            tweak(tp)
            pump(400)
        tp.form.grab().save(os.path.join(OUT, shot + ".png"))
        obj = tp.obj
        state = "qml" if tp.is_qml else "widgets"
        err = tp.bridge.error
        if accept:
            tp.accept()
        else:
            tp.reject()
        pump(100)
        log.append("%-22s panel=%s error=%r dialog_open=%s" % (name, state, err, bool(Gui.Control.activeDialog())))
        return obj
    finally:
        P.show = orig


def main():
    Gui.activateWorkbench("PartDesignWorkbench")
    pump()
    wb = Gui.activeWorkbench()
    bars = wb.listToolbars()
    log.append("PartDesign toolbars: %s" % bars)
    mw = Gui.getMainWindow()
    found = [a.objectName() for tb in mw.findChildren(QtWidgets.QToolBar) for a in tb.actions()
             if a.objectName().startswith("Plastic_")]
    log.append("Plastic actions visible in PartDesign toolbars: %s" % sorted(set(found)))
    Gui.activateWorkbench("PlasticWorkbench")
    pump()
    log.append("Plastic WB toolbars: %s" % Gui.activeWorkbench().listToolbars())

    from plasticwb.gui.panel import make_theme
    from PySide import QtGui
    th = make_theme()
    L = lambda c: QtGui.QColor(c).lightness()
    log.append("theme: %s" % {k: th[k] for k in ("window", "text", "field", "card", "accent", "s")})
    assert abs(L(th["text"]) - L(th["window"])) >= 80 and abs(L(th["text"]) - L(th["field"])) >= 80, "unreadable theme"
    assert abs(L(th["text"]) - L(th["card"])) >= 80, "unreadable card"

    doc = App.newDocument("Demo")
    body = doc.addObject("PartDesign::Body", "Body")
    box = body.newObject("PartDesign::AdditiveBox", "Box")
    box.Length, box.Width, box.Height = 60, 40, 20
    doc.recompute()
    sh = body.newObject("PartDesign::Thickness", "Shell")
    sh.Base = (box, ["Face6"])
    sh.Value, sh.Reversed, sh.Join = 2, True, 0
    doc.recompute()
    Gui.ActiveDocument.ActiveView.setActiveObject("pdbody", body)

    def face_at(obj, p):
        from plasticwb import geom
        return "Face%d" % (geom.nearest_face(obj.Shape, p)[0] + 1)

    def select(obj, p):
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, obj.Name, face_at(obj, p), p.x, p.y, p.z)

    run_cmd("Plastic_Rule", "0_rule", lambda tp: (tp.bridge.setValue("Process", "FDM 3D printing"),
                                                   tp.bridge.setValue("Material", "PETG")))
    select(body.Tip, V(14, 12, 2))
    boss = run_cmd("Plastic_Boss", "1_boss", lambda tp: (tp.bridge.setValue("Fastener", "Insert M3"),
                                                         tp.bridge.set_picking("positions"), tp.bridge.picked((46, 28, 2)),
                                                         tp.bridge.set_picking("")))
    assert len(boss.Positions) == 2 and abs(boss.HoleDiameter.Value - 4.0) < 1e-6, "boss panel edits"

    select(body.Tip, V(30, 20, 2))
    hook = run_cmd("Plastic_SnapHook", "2_hook", lambda tp: tp.bridge.setValue("Undercut", 1.6))
    assert abs(hook.Undercut.Value - 1.6) < 1e-6

    select(body.Tip, V(58, 20, 12))
    run_cmd("Plastic_SnapSlot", "3_slot")

    select(body.Tip, V(8, 30, 2))
    rib = run_cmd("Plastic_Rib", "4_rib", lambda tp: tp.bridge.setValue("Pattern", "Radial"))
    assert rib.Support and rib.Support[0] is not None, "rib support from selection"

    select(body.Tip, V(1, 20, 20))
    lip = run_cmd("Plastic_Lip", "5_lip")
    assert lip.Shape.BoundBox.ZMax > 20.5

    # sketch driven features: selected sketch becomes the Profile
    import Part
    sk = body.newObject("Sketcher::SketchObject", "RibSketch")
    sk.Placement = App.Placement(V(0, 0, 12), App.Rotation())
    sk.addGeometry(Part.LineSegment(V(10, 6, 0), V(26, 6, 0)), False)
    sk.addGeometry(Part.LineSegment(V(26, 6, 0), V(26, 10, 0)), False)
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk)
    rib2 = run_cmd("Plastic_Rib", "5b_rib_sketch")
    assert rib2.Profile is sk and "Invalid" not in rib2.State, "rib from sketch"
    sk2 = body.newObject("Sketcher::SketchObject", "BossSketch")
    sk2.Placement = App.Placement(V(0, 0, 9), App.Rotation())
    sk2.addGeometry(Part.Point(V(50, 8, 0)), False)
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk2)
    boss2 = run_cmd("Plastic_Boss", "5c_boss_sketch")
    assert boss2.Profile is sk2 and "Invalid" not in boss2.State, "boss from sketch"
    assert [c.Name for c in boss2.ViewObject.claimChildren()] == ["BossSketch"]

    # cancel must remove the feature again
    n = len(doc.Objects)
    select(body.Tip, V(30, 1, 20 + lip.Height.Value) if False else V(20, 20, 2))
    run_cmd("Plastic_Boss", "6_boss_cancel", accept=False)
    assert len(doc.Objects) == n, "cancel left objects behind (%d -> %d)" % (n, len(doc.Objects))

    # edit an existing feature by double click (setEdit) and undo
    import plasticwb.gui.panel as P
    made = {}
    orig = P.show
    P.show = lambda o: made.setdefault("p", orig(o))
    Gui.ActiveDocument.setEdit(boss.Name, 0)
    pump()
    P.show = orig
    made["p"].bridge.setValue("Height", 12.0)
    pump(400)
    made["p"].form.grab().save(os.path.join(OUT, "7_boss_edit.png"))
    made["p"].accept()
    pump(100)
    assert abs(boss.Height.Value - 12.0) < 1e-6
    doc.undo()
    doc.recompute()
    log.append("undo after edit -> Height %.1f" % boss.Height.Value)

    # widget fallback
    App.ParamGet("User parameter:BaseApp/Preferences/Mod/Plastic").SetBool("UseQml", False)
    select(body.Tip, V(20, 30, 2))
    run_cmd("Plastic_SnapHook", "8_hook_widgets", accept=False)
    App.ParamGet("User parameter:BaseApp/Preferences/Mod/Plastic").SetBool("UseQml", True)

    bad = [o.Name for o in doc.Objects if "Invalid" in o.State]
    log.append("invalid objects: %s" % bad)
    log.append("tip: %s  solids: %d  valid: %s" % (body.Tip.Name, len(body.Shape.Solids), body.Shape.isValid()))
    try:
        Gui.activeDocument().activeView().viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
        pump(300)
        Gui.activeDocument().activeView().saveImage(os.path.join(OUT, "view.png"), 1200, 800, "White")
        log.append("3D view image saved")
    except Exception as exc:
        log.append("3D view image not available: %s" % exc)
    doc.saveAs(os.path.join(OUT, "demo.FCStd"))
    log.append("RESULT: GUI OK")


def _go():
    try:
        main()
    except Exception:
        log.append(traceback.format_exc())
        log.append("RESULT: GUI FAILED")
    with open(os.path.join(OUT, "log.txt"), "w") as f:
        f.write("\n".join(log) + "\n")
    os._exit(0)


QtCore.QTimer.singleShot(1500, _go)
