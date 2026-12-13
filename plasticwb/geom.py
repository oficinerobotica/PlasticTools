# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Geometry helpers shared by the Plastic features (no GUI imports)."""

import math

import FreeCAD as App
import Part

V = App.Vector
TOL = 1e-6


def frame(origin, z, angle=0.0, xhint=None):
    """Placement with local Z along *z*, a deterministic X, rotated by *angle* (deg) about Z."""
    z = V(z)
    z.normalize()
    cands = ([V(xhint)] if xhint is not None else []) + [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)]
    x = None
    for c in cands:
        x = c - z * c.dot(z)
        if x.Length > 1e-3:
            break
    x.normalize()
    y = z.cross(x)
    m = App.Matrix(x.x, y.x, z.x, origin.x,
                   x.y, y.y, z.y, origin.y,
                   x.z, y.z, z.z, origin.z,
                   0, 0, 0, 1)
    pl = App.Placement(m)
    if angle:
        pl = pl.multiply(App.Placement(V(), App.Rotation(V(0, 0, 1), angle)))
    return pl


def nearest_face(shape, p):
    """Return (index, face, point_on_face, outward_normal) of the face of *shape* closest to *p*."""
    vtx = Part.Vertex(p)
    best = None
    for i, f in enumerate(shape.Faces):
        if best is not None:
            bb = f.BoundBox
            bb.enlarge(best[0] + TOL)
            if not bb.isInside(p):
                continue
        try:
            d, pts, _ = f.distToShape(vtx)
        except Exception:
            continue
        if best is None or d < best[0] - 1e-9:
            best = (d, i, f, pts[0][0])
    if best is None:
        raise RuntimeError("no face found on the base shape")
    _, i, f, q = best
    u, v = f.Surface.parameter(q)
    n = f.normalAt(u, v)
    return i, f, q, n


def probe(base, p, d, lmax):
    """Free distance from *p* along *d* before hitting *base*.

    Returns 0 when *p* is inside the material and None when nothing is hit within *lmax*.
    """
    seg = Part.makeLine(p, p + d * lmax)
    try:
        free = seg.cut(base)
    except Exception:
        return None
    for e in free.Edges:
        a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
        if min(a.distanceToPoint(p), b.distanceToPoint(p)) < 1e-5:
            return None if e.Length > lmax - 1e-5 else e.Length
    return 0.0


def wall_at(base, p, n, lmax=None):
    """Local wall thickness below the surface point *p* (outward normal *n*)."""
    if lmax is None:
        lmax = base.BoundBox.DiagonalLength + 1.0
    seg = Part.makeLine(p + n * 1e-4, p - n * lmax)
    try:
        inside = seg.common(base)
    except Exception:
        return None
    best = None
    for e in inside.Edges:
        a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
        d = min(a.distanceToPoint(p), b.distanceToPoint(p))
        if d < 1e-3 and (best is None or e.Length < best):
            best = e.Length
    return best


def fuse_all(shapes):
    shapes = [s for s in shapes if s is not None and not s.isNull()]
    if not shapes:
        return None
    if len(shapes) == 1:
        return shapes[0]
    return shapes[0].fuse(shapes[1:])


def trim_keep(tool, base, keep_points=(), touch=None):
    """'Up to next' trimming: remove *base* from *tool* and keep only the pieces that
    contain one of *keep_points* (or touch the shape *touch*)."""
    cut = tool.cut(base)
    kept = []
    for s in cut.Solids:
        ok = False
        for p in keep_points:
            if s.BoundBox.isInside(p) and s.isInside(p, 1e-4, True):
                ok = True
                break
        if not ok and touch is not None:
            try:
                ok = s.distToShape(touch)[0] < 1e-4
            except Exception:
                ok = False
        if ok:
            kept.append(s)
    if not kept:
        return None
    return kept[0] if len(kept) == 1 else Part.makeCompound(kept)


def prism(points, direction):
    """Extrude the closed planar polygon *points* along *direction*."""
    wire = Part.makePolygon(list(points) + [points[0]])
    return Part.Face(wire).extrude(direction)


def revolve_profile(rz, placement=None):
    """Solid of revolution about local Z from a closed (r, z) polygon."""
    pts = [V(r, 0, z) for r, z in rz]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    solid = face.revolve(V(0, 0, 0), V(0, 0, 1), 360)
    if placement is not None:
        solid.Placement = placement
    return solid


def single_solid(shape):
    solids = shape.Solids
    if not solids:
        raise RuntimeError("the result is not a solid")
    if len(solids) > 1:
        raise RuntimeError("the result would be split into %d separate solids" % len(solids))
    return solids[0]


def deg(a):
    return math.radians(a)
