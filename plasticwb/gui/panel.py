# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Task panel for the Plastic objects.

One generic panel serves every feature: it is generated from the parameter schema of the
object's proxy. The preferred front-end is QML (QQuickWidget docked in the task panel);
when Qt Quick is not available it falls back to an equivalent Qt Widgets form.
"""

import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

from .. import geom
from ..features.base import val
from ..i18n import tr
from . import QML, icon

try:
    from PySide6 import QtQuickWidgets
except Exception:  # pragma: no cover - older Qt bindings
    try:
        from PySide2 import QtQuickWidgets
    except Exception:
        QtQuickWidgets = None

V = App.Vector
PREFS = "User parameter:BaseApp/Preferences/Mod/Plastic"
_UNITS = {"length": "mm", "angle": "°"}
_new_objects = set()


def body_of(obj):
    for o in obj.Document.Objects:
        if o.isDerivedFrom("PartDesign::Body") and obj in o.Group:
            return o
    return None


def to_local(obj, point):
    body = body_of(obj)
    p = V(*point) if not isinstance(point, App.Vector) else point
    return body.getGlobalPlacement().inverse().multVec(p) if body else p


def set_support_from_point(obj, p_local):
    """Point *Support* to the planar face of the base feature under *p_local*."""
    base = obj.BaseFeature
    i, face, q, _ = geom.nearest_face(base.Shape, p_local)
    if not face.Surface.isPlanar():
        raise RuntimeError(tr("Click a planar face of the model"))
    obj.Support = (base, ["Face%d" % (i + 1)])
    return q


def _probe(cls, parent):
    """Font and (when the widget paints an opaque one) background colour of a FreeCAD widget
    as actually styled. Returns (colour or None, QFontInfo, text colour)."""
    w = cls(parent)
    try:
        w.setAttribute(QtCore.Qt.WA_DontShowOnScreen, True)
        w.resize(48, 32)
        w.ensurePolished()
        info = QtGui.QFontInfo(w.font())
        img = QtGui.QImage(48, 32, QtGui.QImage.Format_ARGB32)
        img.fill(QtCore.Qt.transparent)
        w.render(img, QtCore.QPoint(), QtGui.QRegion(), QtWidgets.QWidget.DrawChildren)
        c = img.pixelColor(24, 24)
        return (c if c.alpha() == 255 else None), info, QtGui.QColor(w.palette().color(w.foregroundRole()))
    finally:
        w.deleteLater()


def make_theme():
    """Colours and font sizes matching the running FreeCAD theme."""
    pal = QtWidgets.QApplication.palette()
    try:
        pal = Gui.getMainWindow().palette()
    except Exception:
        pass
    win, txt = QtGui.QColor(pal.color(QtGui.QPalette.Window)), QtGui.QColor(pal.color(QtGui.QPalette.WindowText))
    base, accent = QtGui.QColor(pal.color(QtGui.QPalette.Base)), QtGui.QColor(pal.color(QtGui.QPalette.Highlight))
    font = QtGui.QFontInfo(QtWidgets.QApplication.font())
    try:
        mw = Gui.getMainWindow()
        bg, font, fg = _probe(QtWidgets.QLabel, mw)
        if bg is not None and abs(bg.lightness() - fg.lightness()) >= 80:
            win, txt = bg, fg          # stylesheet theme that paints its own backgrounds
        styled = _probe(QtWidgets.QLineEdit, mw)[0]
        if styled is not None:
            base = styled
    except Exception:
        pass
    if abs(txt.lightness() - win.lightness()) < 80:      # unreadable pair: fall back to contrast
        txt = QtGui.QColor("#f2f2f2" if win.lightness() < 128 else "#1a1a1a")
    try:
        themes = App.ParamGet("User parameter:BaseApp/Preferences/Themes")
        raw = themes.GetUnsigned("ThemeAccentColor1", 0)
        if raw:
            accent = QtGui.QColor((raw >> 24) & 255, (raw >> 16) & 255, (raw >> 8) & 255)
    except Exception:
        pass
    prefs = App.ParamGet(PREFS)
    px = font.pixelSize() if font.pixelSize() > 0 else 13
    scale = max(0.9, px / 12.0) * max(0.5, prefs.GetFloat("FontScale", 1.0))
    dark = win.lightness() < 128

    def mix(a, b, k):
        return QtGui.QColor(int(a.red() + (b.red() - a.red()) * k), int(a.green() + (b.green() - a.green()) * k),
                            int(a.blue() + (b.blue() - a.blue()) * k)).name()
    # a field colour is only usable when the text stays readable on it
    usable = abs(base.lightness() - win.lightness()) > 6 and abs(base.lightness() - txt.lightness()) >= 110
    field = base.name() if usable else mix(win, txt, 0.11)
    return dict(dark=dark, window=win.name(), text=txt.name(), s=scale, family=font.family(),
                card=mix(win, txt, 0.05), field=field, line=mix(win, txt, 0.22),
                muted=mix(win, txt, 0.6), wall=mix(win, txt, 0.3),
                accent=accent.name(), accentText="#ffffff" if accent.lightness() < 150 else "#101010",
                ok="#2e9e6b" if not dark else "#4cc38a", warn="#c98a12" if not dark else "#e6b043",
                bad="#d6453d" if not dark else "#f0736b")



# ------------------------------------------------------------------------------------------
class Bridge(QtCore.QObject):
    """Object exposed to QML (and used by the widget fallback) to drive one document object."""

    valuesChanged = QtCore.Signal()
    feedbackChanged = QtCore.Signal()
    stateChanged = QtCore.Signal()
    heightChanged = QtCore.Signal(float)

    def __init__(self, obj, parent=None):
        super().__init__(parent)
        self.obj = obj
        self.proxy = obj.Proxy
        self._error = ""
        self._hint = ""
        self._picking = ""
        self._observer = None
        self._closed = False
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(140)
        self._timer.timeout.connect(self.recompute)
        self._sections = self._make_sections()
        self._theme = self._make_theme()

    # -- schema ----------------------------------------------------------------------------
    def _make_sections(self):
        sections, index = [], {}
        for p in self.proxy.PARAMS:
            title = p.get("section", "")
            if title not in index:
                index[title] = dict(title=tr(title), params=[])
                sections.append(index[title])
            kind = p["kind"]
            index[title]["params"].append(dict(
                name=p["name"], label=tr(p.get("label", p["name"])), kind=kind,
                min=float(p.get("min", 0)), max=float(p.get("max", 100)), step=float(p.get("step", 1)),
                unit=p.get("unit", _UNITS.get(kind, "")), tip=tr(p.get("tip", "")),
                options=list(p.get("options", [])), optionLabels=[self._opt_label(o) for o in p.get("options", [])],
                decimals=0 if kind == "int" else 2))
        return sections

    @staticmethod
    def _opt_label(text):
        full = tr(text)
        if full != text:
            return full
        head, _, tail = text.partition(" ")
        return (tr(head) + " " + tail).strip() if tail else full

    def _make_theme(self):
        return make_theme()

    def alive(self):
        """False once the panel is closed or the edited object was deleted (e.g. by Cancel)."""
        if self._closed:
            return False
        try:
            return self.obj.Document is not None and self.obj.Name is not None
        except Exception:
            return False

    # -- properties read by QML --------------------------------------------------------------
    def _get_sections(self):
        return self._sections

    def _get_theme(self):
        return self._theme

    def _get_title(self):
        return tr(self.proxy.TITLE)

    def _get_subtitle(self):
        if not self.alive():
            return ""
        from .. import rules
        rule = rules.get_rule(self.obj.Document)
        if not hasattr(self.obj, "BaseFeature"):
            return self.obj.Label
        return "%s  ·  %s" % (rule.material, tr(rule.process))

    def _get_icon(self):
        return QtCore.QUrl.fromLocalFile(icon(self.proxy.ICON)).toString()

    def _get_actions(self):
        labels = {"auto": tr("Auto proportions"), "positions": tr("Pick positions"), "support": tr("Pick face"),
                  "clear": tr("Clear positions")}
        acts = list(self.proxy.ACTIONS)
        if getattr(self.obj, "Profile", None) is not None:
            acts = [a for a in acts if a not in ("positions", "support")]
        if "positions" in acts:
            acts.append("clear")
        return [dict(name=a, label=labels[a]) for a in acts]

    def _get_values(self):
        if not self.alive():
            return {}
        out = {}
        for p in self.proxy.PARAMS:
            try:
                v = val(self.obj, p["name"])
            except Exception:
                continue
            out[p["name"]] = v
        return out

    def _get_hidden(self):
        if not self.alive():
            return []
        out = []
        for p in self.proxy.PARAMS:
            when = p.get("when")
            try:
                if when is not None and not when(self.obj):
                    out.append(p["name"])
            except Exception:
                pass
        return out

    def _get_info(self):
        if not self.alive():
            return []
        try:
            return [dict(label=tr(i["label"]), value=i["value"], status=i.get("status", "none"),
                         gauge=float(i.get("gauge", -1))) for i in self.proxy.info(self.obj)]
        except Exception:
            return []

    def _get_diagram(self):
        if not self.alive():
            return None
        try:
            return self.proxy.diagram(self.obj)
        except Exception:
            return None

    def _get_reference(self):
        if not self.alive():
            return ""
        o, parts = self.obj, []
        if getattr(o, "Profile", None) is not None:
            parts.append("%s: %s" % (tr("Sketch"), o.Profile.Label))
        elif "Support" in o.PropertiesList and o.Support and o.Support[0]:
            parts.append("%s.%s" % (o.Support[0].Label, o.Support[1][0] if o.Support[1] else "?"))
        if "Positions" in o.PropertiesList and getattr(o, "Profile", None) is None and "positions" in self.proxy.ACTIONS:
            parts.append("%d %s" % (len(o.Positions), tr("positions")))
        return "  ·  ".join(parts)

    def _get_error(self):
        return self._error

    def _get_hint(self):
        return self._hint

    def _get_picking(self):
        return self._picking

    sections = QtCore.Property("QVariant", _get_sections, constant=True)
    theme = QtCore.Property("QVariant", _get_theme, constant=True)
    title = QtCore.Property(str, _get_title, constant=True)
    subtitle = QtCore.Property(str, _get_subtitle, constant=True)
    iconUrl = QtCore.Property(str, _get_icon, constant=True)
    actions = QtCore.Property("QVariant", _get_actions, constant=True)
    values = QtCore.Property("QVariant", _get_values, notify=valuesChanged)
    hidden = QtCore.Property("QVariant", _get_hidden, notify=valuesChanged)
    info = QtCore.Property("QVariant", _get_info, notify=feedbackChanged)
    diagram = QtCore.Property("QVariant", _get_diagram, notify=feedbackChanged)
    reference = QtCore.Property(str, _get_reference, notify=stateChanged)
    error = QtCore.Property(str, _get_error, notify=stateChanged)
    hint = QtCore.Property(str, _get_hint, notify=stateChanged)
    picking = QtCore.Property(str, _get_picking, notify=stateChanged)

    # -- slots -------------------------------------------------------------------------------
    @QtCore.Slot(float)
    def setContentHeight(self, h):
        self.heightChanged.emit(h)

    @QtCore.Slot(str, "QVariant")
    def setValue(self, name, value):
        if not self.alive():
            return
        spec = next((p for p in self.proxy.PARAMS if p["name"] == name), None)
        if spec is None:
            return
        kind = spec["kind"]
        try:
            if kind == "int":
                value = int(round(float(value)))
            elif kind == "bool":
                value = bool(value)
            elif kind == "enum":
                value = str(value)
            else:
                value = max(0.0, float(value)) if kind == "length" else float(value)
            if val(self.obj, name) == value:
                return
            setattr(self.obj, name, value)
        except Exception as exc:
            self._error = str(exc)
            self.stateChanged.emit()
            return
        self.valuesChanged.emit()
        self.feedbackChanged.emit()
        self._timer.start()

    @QtCore.Slot(str)
    def trigger(self, action):
        if not self.alive():
            return
        try:
            if action == "auto":
                wall = self.proxy.measured_wall(self.obj) if hasattr(self.proxy, "measured_wall") else None
                self.proxy.apply_defaults(self.obj, wall=wall)
            elif action == "clear":
                self.obj.Positions = []
            elif action in ("positions", "support"):
                self.set_picking("" if self._picking == action else action)
                return
        except Exception as exc:
            self._error = str(exc)
        self.refresh()
        self._timer.start()

    # -- picking -----------------------------------------------------------------------------
    def set_picking(self, mode):
        if self._observer is not None:
            Gui.Selection.removeObserver(self._observer)
            self._observer = None
        self._picking = mode
        self._hint = ""
        if self._closed:
            return
        if mode:
            self._hint = tr("Click on the model to add positions") if mode == "positions" \
                else tr("Click a planar face of the model")
            Gui.Selection.clearSelection()
            self._observer = _PickObserver(self)
            Gui.Selection.addObserver(self._observer)
        self.stateChanged.emit()

    def picked(self, point):
        if not self.alive() or not self._picking:
            return
        try:
            p = to_local(self.obj, point)
            if self._picking == "positions":
                self.obj.Positions = list(self.obj.Positions) + [p]
            elif self._picking == "support":
                q = set_support_from_point(self.obj, p)
                if "Positions" in self.obj.PropertiesList:
                    self.obj.Positions = [q]
                self.set_picking("")
            self._error = ""
        except Exception as exc:
            self._error = str(exc)
        self.refresh()
        self.recompute()

    # -- updates -----------------------------------------------------------------------------
    def refresh(self):
        if not self.alive():
            return
        self.valuesChanged.emit()
        self.feedbackChanged.emit()
        self.stateChanged.emit()

    def recompute(self):
        if not self.alive():
            return
        obj = self.obj
        if getattr(obj.Document, "Recomputing", False):
            self._timer.start()
            return
        try:
            obj.Document.recompute()
            self._error = getattr(self.proxy, "last_error", "") if "Invalid" in obj.State else ""
        except Exception as exc:
            self._error = str(exc)
        self.refresh()

    def stop(self):
        self._closed = True
        try:
            self._timer.stop()
            self.set_picking("")
        except RuntimeError:
            # the Qt side is already gone (panel closed): only the observer is left to drop
            if self._observer is not None:
                Gui.Selection.removeObserver(self._observer)
                self._observer = None


class _PickObserver:
    def __init__(self, bridge):
        self.bridge = bridge

    def addSelection(self, doc, obj, sub, pnt):
        if not sub or not self.bridge._picking:
            return
        point = tuple(pnt)
        # leave the selection callback before touching the document
        QtCore.QTimer.singleShot(0, lambda: (Gui.Selection.clearSelection(), self.bridge.picked(point)))


# ------------------------------------------------------------------------------------------
def _qml_widget(bridge):
    if QtQuickWidgets is None or not App.ParamGet(PREFS).GetBool("UseQml", True):
        return None
    try:
        view = QtQuickWidgets.QQuickWidget()
        view.setResizeMode(QtQuickWidgets.QQuickWidget.SizeRootObjectToView)
        view.setClearColor(QtGui.QColor(bridge.theme["window"]))
        view.rootContext().setContextProperty("bridge", bridge)
        view.setSource(QtCore.QUrl.fromLocalFile(os.path.join(QML, "TaskPanel.qml")))
        if view.status() != QtQuickWidgets.QQuickWidget.Ready:
            for err in view.errors():
                App.Console.PrintWarning("Plastic QML: %s\n" % err.toString())
            view.deleteLater()
            return None
    except Exception as exc:
        App.Console.PrintWarning("Plastic: QML panel unavailable (%s), using widgets\n" % exc)
        return None
    view.setMinimumWidth(int(260 * bridge.theme["s"]))
    # The bridge must outlive the QML scene: as a child of the view it is destroyed after the
    # root item, so bindings never see a null "bridge" while the panel closes.
    bridge.setParent(view)
    # Never resize from inside a QML binding: that re-enters the renderer in the middle of a
    # frame ("QQuickRenderControl: beginFrame() must be followed by endFrame()").
    pending = {"h": int(view.rootObject().property("contentHeight") or 400) + 2}
    timer = QtCore.QTimer(view)
    timer.setSingleShot(True)
    timer.setInterval(0)

    def apply():
        if view.height() != pending["h"]:
            view.setFixedHeight(pending["h"])

    def request(h):
        pending["h"] = int(h) + 2
        timer.start()
    timer.timeout.connect(apply)
    bridge.heightChanged.connect(request)
    view.setFixedHeight(pending["h"])
    return view


class _WidgetForm(QtWidgets.QWidget):
    """Qt Widgets fallback with the same content as the QML panel."""

    def __init__(self, bridge):
        super().__init__()
        self.bridge = bridge
        self.editors = {}
        lay = QtWidgets.QVBoxLayout(self)
        self.ref = QtWidgets.QLabel()
        self.err = QtWidgets.QLabel()
        self.err.setWordWrap(True)
        self.err.setStyleSheet("color:#e05a52")
        lay.addWidget(self.ref)
        row = QtWidgets.QHBoxLayout()
        for a in bridge.actions:
            b = QtWidgets.QPushButton(a["label"])
            b.clicked.connect(lambda _=False, n=a["name"]: bridge.trigger(n))
            row.addWidget(b)
        lay.addLayout(row)
        for sec in bridge.sections:
            box = QtWidgets.QGroupBox(sec["title"])
            form = QtWidgets.QFormLayout(box)
            for p in sec["params"]:
                w = self._editor(p)
                w.setToolTip(p["tip"])
                self.editors[p["name"]] = (p, w, form)
                form.addRow(p["label"], w)
            lay.addWidget(box)
        self.info = QtWidgets.QLabel()
        self.info.setTextFormat(QtCore.Qt.RichText)
        lay.addWidget(self.info)
        lay.addWidget(self.err)
        bridge.valuesChanged.connect(self.sync)
        bridge.feedbackChanged.connect(self.sync_info)
        bridge.stateChanged.connect(self.sync_info)
        self.sync()
        self.sync_info()

    def _editor(self, p):
        name, kind, b = p["name"], p["kind"], self.bridge
        if kind == "bool":
            w = QtWidgets.QCheckBox()
            w.toggled.connect(lambda v: b.setValue(name, v))
        elif kind == "enum":
            w = QtWidgets.QComboBox()
            for o, l in zip(p["options"], p["optionLabels"]):
                w.addItem(l, o)
            w.activated.connect(lambda i: b.setValue(name, w.itemData(i)))
        elif kind == "int":
            w = QtWidgets.QSpinBox()
            w.setRange(int(p["min"]), int(p["max"]))
            w.valueChanged.connect(lambda v: b.setValue(name, v))
        else:
            w = QtWidgets.QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(0.0 if kind != "float" else -1e6, 1e6)
            w.setSingleStep(p["step"])
            w.setSuffix(" " + p["unit"] if p["unit"] else "")
            w.valueChanged.connect(lambda v: b.setValue(name, v))
        return w

    def sync(self):
        values, hidden = self.bridge.values, self.bridge.hidden
        for name, (p, w, form) in self.editors.items():
            w.blockSignals(True)
            v = values.get(name)
            if p["kind"] == "bool":
                w.setChecked(bool(v))
            elif p["kind"] == "enum":
                w.setCurrentIndex(max(0, w.findData(v)))
            elif v is not None:
                w.setValue(v)
            w.blockSignals(False)
            form.setRowVisible(w, name not in hidden) if hasattr(form, "setRowVisible") else w.setVisible(name not in hidden)

    def sync_info(self):
        colors = {"ok": "#3fb27f", "warn": "#e0a030", "bad": "#e05a52"}
        rows = ["<tr><td>%s&nbsp;&nbsp;</td><td style='color:%s'><b>%s</b></td></tr>"
                % (i["label"], colors.get(i["status"], "inherit"), i["value"]) for i in self.bridge.info]
        self.info.setText("<table>%s</table>" % "".join(rows))
        self.ref.setText(self.bridge.hint or self.bridge.reference)
        self.err.setText(self.bridge.error)


class TaskPanel:
    def __init__(self, obj, created):
        self.obj = obj
        self.doc = obj.Document
        self.created = created
        self.bridge = Bridge(obj)
        self.form = _qml_widget(self.bridge) or _WidgetForm(self.bridge)
        self.is_qml = not isinstance(self.form, _WidgetForm)
        if not self.is_qml:
            self.bridge.setParent(self.form)
        self.form.setWindowTitle(tr(obj.Proxy.TITLE))
        self.form.setWindowIcon(QtGui.QIcon(icon(obj.Proxy.ICON)))
        self.bridge.recompute()
        acts = obj.Proxy.ACTIONS
        if "positions" in acts and getattr(obj, "Profile", None) is None and not obj.Positions:
            self.bridge.set_picking("positions")
        elif "support" in acts and getattr(obj, "Profile", None) is None and not (obj.Support and obj.Support[0]):
            self.bridge.set_picking("support")

    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def isAllowedAlterDocument(self):
        return True

    def _finish(self):
        try:
            Gui.ActiveDocument.resetEdit()
        except Exception:
            pass

    def accept(self):
        self.bridge.stop()
        self.doc.recompute()
        self.doc.commitTransaction()
        self._finish()
        return True

    def reject(self):
        self.bridge.stop()
        # abort before leaving edit mode: resetEdit() would commit the open transaction
        self.doc.abortTransaction()
        self._finish()
        self.doc.recompute()
        return True


def mark_new(obj):
    _new_objects.add((obj.Document.Name, obj.Name))


def show(obj):
    """Open the task panel for *obj* (called by the view provider's setEdit)."""
    key = (obj.Document.Name, obj.Name)
    created = key in _new_objects
    _new_objects.discard(key)
    if not created:
        obj.Document.openTransaction("Edit %s" % obj.Label)
    panel = TaskPanel(obj, created)
    Gui.Control.showDialog(panel)
    return panel
