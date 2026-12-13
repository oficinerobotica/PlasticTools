# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""PlasticTools: plastic part design helpers for FreeCAD's Part Design.

Packages and modules:

* ``rules``: material and process presets, the document's Plastic rule;
* ``geom``: geometry helpers shared by the features;
* ``features``: the Part Design features (FeaturePython), importable
  without the GUI so documents open headless;
* ``gui``: commands, view providers and the QML task panel.

The package keeps the name ``plasticwb``: saved documents refer to it.
"""

import os

from .version import __version__

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(ROOT, "resources", "icons")

__all__ = ["ICONS", "ROOT", "__version__", "icon"]


def icon(name):
    """Path of ``resources/icons/<name>.svg``, as FreeCAD wants it."""
    return os.path.join(ICONS, name + ".svg")
