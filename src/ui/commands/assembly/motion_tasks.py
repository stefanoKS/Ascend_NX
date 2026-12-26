"""Assembly presentation, expression placement and scalar joint controls."""

from math import degrees

from PySide6.QtCore import QSignalBlocker, QTimer

from assembly import motion
from core.design import index
from core.dimension_inputs import assign
from ui.parameters import dimension_inputs
from core.rigid import relative
from core.units import UNITS
from ui.editor import button, label, row
from ui.parameters.placement import PlacementControls
from ui.task import Task


MODES = {
    "joint_driver": "Driver",
    "gear_coupler": "Gear",
    "rack_pinion": "Rack",
    "screw_coupler": "Screw",
    "cable_coupler": "Cable",
}
GUIDES = {
    "Driver": "Enter an angle for a hinge or a travel distance for a slide. You can use a named expression.",
    "Gear": "Follower angle equals phase plus the signed input angle times the ratio. Reverse for externally meshed gears.",
    "Screw": "One full turn moves the slide by pitch × starts. A displacement table uses angle and travel pairs. The initial offset and limits use part units.",
    "Rack": "Travel equals initial displacement plus pitch radius times the input angle in radians. Reverse changes the travel direction.",
    "Cable": "A positive driver stroke pulls the follower back by the stroke times the ratio. Driver travel plus follower travel divided by ratio stays constant.",
}


class MotionTask(Task):
    def __init__(self, w, k, uid=None):
        super().__init__(w, k, apply=k == "exploded_view")
        self.part = self.d.design[self.d.target]
        self.cs = index(self.part["components"])
        self.mates = index(self.part["mates"])
        self.views = {v["name"]: v["steps"] for v in self.part.get("explosions", [])}
        self.current = self.part.get("explosion", {})
        self.opts = [("", "Select component")] + [
            (cid, c["name"]) for cid, c in self.cs.items() if cid in self.d.active.poses
        ]
        self.selected = uid if uid in self.cs else ""
        self.placement = None
        self.last = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.message = ""
        self.extra = []
        if k == "exploded_view":
            self._explosion_form()
        elif k == "assembly_sequence":
            self._sequence_form()
        elif k == "placement_rule":
            self.field("moving", self.selected, self.opts, text="Component")
            self.field("frame", "ABS", w.frame_options("csys"), text="Base CSYS")
            self._pose_fields()
            self.field("remove", False, text="Remove placement rule")
            self.form.addRow(
                label(
                    "Apply XYZ distances and rotations from the selected coordinate system. Use expressions to rebuild variants."
                )
            )
        else:
            self._joint_form(uid)

    def _pose_fields(self):
        self.field("offset", [0, 0, 0], text="XYZ offset")
        self.field("angles", [0, 0, 0], text="XYZ angles")

    def _explosion_form(self):
        previous = self.current.get("name", "")
        self.field(
            "previous",
            previous,
            [("", "New exploded view")] + [(k, k) for k in self.views],
            text="View",
        )
        self.field("name", previous or f"Exploded {len(self.views) + 1}")
        self.field(
            "action", "Append", ["Append", "Replace", "Delete step", "Rename", "Delete view"]
        )
        self.field("step", 0, [])
        self.field("moving", self.selected, self.opts, text="Component")
        self.field("label", "", text="Step name")
        self.field("space", "Parent", ["Parent", "Local"], text="Offset axes")
        self._pose_fields()
        self.field("keep_handles", True, text="Keep prior handle movements")
        self.placement = PlacementControls(self)
        self.form.addRow(self.placement)
        self.apply.setText("Add step")
        self.form.addRow(
            label(
                "Offsets accumulate per step. Drag the handles for local adjustments. Assembly Sequence returns to solved positions."
            )
        )

    def _sequence_form(self):
        name = self.current.get("name", next(iter(self.views), ""))
        self.field(
            "name", name, [("", "Solved positions")] + [(k, k) for k in self.views], text="View"
        )
        self.field("step", 0, [], text="Through step")
        self.back = button("Previous", lambda: self.jump(-1))
        self.forward = button("Next", lambda: self.jump(1))
        self.run = button("Play", self.toggle)
        self.form.addRow(row(self.back, self.run, self.forward))
        self.form.addRow(button("Restore solved positions", lambda: self.set_value("name", "")))
        self.form.addRow(
            label(
                "Step 0 shows the assembled model. Step through the saved offsets or play them, then select OK to keep the displayed state."
            )
        )

    def _joint_options(self, kind=None, source=False):
        out = []
        for mid, m in self.mates.items():
            if m["kind"] not in motion.UNITS or (kind and m["kind"] != kind):
                continue
            c = self.cs[m["moving"]]
            if source and (not m.get("motion") or m.get("suppressed") or c.get("suppressed")):
                continue
            out.append((mid, f"{c['name']} · {m['name']}"))
        return out

    def _joint_form(self, uid):
        mode = self.mode = MODES[self.kind]
        source, target, key = motion.COUPLERS.get(mode, (None, None, None))
        candidates = self._joint_options(target)
        choice = (
            uid if uid in dict(candidates) else self._joint_for(self.selected, "joint", candidates)
        )
        self.field(
            "joint",
            choice,
            [("", "Select a relation")] + candidates,
            text="Joint" if mode == "Driver" else "Follower",
        )
        self.form.addRow(label(GUIDES[mode]))
        if mode == "Driver":
            self.field("value", "0", text="Input")
        else:
            opts = self._joint_options(source, True)
            self.field("source", "", [("", "Select driver")] + opts, text="Driver")
            if not opts:
                self.form.addRow(label("Set a Joint Driver on a " + source + " relation first."))
            if mode == "Screw":
                self.field("method", "Pitch", ("Pitch", "Displacement table"))
                self.field("pitch", "1 mm", text="Pitch")
                self.field("starts", "1", text="Starts")
                self.field("profile", [[0, 0], [360, 1]], text="Angle, travel").setToolTip(
                    "One rotation and distance per row, separated by a comma. Use increasing angles."
                )
            else:
                self.field(
                    key,
                    "10" if key == "radius" else "1",
                    text="Pitch radius" if key == "radius" else "Ratio",
                )
            self.field("phase", "0", text="Starting value")
            if mode != "Cable":
                self.field("reverse", mode == "Gear", text="Reverse travel")
        self.field("minimum", "", text="Lower limit").setPlaceholderText("Optional")
        self.field("maximum", "", text="Upper limit").setPlaceholderText("Optional")
        self.field("remove", False, text="Remove existing drive")
        from ui.parameters.linked_values import LinkedValues

        self.linked_values = LinkedValues(self)
        self.note = label("")
        self.form.addRow(self.note)

    def _joint_for(self, cid, field, choices=None):
        matches = [
            mid
            for mid, m in self.mates.items()
            if m["moving"] == cid
            and (
                mid in dict(choices)
                if choices is not None
                else self.fields[field].findData(mid) >= 0
            )
        ]
        return matches[0] if len(matches) == 1 else ""

    def _fill(self, **values):
        for key, value in values.items():
            if key in self.fields:
                with QSignalBlocker(self.fields[key]):
                    self.set_value(key, value)

    def _step_options(self, name, sequence=False):
        steps = self.views.get(name, [])
        box = self.fields["step"]
        with QSignalBlocker(box):
            box.clear()
            if sequence:
                box.addItem("0 · Assembled", 0)
            for i, step in enumerate(steps, 1):
                box.addItem(f"{i} · {step['name']}", i)
            position = (
                self.current["step"]
                if sequence and name and name == self.current.get("name")
                else len(steps)
            )
            box.setCurrentIndex(box.findData(position))
        return steps

    def _explosion(self):
        prev = self.value("previous")
        action = self.value("action")
        if self.last is None or self.last[0] != prev:
            self._step_options(prev)
            self._fill(name=prev or f"Exploded {len(self.views) + 1}")
        step = self.value("step")
        changing = action in ("Replace", "Delete step")
        editing = action in ("Append", "Replace")
        self.show_field("step", changing)
        self.show_field("name", action != "Delete view")
        for k in ("moving", "space", "label", "offset", "angles"):
            self.show_field(k, editing)
        self.form.setRowVisible(self.placement, editing)
        self.apply.setVisible(action == "Append")
        key = (prev, action, step)
        if key != self.last:
            self.placement.clear()
            self._fill(keep_handles=True)
            self.last = key
            self.extra = []
            if action == "Replace" and step:
                item = self.views[prev][step - 1]
                self._fill(
                    moving=item["component"],
                    label=item["name"],
                    space=item["space"],
                    offset=item["offset"],
                    angles=item["angles"],
                )
                self.extra = item["motions"]
        self.show_field("keep_handles", bool(self.extra))
        if action != "Append" and not prev:
            raise ValueError("Select a saved exploded view")
        if not prev and self.value("name") in self.views:
            raise ValueError("Choose the saved view before adding steps")
        args = self.inputs()
        if action == "Delete view":
            args["name"] = prev
        cid = args.pop("moving")
        prior = self.extra if args.pop("keep_handles") else []
        c = motion.explode(
            self.d, cid=cid if editing else "", motions=prior + self.placement.motions(), **args
        )
        self.message = "Presentation only · Solved poses and STEP stay unchanged"
        return c

    def _sequence(self):
        name = self.value("name")
        if self.last != name:
            self.stop()
            self._step_options(name, True)
            self.last = name
        position = self.value("step") or 0
        total = len(self.views.get(name, []))
        self.back.setEnabled(position > 0)
        self.forward.setEnabled(position < total)
        self.run.setEnabled(bool(total))
        self.message = f"Step {position} of {total}" if position else "Assembled positions"
        return motion.sequence(self.d, name, position)

    def jump(self, delta):
        self.stop()
        self.set_value("step", (self.value("step") or 0) + delta)

    def advance(self):
        box = self.fields["step"]
        if box.currentIndex() < box.count() - 1:
            box.setCurrentIndex(box.currentIndex() + 1)
        if box.currentIndex() == box.count() - 1:
            self.stop()

    def stop(self):
        self.timer.stop()
        if hasattr(self, "run"):
            self.run.setText("Play")

    def toggle(self):
        if self.timer.isActive():
            return self.stop()
        box = self.fields["step"]
        if box.currentIndex() == box.count() - 1:
            box.setCurrentIndex(0)
        self.timer.start(850)
        self.run.setText("Pause")

    def _placement_rule(self):
        cid = self.value("moving")
        if self.last != cid:
            self.last = cid
            rule = self.cs.get(cid, {}).get("placement_rule", {})
            self._fill(
                frame=rule.get("frame", "ABS"),
                offset=rule.get("offset", [0] * 3),
                angles=rule.get("angles", [0] * 3),
                remove=False,
            )
            self.show_field("remove", bool(rule))
        change = motion.placement_rule(
            self.d,
            cid,
            self.value("frame"),
            self.value("offset"),
            self.value("angles"),
            remove=self.value("remove"),
        )
        self.message = (
            "Placement released"
            if self.value("remove")
            else "Placement follows the selected CSYS and expressions"
        )
        return change

    def _drive(self):
        mid = self.value("joint")
        if self.last != mid:
            self.last = mid
            record = self.mates.get(mid, {})
            rule = record.get("motion", {})
            same = rule.get("kind") == self.mode
            self._fill(
                source="",
                value="0",
                ratio="1",
                radius="10",
                method="Displacement table" if same and "profile" in rule else "Pitch",
                pitch="1 mm",
                starts="1",
                profile=[[0, 0], [360, 1]],
                phase="0",
                reverse=self.mode == "Gear",
                minimum="",
                maximum="",
                remove=False,
            )
            if same:
                self._fill(**rule)
            self.show_field("remove", bool(rule))
            text = record.get("kind", "")
            if record:
                text += " · " + ("degrees" if record["kind"] == "Hinge" else self.d.units)
            if rule and not same:
                text += "\nApplying replaces the existing " + rule["kind"] + " drive."
            self.note.setText(text)
            self.active = "source" if mid and self.mode != "Driver" else "joint"
        args = self.inputs()
        if self.mode == "Screw":
            table = args.pop("method") == "Displacement table"
            for k in ("pitch", "starts", "profile"):
                on = (k == "profile") == table
                self.show_field(k, on)
                if not on:
                    args.pop(k)
        dim = motion.UNITS.get(self.mates.get(mid, {}).get("kind"))
        if dim and not args["remove"]:
            parameters = self.linked_values.parameters()
            kinds = dict(
                phase=dim,
                value=dim,
                minimum=dim,
                maximum=dim,
                ratio="scalar",
                starts="scalar",
                radius="length",
                pitch="length",
            )
            for k, kind in kinds.items():
                if k not in args:
                    continue
                dimension_inputs.attach(
                    self.fields[k],
                    kind,
                    lambda: dimension_inputs.quantities(self),
                    self.linked_values,
                )
                args[k] = assign(parameters, args[k], kind)
            if "profile" in args:
                points = []
                for i, point in enumerate(args["profile"], 1):
                    if len(point) != 2:
                        raise ValueError(f"Row {i} needs an angle and travel")
                    points.append(
                        [
                            assign(parameters, point[0], "angle"),
                            assign(parameters, point[1], "length"),
                        ]
                    )
                args["profile"] = points
            args["parameters"] = parameters
        change = motion.drive(self.d, kind=self.mode, **args)
        if self.value("remove"):
            self.message = "Joint released from scalar drive"
        else:
            built = change.model.parts[self.d.target]
            m = self.mates[mid]

            def report(key):
                n = built.motion_values[key]
                if self.mates[key]["kind"] == "Hinge":
                    return f"{degrees(n):.8g}°"
                return f"{n / UNITS[self.d.units][0]:.8g} {self.d.units}"

            self.message = (
                "Input  " + report(mid)
                if self.mode == "Driver"
                else report(args["source"]) + "  →  " + report(mid)
            )
            if m.get("suppressed") or m["moving"] not in built.poses:
                self.message += " · Suppressed"
        return change

    def prepare(self):
        if self.kind == "exploded_view":
            return self._explosion()
        if self.kind == "assembly_sequence":
            return self._sequence()
        if self.kind == "placement_rule":
            return self._placement_rule()
        return self._drive()

    def preview(self, c):
        super().preview(c)
        if self.placement:
            view = self.window.view
            view.triad = None
            if c.uid and self.placement.automatic.isChecked():
                path = self.d.work + "/" + c.uid if self.d.work else c.uid
                f = relative(
                    c.model.world[self.d.work], motion.display_frame(c.model, self.d.work, path)
                )
                self.placement.triad.bind(f, c.uid)
                view.triad = self.placement.triad
            view.update()

    def arm(self, key):
        self.active = key
        self.applied = False

    def status(self, c):
        return self.message

    def after_commit(self, uid, close):
        if close or self.kind != "exploded_view":
            return super().after_commit(uid, close)
        w = self.window
        w.cancel()
        w.view.selected = ""
        w.sync()
        w.install(MotionTask(w, self.kind))

    def take(self, uid):
        if self.kind == "assembly_sequence":
            return
        path = uid.partition("@")[0]
        if self.d.work and path.startswith(self.d.work + "/"):
            path = path[len(self.d.work) + 1 :]
        cid = path.split("/")[0]
        if self.kind in MODES:
            key = "source" if self.active == "source" and "source" in self.fields else "joint"
            mid = uid if uid in self.mates else self._joint_for(cid, key)
            if not mid or not self.set_value(key, mid):
                self.invalid("Choose one compatible relation from the list")
        elif cid in self.cs:
            self.set_value("moving", cid)
        else:
            super().take(uid)

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent, Qt

        if (
            event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress)
            and event.key() == Qt.Key_F2
            and hasattr(self, "linked_values")
            and obj.property("dimensionKind")
            and self.linked_values.can_edit(obj.text().strip(), obj.property("dimensionKind"))
        ):
            event.accept()
            if event.type() == QEvent.Type.KeyPress:
                self.linked_values.open(obj.text().strip())
            return True
        return super().eventFilter(obj, event)

    def dispose(self):
        if hasattr(self, "linked_values"):
            self.linked_values.close()
        self.stop()
        if self.placement:
            self.window.view.triad = None
