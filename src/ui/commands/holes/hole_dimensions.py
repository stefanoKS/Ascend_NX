"""Callout segments on the first location of an already verified hole group."""

from core.frames import add, sub, mul, along
from PySide6.QtCore import QEvent
from ui.viewport.manipulator import Handle
from ui.commands.surfaces.surface_handles import SurfaceGrip


class HoleGrip(SurfaceGrip):
    """Reuse PartTask's focused linear grip for an axial hole dimension."""

    def title(self, key, default):
        return {"relief_width": "Relief diameter", "relief_depth": "Relief depth",
                "first_offset": "Rim offset", "half_angle": "Relief angle"}.get(key, default)

    def eventFilter(self, obj, event):
        # A focused callout can outlive an invalid intermediate keystroke.
        if event.type() in (QEvent.MouseButtonPress, QEvent.KeyPress) and obj in self.fields:
            self.focused = self.fields[obj]
            if self.focused in self.grips:
                self.select(self.focused)
        return super().eventFilter(obj, event)

    def sync(self, dims):
        self.reset()
        for key in ("depth", "head_depth", "step_depth", "relief_depth", "length"):
            if key not in dims:
                continue
            a, b = dims[key][:2]
            delta = sub(b, a)
            length = sum(i * i for i in delta) ** 0.5
            if length > 1e-7:
                self.grips[key] = Handle("translate", along(a, delta), length), 1


def locate(panel, model, q, dims):
    from machining.hole_cut import plan

    raw = panel.proposed
    members = plan(panel.kind, raw, q, model.frames, model.shapes, review=True, first_only=True)
    first = members[0].stations[0]
    last = members[-1].stations[0]
    plane = model.frames[raw["plane"]]
    axis = tuple(first.direction)
    radial = along((0, 0, 0), axis).x if raw.get("hole_direction") else plane.x
    origin = tuple(first.entry)
    dims.clear()

    def put(key, a, b, x, y):
        if key in raw and key in panel.fields and panel.form.isRowVisible(panel.fields[key]):
            dims[key] = (a, b, x, y)

    def n(k):
        return q.read(raw.get(k, 0), "length")

    def point(s, z, r=0):
        return add(add(tuple(s.entry), mul(axis, z)), mul(radial, r))

    def width(key, s, z, r, dx, dy):
        put(key, point(s, z, -r), point(s, z, r), dx, dy)

    width("diameter", last, last.seat, last.radius - n("clearance"), 0, -65)
    width("entry_diameter", first, first.seat, first.radius, -88, -77)
    if len(members) > 2:
        mid = members[1].stations[0]
        width("middle_diameter", mid, 0, mid.radius, -112, -10)
    width("head_diameter", first, 0, n("head_diameter") / 2, 98, -84)
    r = n("head_diameter") / 2
    put("head_depth", point(first, 0, r), point(first, n("head_depth"), r), 112, -27)
    if raw.get("head_plane"):
        z = along(origin, axis).local_point(model.frames[raw["head_plane"]].o)[2]
        put("head_offset", point(first, z, r), point(first, z + n("head_offset"), r), 124, -30)
    put("angle", origin, origin, 90, -125)
    put("taper", origin, origin, 86, -107)
    if raw.get("relief"):
        s = last if last.threads else first
        r = n("relief_width") / 2 if last.threads else n("head_diameter") / 2
        z = n("relief_depth")
        width("relief_width", s, z, r, -109, -104)
        put("relief_depth", point(s, 0, r), point(s, z, r), 128, -33)
        if raw.get("relief_chamfer"):
            put("first_offset", point(s, 0, r), point(s, 0, r + n("first_offset")), 22, -129)
    if raw.get("style") == "Stepped":
        r = n("step_diameter") / 2
        base = next(z for radius, z in first.rows if abs(radius - r) < 1e-7)
        width("step_diameter", first, base, r, -104, -116)
        put("step_depth", point(first, base, r), point(first, base + n("step_depth"), r), 120, 38)
    stop = last.shoulder + (last.tip if raw.get("depth_to") == "Tip" else 0)
    if raw.get("termination") == "Symmetric":
        offset = n("start_offset")
        level = add(plane.o, mul(axis, -offset))
        center = add(level, mul(plane.x, plane.local_point(origin)[0]))
        center = add(center, mul(plane.y, plane.local_point(origin)[1]))
        half = mul(axis, n("depth") / 2)
        put("depth", sub(center, half), add(center, half), 106, 64)
    else:
        tip = point(last, stop, last.radius)
        put("depth", sub(tip, mul(axis, n("depth"))), tip, 106, 64)
    if last.tip:
        at = point(last, last.shoulder + last.tip)
        put("tip_angle", at, at, 0, 119)
    if last.threads:
        t = last.threads[0]
        start = tuple(t.origin)
        end = add(start, mul(axis, t.length))
        put("pitch", start, add(start, mul(axis, t.pitch)), 110, 118)
        put("length", start, end, -90, 116)
        put("turns", start, end, -90, 116)
        put("pitch_multiplier", end, point(last, last.shoulder), 0, 121)
        if "starts" in raw and t.starts > 1:
            put("starts", start, start, -115, -48)
    if raw.get("x_plane") or raw.get("y_plane") or len(dims) < 5:
        pick = origin
        if raw.get("hole_direction") and "x" in raw:
            from machining.holes import locations
            from machining.hole_options import profile
            pick = plane.point(locations(profile(panel.kind, raw), q, model.frames, model.shapes,
                                         spatial=True)[0])
        put("x", sub(pick, mul(plane.x, n("x"))), pick, -56, 66)
        put("y", sub(pick, mul(plane.y, n("y"))), pick, -125, 30)
    for key, s, z, r, dx, dy in (
        ("start_chamfer", first, 0, first.rows[0][0], -149, -3),
        ("end_chamfer", last, last.shoulder, last.rows[-2][0], 144, 8),
    ):
        if n(key) > 0:
            put(key, point(s, z, r), point(s, z, r - n(key)), dx, dy)
