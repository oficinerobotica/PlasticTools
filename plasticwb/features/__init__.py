# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Parametric Plastic features (importable without the GUI)."""

from .boss import Boss
from .lip import Groove, Lip
from .rib import RibNetwork
from .snap import SnapHook, SnapSlot

__all__ = ["Boss", "SnapHook", "SnapSlot", "RibNetwork", "Lip", "Groove"]
