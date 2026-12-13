# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""View provider proxy shared by all Plastic objects."""

import FreeCADGui as Gui

from . import icon


class ViewProviderPlastic:
    def __init__(self, vobj):
        vobj.Proxy = self
        self.Object = vobj.Object

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        proxy = getattr(self.Object, "Proxy", None)
        return icon(getattr(proxy, "ICON", "Plastic"))

    def claimChildren(self):
        profile = getattr(self.Object, "Profile", None)
        return [profile] if profile is not None else []

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        from . import panel
        panel.show(vobj.Object)
        return True

    def unsetEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        Gui.Control.closeDialog()
        return True

    def doubleClicked(self, vobj):
        if Gui.Control.activeDialog():
            return True
        Gui.ActiveDocument.setEdit(vobj.Object.Name, 0)
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps
    __setstate__ = loads


def attach(obj):
    ViewProviderPlastic(obj.ViewObject)
