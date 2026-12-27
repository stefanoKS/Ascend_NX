"""Section picking for the active Extrude or Revolve panel.

arm_boundary(p) requests one planar face's complete boundary.
arm_region(p) replaces the active cell, asking for a source first if empty.
add_region(p) toggles one cell on the same profile. start_region(p) requests
a fresh source. All three are one-click operations after choosing the source.
Both stages use p.active == "region_pick". cancel_region(p) restores the
unchanged inputs. hover_region(p, pos) takes viewport-local Qt coordinates
or None to clear. A scoped event filter supplies this automatically.
take(p, uid) and place(p, pos) consume navigator and viewport picks.
"""

import Part
from PySide6.QtCore import QEvent, QObject, QSignalBlocker

from core.feature_inputs import section_center, section_plane
from core.units import UNITS
from modeling.limits import profile_source
from modeling.extents.limits_wall import prepare_regions
from modeling.extents.region_guard import capture
from modeling.sections import TOL
from .extent_hover import Hover
from .region_sources import InteriorSearch, curve_sources, locate

PICK_INSIDE = "Pick inside the required region, away from its boundaries"


def notes(args):
    region = args.get("region")
    if region in ("Inside point", "Datum point"):
        if args.get("region_points"):
            yield f"{1 + len(args['region_points'])} cells. Shared edges disappear from the perimeter."
        else:
            yield "The picked area stops at the next boundary. Islands inside it remain holes."
    elif region == "Outer only":
        yield "Interior loops are ignored."
    mode = args.get("offset_mode")
    if mode == "Symmetric":
        yield "Half of the total thickness lies on each side of every profile."
    elif mode == "Symmetric per side":
        yield "End offset is the distance on each side of the section."
    elif args.get("offset_follows_vector"):
        if args.get("reverse_section"):
            yield "Viewed from the extrusion arrow tip, positive offsets go left on open paths and inward on loops."
        else:
            yield "Viewed from the extrusion arrow tip, positive offsets go right on open paths and outward on loops."
    elif args.get("reverse_section"):
        yield "Positive distances go inward on loops and right along open paths."
    elif mode in ("Two offsets", "Two-Sided", "Single-Sided"):
        yield "Positive distances go outward on closed profiles and left along open paths."
    elif args.get("section_offset"):
        yield "A positive offset expands a closed profile."
    draft = args.get("draft_from", "Section")
    if args.get("draft_sense") == "Inward" and (args.get("draft_angle") or args.get("chain_angles")):
        yield "Positive angles taper the outer wall inward. Negative angles expand it."
        if draft in ("Independent", "Symmetric", "Matched ends"):
            yield "Set limits on opposite sides of the section."
    elif draft == "Matched ends":
        yield "Set limits on opposite sides. The driving limit determines both end sizes."
    elif draft in ("Independent", "Symmetric"):
        yield "Use limits on opposite sides. Positive angles add material away from the section."
    elif draft != "Section":
        yield "Positive angles add material away from the selected limit."
    elif args.get("draft_angle"):
        yield "Positive draft adds material in the extrusion direction from the section."


def arm_boundary(p):
    """Collect the complete loops of an earlier, named planar face."""
    cancel_region(p)
    p.arm_face()
    p.active = "section_face"
    p.window.prompt.setText("Choose a planar face to sweep its boundary loops")
    if getattr(p, "collector", None):
        p.collector.update()


def _source(p, uid):
    owner, _, sub = uid.partition(":")
    if sub and not sub.startswith(("Face", "Edge")):
        raise ValueError("Choose a sketch, curve or planar face")
    source = p.window.face_support(uid) if sub.startswith("Face") else owner
    if not source or "@" in owner or p.fields["section"].findData(source) < 0:
        raise ValueError("Choose an earlier sketch, curve or planar face in the Work Part")
    return source


def _set_section(p, source):
    from .extent_sections import accept_source

    accept_source(p)
    p.set_value("section", source)
    if "." in source:
        p.support = source
        if "plane" in p.fields:
            p.set_value("plane", source)


def take(p, uid):
    picker = p.region_picker
    if picker.running:
        if picker.profile is None:
            try:
                picker.prepare(_source(p, uid))
            except (ValueError, KeyError) as exc:
                picker.message(str(exc))
        return True
    if p.active != "section_face":
        return False
    try:
        if ":Face" not in uid:
            raise ValueError("Choose an earlier planar face")
        boundary = _source(p, uid)
        p.active = "section"
        p.window.set_filter(p.original_filter)
        p.building = True
        try:
            _set_section(p, boundary)
        finally:
            p.building = False
        p.input_changed()
        p.window.prompt.setText("Adjust the limits or pick a region")
    except ValueError as exc:
        p.window.prompt.setText(str(exc))
    return True


def _records(p):
    records = dict(p.entries)
    if p.nested:
        records[p.nested["id"]] = p.nested
    return records


def _section_level(plane, shape):
    """Place the local XY widget on the actual, possibly offset profile."""
    if shape.Vertexes:
        _, _, z = plane.local_point(tuple(shape.Vertexes[0].Point))
        return plane.offset((0, 0, z), (0, 0, 0))
    return plane


def _support(p, source=None):
    from .extent_sections import inputs

    source = source or p.value("section")
    args = {"section": source}
    if "plane" in p.fields:
        args["plane"] = p.value("plane")
    if p.change:
        model = p.change.model.parts[p.d.target]
        q = p.change.result.quantities
    else:
        model = p.d.active
        q = p.d.result.quantities
        if p.nested and p.nested["id"] == args["section"]:
            from sketching.declarations import normalize

            params = p.dimension_parameters()
            values = normalize(p.nested["args"], params)
            preview = p.d.plan_feature("sketch", p.nested["name"], values, parameters=params)
            model = preview.model.parts[p.d.target]
            q = preview.result.quantities
            source = preview.uid
    plane = section_plane(args, _records(p), model.frames, q)
    values = inputs(p, source)
    if "angle" in values:
        from core.dimension_inputs import reference

        values["angle"] = reference(values["angle"])
    shape = profile_source(values, model.shapes, q)
    return _section_level(plane, shape), shape


def handle_origin(p, args, model, q):
    """Anchor Extrude's distance handle inside the selected cell."""
    shape = profile_source(args, model.shapes, q)
    if args.get("region") == "Inside point":
        plane = section_plane(args, _records(p), model.frames, q)
        active = p.region_cells.active
        pair = (args["region_points"][active-1] if active else (args["region_x"], args["region_y"]))
        x, y = (q.read(n, "length") for n in pair)
        return _section_level(plane, shape).point((x, y, 0))
    if args.get("region") == "Datum point":
        from FreeCAD import Vector

        plane = shape.findPlane(TOL)
        anchor = model.frames[args["position"]].o
        return tuple(plane.value(*plane.parameter(Vector(*anchor))))
    return section_center(shape)


class RegionPicker(QObject):
    """Keep an uncommitted source and its partition only for one pick."""

    def __init__(self, panel):
        super().__init__(panel)
        self.p = panel
        self.running = False
        self.reading_parameters = False
        self.profile = self.cell = None
        self.hover = None
        self.chosen = {}
        self.toggle = False
        self.revision = None
        self.search = None
        # The newest sketch can be provisionally shown by the command. A
        # preselection, an edited feature or a deliberate list choice is fixed.
        self.suggested = (panel.value("section")
                          if not panel.uid and not panel.window.view.selected else "")
        panel.fields["section"].currentIndexChanged.connect(self.reselect)
        panel.fields["section"].activated.connect(self.confirm_source)

    def confirm_source(self):
        # Choosing the provisional entry again emits activated, but leaves
        # the current index unchanged. It is now an explicit source.
        self.lock_source()
        source = self.p.value("section")
        if source and self.search is not None and self.running:
            self.begin(source)

    def lock_source(self):
        self.suggested = ""

    def is_current(self):
        p = self.p
        return p.window.editor is p and p.epoch == (p.d.owner, p.d.revision, p.d.work)

    def fresh(self):
        if not self.is_current():
            raise ValueError("The section changed. Cancel and reopen the command.")

    def message(self, text):
        self.p.window.prompt.setText(text)
        self.p.feedback.setText(text)

    def begin(self, source, *, toggle=False):
        p = self.p
        if not self.running:
            self.original = p.value("section")
        else:
            self.stop()
        self.toggle = toggle
        try:
            self.fresh()
        except ValueError as exc:
            p.invalid(exc)
            p.window.prompt.setText(str(exc))
            return
        message = "Select a sketch, curve feature or planar face in the Work Part"
        discover = (not toggle and (not source or source == self.suggested)
                    and not p.extent_owner and not p.value("sections")
                    and not p.value("section_keys") and not p.nested
                    and p.value("region") == "All")
        if discover:
            # Restore the inputs hidden by the suggested feature's preview.
            p.window.display()
            p.window.set_filter("all")
            curves = tuple(curve_sources(p))
            if source == "" and p.kind == "extrude" and not p.uid and len(curves) > 1:
                # Show the most recent visible candidate only during region search.
                # No selection is accepted until a click confirms the owner and cell.
                self.suggested = next((c for c in curves if p.window.selection.accepts(c)), "")
                with QSignalBlocker(p.fields["section"]):
                    p.set_value("section", self.suggested)
            if not source or curves != (source,) or not p.window.selection.accepts(source):
                self.hint = "Pick inside a visible profile, or select a curve or planar face"
                self.search = InteriorSearch(self, curves)
                self.wait(self.hint)
                p.window.view.installEventFilter(self)
                return
        if source:
            try:
                self.prepare(source)
                return
            except (KeyError, ValueError) as exc:
                # Stay in source selection with acceptance disabled.
                message = f"{exc}. Choose another section."
        p.window.set_filter("all")
        self.wait(message)

    def reselect(self):
        # Changing the combo also requires a new point. Never preview the
        # entire section just because the combo changed during a pick.
        if not self.p.building:
            self.lock_source()
            if self.running:
                self.begin(self.p.value("section"), toggle=self.toggle)

    def wait(self, message):
        p = self.p
        p.edge_hover.clear()
        self.running = True
        p.active = "region_pick"
        p.pick_region.setText("Cancel region pick")
        p.region_cells.sync()
        # Invalidate the old preview, including keyboard and middle-click
        # acceptance. The section and point fields are still untouched.
        p.toggle_dimensions(False)
        p.invalid(ValueError(message))
        p.feedback.setStyleSheet("")
        p.window.view.handle = None
        p.window.prompt.setText(message)
        if getattr(p, "collector", None):
            p.collector.update()

    def prepare(self, source):
        p = self.p
        self.fresh()
        if self.toggle and source != self.original:
            raise ValueError("Add cells on the current section. Cancel this pick before changing it")
        self.reading_parameters = True
        try:
            plane, shape = _support(p, source)
        finally:
            self.reading_parameters = False
        profile = prepare_regions(shape, plane)
        self.search = None
        self.source, self.profile, self.plane = source, profile, plane
        self.hover = Hover(profile)
        self.chosen = p.region_cells.resolved(profile, plane) if source == self.original else {}
        self.members = self.selection_inputs()
        p.pick_support = plane
        p.window.set_filter(p.original_filter)
        self.hint = ("Click an empty cell to add it or a selected cell to remove it."
                     if self.toggle else PICK_INSIDE)
        self.wait(self.hint)
        self.highlight(None)
        p.window.view.installEventFilter(self)

    def check_inputs(self):
        if not self.running or self.reading_parameters:
            return
        # Prevent a field edit from re-enabling the old, larger preview.
        self.p.active = "region_pick"
        raise ValueError("Finish picking a region or cancel the region pick")

    def stop(self):
        p = self.p
        p.window.view.removeEventFilter(self)
        self.running = False
        self.search = None
        self.cell = self.profile = self.revision = self.hover = None
        self.chosen = {}
        p.pick_region.setText("Region Boundary Curves")
        p.region_cells.sync()
        p.active = "section"
        p.window.set_filter(p.original_filter)

    def highlight(self, cell, candidate=None):
        w = self.p.window
        scene = w.view.scene
        if cell is self.cell and self.revision == scene.revision:
            return
        # Show through a stock body or a section face sitting over the
        # profile. Alter only transient display records, never scene_ids.
        source, profile = candidate if candidate else (getattr(self, "source", ""), self.profile)
        owners = {source.partition(".")[0], self.p.value("target"), *self.p.value("targets")}
        if "tools" in self.p.fields:
            owners.update(self.p.value("tools"))
        items = []
        for uid, item in w.scene_ids.items():
            if uid == self.p.uid:
                continue
            if uid in owners and item["shape"].Faces:
                item = dict(item, opacity=min(.22, item.get("opacity", 1.)))
            items.append(item)
        if profile is not None:
            neutral = (.66, .76, .83) if w.tabs.dark else (.26, .37, .47)
            items.append(dict(id="_section_pick", shape=profile.boundary,
                              color=neutral, pickable=False))
        selected = None
        for i, face in self.chosen.items():
            if face is cell:
                selected = i
            else:
                items.append(dict(id=f"_region_selected_{i+1}", shape=face, pickable=False,
                                  color=(1.0, .48, .08), opacity=.68))
        if cell is not None:
            dropping = selected is not None and self.toggle
            items.append(dict(id="_region_hover", shape=cell, pickable=False,
                              color=(.99, .24, .16) if dropping else (.02, .66, .86), opacity=.66))
            stroke = ((1, .29, .14) if dropping else
                      ((.19, .91, 1) if w.tabs.dark else (.0, .28, .49)))
            items.append(dict(id="_region_outline", shape=Part.makeCompound(cell.Wires),
                              color=stroke, pickable=False))
            units = self.p.d.units
            area = cell.Area / UNITS[units][0] ** 2
            action = (f"Remove region {selected+1}" if dropping else "Add cell" if self.toggle
                      else f"Set region {self.p.region_cells.active+1}")
            label = self.p.entries[source]["name"] + " · " if candidate else ""
            self.message(f"{label}Region area {area:,.6g} {units}². {action}.")
        elif self.cell is not None:
            self.message(self.hint)
        scene.set_items(items)
        self.revision, self.cell = scene.revision, cell
        w.view.update()

    def eventFilter(self, view, event):
        if self.running and self.p.window.editor is self.p:
            if event.type() == QEvent.Type.MouseMove:
                hover_region(self.p, None if event.buttons() else event.position().toPoint())
            elif event.type() in (QEvent.Type.Leave, QEvent.Type.Wheel):
                hover_region(self.p, None)
        return False

    def locate(self, pos, *, hovering=False):
        return locate(self.p.window.view, pos, self.plane, self.profile,
                      self.hover if hovering else None)

    def candidates(self, pos, interiors):
        w = self.p.window
        view = w.view
        candidates = list(interiors)
        for mode in ("curve", "face"):
            if view.pick_filter not in ("all", mode, "feature"):
                continue
            for uid in view.scene.hits(view, pos, mode):
                if not w.selection.accepts(uid):
                    continue
                try:
                    _source(self.p, uid)
                except ValueError:
                    continue
                if uid not in candidates:
                    candidates.append(uid)
        return candidates

    def choose_source(self, pos):
        w = self.p.window
        search = self.search
        interiors = search.find(pos) if search else {}
        candidates = self.candidates(pos, interiors)
        if not candidates:
            raise ValueError("Pick a curve or planar face, or choose a sketch in the navigator")
        def select(uid):
            if uid in interiors:
                search.select(uid, pos)
            elif self.running and self.profile is None and self.search is search:
                take(self.p, uid)
            else:
                self.message("The region selection changed. Pick again.")
        if len(candidates) > 1:
            self.highlight(None)
            self.message("Several sections are under the pointer. Choose one in QuickPick.")
            w.selection.quick_pick(candidates, consume=select)
        else:
            select(candidates[0])

    def selection_inputs(self):
        # Limit edits do not invalidate a section. Changes to membership or
        # witness coordinates require a new partition and fresh highlights.
        return tuple(self.p.value(k) for k in ("sections", "section_keys", "extent_rule", "angle",
                                               "region", "region_x", "region_y"))

    def apply_point(self, pos):
        p = self.p
        if self.members != self.selection_inputs():
            raise ValueError("Section members changed. Cancel this pick and start again.")
        cell, x, y = self.locate(pos)
        matches = [i for i, f in self.chosen.items() if f is cell]
        fresh = self.source != self.original or p.value("region") != "Inside point"
        if not self.toggle and not fresh and any(i != p.region_cells.active for i in matches):
            raise ValueError("That region is already selected. Pick a different cell.")
        pair = [f"{n / UNITS[p.d.units][0]:.17g} {p.d.units}" for n in (x, y)]
        remove = matches[-1] if self.toggle and matches else None
        guard = capture(self.profile, self.plane, cell) if remove is None else None
        p.region_cells.replace(pair, add=self.toggle, fresh=fresh, remove=remove, guard=guard)
        self.lock_source()
        self.stop()
        p.building = True
        try:
            _set_section(p, self.source)
            p.set_value("region", "Inside point")
        finally:
            p.building = False
        p.input_changed()
        p.window.prompt.setText("Adjust the limits or pick another region"
                                if p.change else p.feedback.text())


def arm_region(p):
    """Toggle a point pick on the current section, or ask for a source first."""
    if not cancel_region(p):
        p.region_picker.begin(p.value("section"))


def add_region(p):
    """Add or remove one cell. With no stored XY pick, start the first pick."""
    if not cancel_region(p):
        p.region_picker.begin(p.value("section"), toggle=p.value("region") == "Inside point")


def start_region(p):
    """Start with a new source and keep the original inputs until acceptance."""
    p.region_picker.begin(None)


def cancel_region(p):
    """Return True if a pending pick was discarded and the preview restored."""
    picker = p.region_picker
    if not picker.running:
        return False
    picker.stop()
    p.building = True
    try:
        p.set_value("section", picker.original)
    finally:
        p.building = False
    p.refresh()
    p.window.prompt.setText("Region pick cancelled")
    return True


def hover_region(p, pos):
    """Preview a cell at a viewport-local point, without changing the inputs."""
    picker = p.region_picker
    if not picker.running or not picker.is_current():
        return False
    if picker.search:
        try:
            hits = picker.search.find(pos) if pos is not None else {}
        except ValueError:
            hits = {}
        if hits:
            choices = picker.candidates(pos, hits)
            if len(choices) == 1:
                source = choices[0]
                profile, cell = hits[source]
                picker.highlight(cell, (source, profile))
                return True
            picker.highlight(None)
            picker.message("Several sections are under the pointer. Click to choose in QuickPick.")
            return False
        picker.highlight(None)
        if pos is not None:
            picker.message(picker.hint)
        return False
    if picker.profile is None:
        return False
    cell = None
    if pos is not None:
        try:
            cell, _, _ = picker.locate(pos, hovering=True)
        except ValueError:
            pass
    picker.highlight(cell)
    return cell is not None


def place(p, pos):
    picker = p.region_picker
    if not picker.running:
        return False
    try:
        picker.fresh()
    except ValueError as exc:
        picker.stop()
        p.invalid(exc)
        p.window.prompt.setText(str(exc))
        return True
    try:
        if picker.profile is None:
            picker.choose_source(pos)
        else:
            picker.apply_point(pos)
    except ValueError as exc:
        hover_region(p, None)
        picker.message(str(exc))
    return True


def dimensions(p, args, model, q, dims):
    keys = ("thickness", "first_offset", "second_offset", "section_offset")
    if (
        any(k in dims for k in keys)
        and args.get("region", "All") == "All"
        and args.get("closure", "As drawn") == "As drawn"
    ):
        from modeling.extents.limits_wall import offset_guide

        source = profile_source(args, model.shapes, q)
        plane = section_plane(args, _records(p), model.frames, q)
        guide = offset_guide(source, plane, args=args, frames=model.frames)
        if guide:
            a, n = guide
            if args.get("reverse_section"):
                n = -n
            for key in keys:
                if key in dims:
                    _, _, dx, dy = dims[key]
                    d = q.read(args[key], "length")
                    start, end = (-d / 2, d / 2) if key == "thickness" else (0, d)
                    dims[key] = (tuple(a + n * start), tuple(a + n * end), dx, dy)
    if args.get("region") != "Inside point" or p.region_cells.active:
        return
    plane = section_plane(args, _records(p), model.frames, q)
    plane = _section_level(plane, profile_source(args, model.shapes, q))
    x, y = [q.read(args[key], "length") for key in ("region_x", "region_y")]
    knee = plane.point((x, 0, 0))
    dims["region_x"] = (plane.o, knee, -95, -136)
    dims["region_y"] = (knee, plane.point((x, y, 0)), 96, -166)
