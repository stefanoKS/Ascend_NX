"""Guidance and geometry recognition for Direct Edit."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from direct.seeds import face_options, resolve
from direct.refine import adaptive_offsets
from modeling.picks import picked_faces
from modeling.sections import Inputs
from ui.editor import label
from ui.task import Task


def direct_note(kind):
    return {
        "move_face": "Drag the arrow or dial, or type a value. Normal adds material for positive travel. Use XYZ or Along axis to relocate holes, slots or bosses.",
        "offset_region": "Positive distance adds material to selected planes and cylindrical walls. Inside a hole this decreases its radius.",
        "delete_face": "Heal the selected holes, slots or bosses. Remove simple chamfers or straight rounds in a separate edit.",
        "copy_face": "Move copies of complete holes, bosses or slots. Each copy must fit on the receiving body without touching another detail.",
        "pull_face": "Move supports by the displacement along the axis. Until Selected reaches a parallel plane, then applies the signed distance as an allowance.",
        "radiate_face": "Use the wall's center axis. A positive distance increases radius.",
        "edit_cross_section": "Pick two or more prismatic side planes parallel to one common direction. Positive distances expand the section.",
        "resize_chamfer": "Pick a straight exterior bevel. Recognize Chamfers lists the two wall directions for the setbacks.",
        "replace_blend": "Select a straight quarter-round between two flat walls. Enter a radius or inherit it from another blend.",
        "reorder_blends": "Pick all three outside rounds at one corner, two sharing a radius. Pair first rolls the matching edges before the third.",
        "resize_pattern": "Pick every bore in one equally spaced straight row. The first center along the selected axis stays fixed.",
        "cut_face": "Pick a bore, slot end or cylindrical boss. Paste Face can reuse the original feature as its donor.",
        "paste_face": "Pick the receiving plane and a donor wall. X and Y are local coordinates, or offsets from a point projected onto the plane.",
        "optimize_face": "Merge redundant same-surface boundaries or restore straight-sided planar spline faces within tolerance.",
        "move_edge": "Pick one straight edge between flat walls. Displacement must be normal to the edge.",
        "offset_edge": "Pick one straight edge. Positive offsets follow the outward bisector of its walls.",
        "adaptive_shell": "Box stock only. Wall pairs leave at least 10% of the span open. The minimum limits automatic thinning.",
        "shell_faces": "Select one or more planar openings. Keep a connected set of walls.",
    }.get(kind, "")


def shell_status(panel):
    source = panel.d.active.shapes[panel.value("target")]
    opened = picked_faces(source, panel.value("face"))
    inputs = Inputs(
        {k: panel.value(k) for k in ("thickness", "minimum")}, panel.d.result.quantities
    )
    settings = adaptive_offsets(source, opened, inputs)
    adjusted = any(size < inputs.positive("thickness") - 1e-7 for walls, size in settings.values())
    lines = ["Adjusted wall thickness" if adjusted else "Wall thickness"]
    for i, (walls, size) in sorted(settings.items()):
        lines.append(f"{'XYZ'[i]}   {len(walls)} × {size:.6g} mm")
    return "\n".join(lines)


class RecognitionTask(Task):
    """Review geometry candidates before opening an editable transition."""

    def __init__(self, w, kind, uid=None):
        super().__init__(w, kind, apply=False)
        built = self.d.active
        opts = [(f, w.title_for(f)) for f, shape in built.shapes.items() if len(shape.Solids) == 1]
        opts.sort(key=lambda row: row[0] not in built.outputs)
        self.field("target", uid, opts or [("", "Choose a solid")])
        bevel = kind == "recognize_chamfers"
        self.operation = "resize_chamfer" if bevel else "resize_blend"
        self.form.addRow(
            label(
                "Narrow planar bevel candidates with two perpendicular walls. Check the setback order against the listed outward normals. Geometry alone cannot establish design intent."
                if bevel
                else "Straight concave quarter-rounds tangent to both adjacent notch walls."
            )
        )
        self.results = QListWidget()
        self.results.setMinimumHeight(175)
        self.results.setWordWrap(True)
        self.results.currentRowChanged.connect(self.highlight)
        self.form.addRow(self.results)
        self.original = w.view.selected
        self.ok.setText("Resize…")

    def prepare(self):
        uid = self.value("target")
        body = self.d.active.shapes.get(uid)
        self.options = face_options(body, self.kind)
        with QSignalBlocker(self.results):
            self.results.clear()
            for key, title in self.options:
                item = QListWidgetItem(title, self.results)
                item.setData(Qt.UserRole, key)
        if not self.options:
            raise ValueError("No matching transitions on this body")
        return uid

    def preview(self, c):
        self.results.setCurrentRow(0)

    def status(self, c):
        if len(self.options) == 1:
            return "1 candidate · Confirm the highlighted face"
        return f"{len(self.options)} candidates · Select one to highlight it"

    def highlight(self, n):
        if n < 0:
            return
        uid = self.value("target")
        body = self.d.active.shapes[uid]
        face = resolve(body, self.options[n][0])
        self.picked = next(uid + f":Face{i}" for i, f in enumerate(body.Faces, 1) if f.isSame(face))
        self.window.view.selected = self.picked
        self.window.view.update()
        self.ok.setEnabled(True)
        self.feedback.setText(self.status(uid))

    def take(self, uid):
        body, _, sub = uid.partition(":")
        if not self.set_value("target", body):
            return
        if not sub.startswith("Face") or not self.change:
            return
        shape = self.d.active.shapes[body]
        for i, (key, _) in enumerate(self.options):
            if resolve(shape, key).isSame(shape.getElement(sub)):
                self.results.setCurrentRow(i)
                return
        self.results.setCurrentRow(-1)
        self.ok.setEnabled(False)
        self.feedback.setText("This face is not a recognized transition. Pick a listed candidate.")

    def apply_now(self, close=False):
        if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
            return self.invalid("Stale recognition result. Cancel and reopen the command.")
        if self.change and self.results.currentRow() >= 0:
            w = self.window
            w.cancel()
            w.select(self.picked)
            w.command(self.operation)

    def dispose(self):
        self.window.view.selected = self.original
        self.window.view.update()
