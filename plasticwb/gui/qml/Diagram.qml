// SPDX-License-Identifier: LGPL-2.1-or-later
// Copyright (c) 2026 OficineRobotica
// Live cross-section of the feature, drawn from bridge.diagram:
//   { shapes: [{role, pts:[[x,y],...]}], dims: [{a:[x,y], b:[x,y], text, off}] }
import QtQuick

Canvas {
    id: cv
    property var th
    property var d: bridge.diagram
    onDChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        var ctx = getContext("2d")
        ctx.reset()
        if (!d || !d.shapes) return
        var minx = 1e9, miny = 1e9, maxx = -1e9, maxy = -1e9, i, j
        for (i = 0; i < d.shapes.length; ++i)
            for (j = 0; j < d.shapes[i].pts.length; ++j) {
                var q = d.shapes[i].pts[j]
                minx = Math.min(minx, q[0]); maxx = Math.max(maxx, q[0])
                miny = Math.min(miny, q[1]); maxy = Math.max(maxy, q[1])
            }
        var mx = 38 * th.s, my = 22 * th.s
        var s = Math.min((width - 2 * mx) / Math.max(1e-6, maxx - minx), (height - 2 * my) / Math.max(1e-6, maxy - miny))
        var ox = (width - (maxx - minx) * s) / 2, oy = (height - (maxy - miny) * s) / 2
        function X(x) { return ox + (x - minx) * s }
        function Y(y) { return height - oy - (y - miny) * s }

        for (i = 0; i < d.shapes.length; ++i) {
            var sh = d.shapes[i]
            ctx.beginPath()
            for (j = 0; j < sh.pts.length; ++j) {
                if (j === 0) ctx.moveTo(X(sh.pts[j][0]), Y(sh.pts[j][1]))
                else ctx.lineTo(X(sh.pts[j][0]), Y(sh.pts[j][1]))
            }
            ctx.closePath()
            ctx.lineWidth = 1.2
            if (sh.role === "wall") { ctx.fillStyle = th.wall; ctx.fill() }
            else if (sh.role === "part") { ctx.fillStyle = th.accent; ctx.fill() }
            else if (sh.role === "soft") { ctx.globalAlpha = 0.45; ctx.fillStyle = th.accent; ctx.fill(); ctx.globalAlpha = 1 }
            else if (sh.role === "void") { ctx.fillStyle = th.card; ctx.fill(); ctx.strokeStyle = th.muted; ctx.stroke() }
            else if (sh.role === "ghost") { ctx.strokeStyle = th.accent; ctx.stroke() }
        }

        if (!d.dims) return
        ctx.font = Math.round(11 * th.s) + "px \"" + th.family + "\""
        ctx.fillStyle = th.text
        ctx.strokeStyle = th.muted
        ctx.lineWidth = 1
        for (i = 0; i < d.dims.length; ++i) {
            var dm = d.dims[i]
            var ax = X(dm.a[0]), ay = Y(dm.a[1]), bx = X(dm.b[0]), by = Y(dm.b[1])
            var horizontal = Math.abs(ay - by) < Math.abs(ax - bx)
            var k = 9
            if (horizontal) { var yy = ay - (dm.off >= 0 ? k : -k); ay = yy; by = yy }
            else { var xx = ax + (ax > width / 2 ? k : -k); ax = xx; bx = xx }
            ctx.beginPath()
            ctx.moveTo(ax, ay); ctx.lineTo(bx, by)
            if (horizontal) { ctx.moveTo(ax, ay - 3); ctx.lineTo(ax, ay + 3); ctx.moveTo(bx, by - 3); ctx.lineTo(bx, by + 3) }
            else { ctx.moveTo(ax - 3, ay); ctx.lineTo(ax + 3, ay); ctx.moveTo(bx - 3, by); ctx.lineTo(bx + 3, by) }
            ctx.stroke()
            var tw = ctx.measureText(dm.text).width
            if (horizontal && tw > Math.abs(bx - ax) - 2) ctx.fillText(dm.text, Math.max(ax, bx) + 5, ay + 3)
            else if (horizontal) ctx.fillText(dm.text, (ax + bx) / 2 - tw / 2, dm.off >= 0 ? ay - 4 : ay + 12)
            else ctx.fillText(dm.text, ax > width / 2 ? ax + 5 : ax - tw - 5, (ay + by) / 2 + 3)
        }
    }
}
