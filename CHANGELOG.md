# Changelog

## PlasticTools 0.1.3

First version in its own repository, laid out like ScanLab and ShowRoom.

Tools
- Plastic rule: material and process (injection molding, FDM, resin or
  SLS) that give the nominal wall, draft, rib ratio, clearance and
  allowable strain the other tools start from.
- Mounting boss: screw or heat-set insert boss with presets, draft,
  lead-in chamfer and gussets, placed on faces or from sketch points, grown
  until it meets the wall (curved walls too).
- Snap hook and snap slot: cantilever snap-fit sized from the measured
  wall, with a live strain check, deflection and mating force; tapered
  beam and releasable head. The slot is sized from the hook plus clearance.
- Rib network: ribs from a sketch, or lines, grid or radial spokes on a
  face, extended to the walls, with draft.
- Lip and groove along the parting edge of two half shells.
- QML task panels with live cross-sections, in English and Italian; the
  tools are also added to Part Design's dress-up toolbar and menu.

Repository
- The Addon Manager name is PlasticTools; the workbench is still
  "Plastic", and its preferences stay under `Mod/Plastic`.
- Icons moved to `resources/icons/`, tests to `tests/freecad/`
  (`check_document.py`, `check_gui.py`); full LGPL-2.1 text in `LICENSE`.
