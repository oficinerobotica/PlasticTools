# PlasticTools

Plastic part design helpers for FreeCAD, for injection molding and 3D
printing. Every tool creates a real, parametric
Part Design feature inside the active Body and opens in the task panel, like Pad or Pocket.

Target: FreeCAD 26.3 (also runs on 1.1).

## Tools

| Tool | What it does |
| --- | --- |
| **Plastic rule** | Material + process (injection molding, FDM, resin/SLS). Sets nominal wall, draft, rib ratio, clearance, allowable strain. The other tools take their defaults from it. |
| **Mounting boss** | Screw / heat-set insert boss with presets, draft, lead-in chamfer and gussets. Place it by clicking faces or from sketch points; it grows until it meets the wall, curved walls included. |
| **Snap hook** | Cantilever snap-fit sized from the measured wall thickness. Live strain check against the material limit, deflection and mating force. Tapered beam and releasable head supported. |
| **Snap slot** | Window / pocket for a hook, sized from the hook plus clearance. |
| **Rib network** | Ribs from a sketch, or generated as lines, grid or radial spokes on a face. Extended to the walls, with draft and root thickness as a fraction of the wall. |
| **Lip** / **Groove** | Male / female step along the parting edge of two half shells, with clearance. |

"Auto proportions" in each panel measures the wall under the picked point and re-applies the rule.

## Install

Requires FreeCAD 1.1 or newer (tested on 26.3) and nothing else.

Clone or unzip the repository into FreeCAD's `Mod` folder (shown by
`App.getUserAppDataDir()` in the Python console, plus `Mod/`), or link it
there:

```sh
ln -s ~/Progetti/PlasticTools ~/.local/share/FreeCAD/v26-3/Mod/PlasticTools
```

Restart FreeCAD and pick **Plastic** in the workbench list.

## Use

1. Model the shell in Part Design (Pad + Thickness, etc.).
2. Optional: **Plastic rule** to pick material and process.
3. Click a face where the feature goes (or select a sketch), then run the tool.
   With nothing selected the panel starts in pick mode.
4. Adjust in the panel; the model updates live. OK commits, Cancel removes the feature.
5. Double-click the feature in the tree to edit it later.

The tools are in the **Plastic** workbench and are also appended to the Part Design
dress-up toolbar and menu.

## Preferences

Under `Tools > Edit parameters > BaseApp/Preferences/Mod/Plastic`:

- `UseQml` (bool, default true): set false to use the plain Qt Widgets panel.
- `FontScale` (float, default 1.0): extra zoom of the QML panel. Its size and colours follow the FreeCAD font and theme.
- `ShowInPartDesign` (bool, default true): add the tools to the Part Design workbench.

The interface follows the FreeCAD language for English and Italian.

## Known limits (0.1)

- Positions picked on faces are stored as points and re-snapped to the nearest face on recompute;
  use sketch points when the position must follow the model parametrically.
- Lip / groove need a planar rim face.
- Ribs along curved sketch edges have constant thickness (no draft) and are not extended at the ends.
- Only cantilever snap-fits; annular and torsion types are not implemented yet.
- Material data and fastener presets are indicative. Check the datasheet of your grade, screw or insert.
- FreeCAD weekly builds from 2026-09-16 until the fix of FreeCAD PR #33163 crash when any
  Python Part Design feature is created. The 26.3 release includes the fix.

## Development

```
Init.py, InitGui.py  FreeCAD entry points: workbench, Part Design menus
plasticwb/rules.py   materials and processes, the document's Plastic rule
plasticwb/geom.py    geometry helpers shared by the features
plasticwb/features/  Part Design features (FeaturePython), no GUI
plasticwb/gui/       commands, view providers, task panel and its QML
plasticwb/i18n.py    the Italian translation of the interface
resources/icons/     toolbar and tree icons
tests/freecad/       checks inside FreeCAD
```

The package is called `plasticwb`, not `plastictools`: saved documents
refer to its modules by name.

Checks, from the repository folder:

```sh
freecadcmd tests/freecad/check_document.py
QT_QUICK_BACKEND=software freecad tests/freecad/check_gui.py
```

`check_document.py` builds a box and a bowl shell, runs every feature on
them, saves and reopens the document. `check_gui.py` needs PlasticTools in
the `Mod` folder: it runs every command through its task panel and saves a
screenshot of each panel, with its log, in `$PLASTIC_SHOTS` (default
`/tmp/plastic_shots`).

## License

LGPL-2.1-or-later, see `LICENSE`.
