# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Material / process presets and the document-level 'Plastic rule' object."""

import FreeCAD as App

from .i18n import tr

# Indicative values for preliminary design only: E [MPa], short-term allowable strain,
# friction coefficient plastic/plastic. Always check the datasheet of the actual grade.
MATERIALS = {
    "ABS":  {"E": 2200.0, "strain": 0.025, "mu": 0.50},
    "ASA":  {"E": 2200.0, "strain": 0.025, "mu": 0.50},
    "PC":   {"E": 2350.0, "strain": 0.040, "mu": 0.45},
    "PC-ABS": {"E": 2300.0, "strain": 0.030, "mu": 0.45},
    "PA6":  {"E": 1500.0, "strain": 0.040, "mu": 0.30},
    "PP":   {"E": 1400.0, "strain": 0.060, "mu": 0.30},
    "POM":  {"E": 2800.0, "strain": 0.050, "mu": 0.25},
    "PETG": {"E": 2000.0, "strain": 0.030, "mu": 0.40},
    "PLA":  {"E": 3300.0, "strain": 0.015, "mu": 0.40},
}

PROCESSES = {
    "Injection molding":   {"wall": 2.0, "draft": 1.0, "rib": 0.55, "clearance": 0.10},
    "FDM 3D printing":     {"wall": 2.0, "draft": 0.0, "rib": 0.60, "clearance": 0.20},
    "Resin / SLS printing": {"wall": 2.0, "draft": 0.0, "rib": 0.60, "clearance": 0.15},
}

RULE_NAME = "PlasticRule"


class Rule:
    """Plain snapshot of the rule values used by the features."""

    def __init__(self, material="ABS", process="Injection molding"):
        m, p = MATERIALS[material], PROCESSES[process]
        self.material = material
        self.process = process
        self.wall = p["wall"]
        self.draft = p["draft"]
        self.rib_ratio = p["rib"]
        self.clearance = p["clearance"]
        self.strain = m["strain"]
        self.modulus = m["E"]
        self.friction = m["mu"]


def get_rule(doc):
    """Rule of *doc* (from its PlasticRule object when present, defaults otherwise)."""
    rule = Rule()
    obj = find_rule_object(doc)
    if obj is not None:
        try:
            rule.material = obj.Material
            rule.process = obj.Process
            rule.wall = obj.WallThickness.Value
            rule.draft = obj.DraftAngle.Value
            rule.rib_ratio = obj.RibRatio
            rule.clearance = obj.Clearance.Value
            rule.strain = obj.AllowableStrain / 100.0
            rule.modulus = obj.Modulus
            rule.friction = obj.Friction
        except Exception:
            pass
    return rule


def find_rule_object(doc):
    if doc is None:
        return None
    for o in doc.Objects:
        if getattr(getattr(o, "Proxy", None), "Type", "") == "PlasticRule":
            return o
    return None


class PlasticRule:
    """App::FeaturePython proxy holding the material/process rule of a document."""

    TITLE = "Plastic rule"
    ICON = "Plastic_Rule"
    PARAMS = [
        dict(name="Material", kind="enum", options=list(MATERIALS), default="ABS",
             label="Material", section="Material and process"),
        dict(name="Process", kind="enum", options=list(PROCESSES), default="Injection molding",
             label="Process", section="Material and process"),
        dict(name="WallThickness", kind="length", default=2.0, min=0.4, max=6.0, step=0.1,
             label="Nominal wall", section="Rule"),
        dict(name="DraftAngle", kind="angle", default=1.0, min=0.0, max=5.0, step=0.25,
             label="Draft angle", section="Rule"),
        dict(name="RibRatio", kind="float", default=0.55, min=0.3, max=1.0, step=0.05,
             label="Rib ratio", section="Rule",
             tip="Rib root thickness as a fraction of the wall (0.5-0.6 avoids sink marks)"),
        dict(name="Clearance", kind="length", default=0.1, min=0.0, max=0.6, step=0.05,
             label="Clearance", section="Rule", tip="Clearance between mating parts"),
        dict(name="AllowableStrain", kind="float", default=2.5, min=0.5, max=10.0, step=0.1, unit="%",
             label="Allowable strain", section="Mechanical data",
             tip="Short-term allowable strain used to size snap-fits (indicative, check the datasheet)"),
        dict(name="Modulus", kind="float", default=2200.0, min=200.0, max=10000.0, step=50.0, unit="MPa",
             label="Elastic modulus", section="Mechanical data"),
        dict(name="Friction", kind="float", default=0.5, min=0.05, max=1.0, step=0.05,
             label="Friction coefficient", section="Mechanical data"),
    ]
    ACTIONS = []

    def __init__(self, obj):
        self.Type = "PlasticRule"
        obj.Proxy = self
        from .features.base import ensure_properties
        ensure_properties(obj, self.PARAMS, "Plastic")

    def onDocumentRestored(self, obj):
        from .features.base import ensure_properties
        ensure_properties(obj, self.PARAMS, "Plastic")

    def onChanged(self, obj, prop):
        if getattr(self, "_busy", False) or "Restore" in obj.State:
            return
        if prop not in ("Material", "Process"):
            return
        self._busy = True
        try:
            if prop == "Material" and obj.Material in MATERIALS and hasattr(obj, "Friction"):
                m = MATERIALS[obj.Material]
                obj.AllowableStrain = m["strain"] * 100.0
                obj.Modulus = m["E"]
                obj.Friction = m["mu"]
            if prop == "Process" and obj.Process in PROCESSES and hasattr(obj, "Clearance"):
                p = PROCESSES[obj.Process]
                obj.WallThickness = p["wall"]
                obj.DraftAngle = p["draft"]
                obj.RibRatio = p["rib"]
                obj.Clearance = p["clearance"]
        finally:
            self._busy = False

    def execute(self, obj):
        pass

    def info(self, obj):
        return []

    def diagram(self, obj):
        return None

    def dumps(self):
        return {"Type": "PlasticRule"}

    def loads(self, state):
        self.Type = "PlasticRule"

    __getstate__ = dumps
    __setstate__ = loads


def make_rule(doc):
    obj = find_rule_object(doc)
    if obj is None:
        obj = doc.addObject("App::FeaturePython", RULE_NAME)
        obj.Label = tr("Plastic rule")
        PlasticRule(obj)
    return obj
