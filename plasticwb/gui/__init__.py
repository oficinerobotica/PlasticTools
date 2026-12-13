# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""GUI side of PlasticTools (commands, task panel, view providers)."""

import os

from .. import ICONS, ROOT, icon

QML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")

__all__ = ["ICONS", "QML", "ROOT", "icon"]
