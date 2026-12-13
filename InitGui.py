# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""PlasticTools workbench: plastic part design helpers for Part Design."""
# FreeCAD runs this file with separate global and local namespaces: the
# methods below import what they need themselves.

import FreeCAD as App
import FreeCADGui as Gui


class PlasticWorkbench(Gui.Workbench):
    """Bosses, snap-fits, ribs, lip and groove for plastic parts."""

    def __init__(self):
        from plasticwb import icon
        from plasticwb.i18n import tr
        self.__class__.MenuText = "Plastic"
        self.__class__.ToolTip = tr("Plastic part design helpers")
        self.__class__.Icon = icon("Plastic")

    def Initialize(self):
        """Executed once, the first time the workbench is activated."""
        from plasticwb.gui import commands
        commands.register()
        self.appendToolbar("Plastic", commands.NAMES)
        self.appendMenu("Plastic", commands.NAMES)
        # the essential Part Design tools, so a shell can be prepared without leaving the workbench
        try:
            import PartDesignGui  # noqa: F401  (registers the PartDesign commands)
            self.appendToolbar("Plastic Body", ["PartDesign_Body", "PartDesign_NewSketch", "PartDesign_Pad",
                                                "PartDesign_Pocket", "PartDesign_Revolution",
                                                "PartDesign_Thickness", "PartDesign_Fillet",
                                                "PartDesign_Chamfer", "PartDesign_Draft"])
        except Exception as exc:
            App.Console.PrintLog("Plastic: Part Design tools not added (%s)\n" % exc)

    def GetClassName(self):
        """Mandatory for a workbench written in Python."""
        return "Gui::PythonWorkbench"


class PlasticManipulator:
    """Adds the Plastic tools to the Part Design workbench (menu + toolbar)."""

    def modifyMenuBar(self):
        from plasticwb.gui import commands
        return [{"append": n, "menuItem": "PartDesign_Boolean"} for n in commands.NAMES]

    def modifyToolBars(self):
        from plasticwb.gui import commands
        return [{"append": n, "toolBar": "Part Design Dress-Up Features"} for n in commands.NAMES[1:]]


# NOTE: InitGui.py is exec'd by FreeCAD: keep the setup at top level (functions defined here
# cannot see the other names of this file).
from plasticwb.gui import commands as _plastic_commands

_plastic_commands.register()
Gui.addWorkbench(PlasticWorkbench())
if App.ParamGet("User parameter:BaseApp/Preferences/Mod/Plastic").GetBool("ShowInPartDesign", True):
    try:
        Gui.addWorkbenchManipulator(PlasticManipulator())
    except Exception as _exc:
        App.Console.PrintLog("Plastic: Part Design integration unavailable (%s)\n" % _exc)
