"""Find enclosed regions under a pointer before the user commits to a source.

An automatically suggested sketch is not a selection. Restrict an explicit
section to its own inputs. With no such choice, consider each visible section
separately, never combining unrelated sketches or deciding ties by tree order.
"""

from itertools import product
from math import hypot

import Part
from PySide6.QtCore import QPointF

from core.frames import dot, sub
from modeling.extents.limits_wall import prepare_regions
from modeling.sections import TOL
from ui.commands.modeling.primitive_tasks import plane_point
from ui.selection.quick_gestures import projection_context
from .extent_hover import Hover


def locate(view, pos, plane, profile, hover=None):
    """Project a pixel in the Work Part. A click repeats the exact query."""
    x, y, _ = plane_point(view, pos, plane)
    witness = plane.point((x, y, 0))
    clip = view.clip
    if clip and dot(sub(witness, clip.origin), clip.normal) > TOL:
        raise ValueError("That region is clipped. Pick inside the visible section.")
    uncertainty = TOL
    for dx, dy in ((-.5, -.5), (-.5, .5), (.5, -.5), (.5, .5)):
        corner = QPointF(pos.x() + dx, pos.y() + dy)
        u, v, _ = plane_point(view, corner, plane)
        uncertainty = max(uncertainty, hypot(x-u, y-v))
    cell = (hover.at(witness, uncertainty) if hover is not None
            else profile.pick(witness, tolerance=uncertainty))
    return cell, x, y


def curve_sources(p):
    """Find Work Part curves once per scene. Filters are checked at the pointer."""
    w = p.window
    refs = p.fields["section"]
    for i in range(refs.count()):
        uid = refs.itemData(i)
        item = w.scene_ids.get(uid)
        if (not item or uid not in p.eligible or item.get("path") != p.d.work
                or not item.get("pickable", True) or item.get("context")
                or item.get("preview")):
            continue
        shape = item["shape"]
        if not shape.Faces and shape.Edges:
            yield uid


class InteriorSearch:
    """One pick session. Build an exact partition only near its projected box."""

    def __init__(self, picker, sources):
        self.picker = picker
        self.scene = picker.p.window.scene_ids
        self.sources = sources
        self.inputs = picker.selection_inputs()
        self.profiles = {}
        self.boxes = {}
        self.outlines = {}
        self.projection = None

    def nearby(self, pos):
        p = self.picker.p
        v = p.window.view
        if self.scene is not p.window.scene_ids:
            self.scene = p.window.scene_ids
            self.sources = tuple(curve_sources(p))
            self.projection = None
        projection = projection_context(v)
        if self.projection != projection:
            self.projection = projection
            self.outlines.clear()
            for uid in self.sources:
                if uid not in self.boxes:
                    b = p.d.active.shapes[uid].BoundBox
                    self.boxes[uid] = tuple(product((b.XMin, b.XMax), (b.YMin, b.YMax),
                                                    (b.ZMin, b.ZMax)))
                points = [v.project(xyz) for xyz in self.boxes[uid]]
                self.outlines[uid] = (min(q.x() for q in points), max(q.x() for q in points),
                                      min(q.y() for q in points), max(q.y() for q in points))
        x, y = pos.x(), pos.y()
        for uid, (left, right, top, bottom) in self.outlines.items():
            if left-1 <= x <= right+1 and top-1 <= y <= bottom+1:
                item = self.scene.get(uid)
                if item and item.get("pickable", True) and p.window.selection.accepts(uid):
                    yield uid

    def profile(self, uid):
        from .extent_options import _support

        if uid not in self.profiles:
            self.picker.reading_parameters = True
            try:
                plane, shape = _support(self.picker.p, uid)
                profile = prepare_regions(shape, plane)
                self.profiles[uid] = plane, profile, Hover(profile)
            except (ValueError, KeyError, Part.OCCError, RuntimeError):
                # Open paths and non-planar features remain selectable by
                # their edges. They have no interior to offer for this pick.
                self.profiles[uid] = None
            finally:
                self.picker.reading_parameters = False
        return self.profiles[uid]

    def find(self, pos):
        p = self.picker.p
        if self.inputs != self.picker.selection_inputs():
            raise ValueError("Section members changed. Cancel this pick and start again.")
        hits = {}
        if p.window.view.pick_filter not in ("all", "curve", "feature"):
            return hits
        for uid in self.nearby(pos):
            prepared = self.profile(uid)
            if prepared:
                plane, profile, hover = prepared
                try:
                    cell, _, _ = locate(p.window.view, pos, plane, profile, hover)
                except ValueError:
                    continue
                if cell is not None:
                    hits[uid] = profile, cell
        return hits

    def select(self, uid, pos):
        picker = self.picker
        p = picker.p
        try:
            picker.fresh()
            if (picker.search is not self or not picker.running or p.active != "region_pick"
                    or uid not in self.find(pos)):
                raise ValueError("The region selection changed. Pick again.")
            # Bind the real source, then use the usual exact click path and
            # command validation. The hover candidate itself is never saved.
            picker.prepare(uid)
            picker.apply_point(pos)
        except (KeyError, ValueError) as exc:
            picker.message(str(exc))
