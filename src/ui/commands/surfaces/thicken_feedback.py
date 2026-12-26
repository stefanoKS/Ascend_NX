"""Disposable highlights. No diagnostic geometry is written into the part."""

from PySide6.QtCore import QTimer
import Part

from core.dimension_inputs import declare
from core.geometry_datums import edge_by_token
from core.units import Quantities, UNITS
from modeling.surface.thicken import _regions, diagnose, BoundaryFailure
from modeling.surface.thicken_gashes import scan
from modeling.surface.thicken_selection import boundary_refs, selection
from ui.editor import button, label
from ui.selection.input_geometry import restore_inputs


def mark_sources(p):
    """Tint exact support faces during picking without changing their hit targets."""
    if p.window.editor is not p or not hasattr(p, "wall_sets"):
        return
    picking = p.wall_pick in ("source", "face") and not p.applied and not p.wall_sets.chains.active
    p.window.view.selection_marks = p.wall_marks if picking else ()
    if picking and getattr(p, "collector", None):
        p.collector.refresh_count()
    p.window.view.update()


def overlay(p, key, pieces, color, *, originals=False, omit=()):
    w = p.window
    entries = list(w.scene_ids.values())
    if originals or p.wall_sets.chains.active:
        owners = {ref.partition(":")[0] for ref in p.wall_sources.value()}
        owners.update(p.wall_args.get("targets", []))
        inputs = {uid: item for uid, item in w.scene_ids.items() if uid != p.uid}
        restore_inputs(p, inputs, owners)
        entries = [item if uid in w.scene_ids else
                   dict(item, opacity=.55, pickable=p.wall_sets.chains.active)
                   for uid, item in inputs.items()]
    # Avoid drawing a duplicate opaque surface over the highlighted patch.
    if omit:
        entries = [item for item in entries if item["id"] not in omit]
    if pieces:
        entries.append(dict(id=key, shape=Part.makeCompound(pieces), color=color,
                            pickable=False))
    w.view.scene.set_items(entries)
    w.view.update()


def mount(p):
    p.wall_generation = 0
    p.wall_failures = []
    p.wall_bad_boundary = None
    p.wall_gashes = []
    p.wall_alert = label("")
    p.wall_alert.setStyleSheet("color:#883900; background:#fff1d6; padding:3px;")
    p.wall_review = button("Inspect gashes", lambda: inspect(p))
    p.wall_review.setCheckable(True)
    for item in (p.wall_alert, p.wall_review):
        p.layout_main.insertWidget(p.layout_main.indexOf(p.feedback), item)
        item.hide()


def inspect(p):
    if p.wall_review.isChecked():
        p.review_faces.setChecked(False)
        p.review_faces.setText("Review faces")
        p.toggle_dimensions(False)
        p.window.display()
        edges = [e for issue in p.wall_gashes for e in (issue.first, issue.second)]
        overlay(p, "_thicken_gashes", edges, (1, .22, .03), originals=True)
        p.wall_review.setText("Show wall preview")
    else:
        p.input_changed()


def review_faces(p):
    """Isolate the actual seed and related patches in the work frame."""
    if not p.review_faces.isChecked():
        p.input_changed()
        return
    from .thicken_tasks import _members

    p.wall_review.setChecked(False)
    p.wall_review.setText("Inspect gashes")
    seeds, related = [], []
    for ref in p.wall_sources.value():
        uid, _, key = ref.partition(":")
        faces = p.wall_shapes[uid].Faces
        for i, number in enumerate(_members(p, ref)):
            (seeds if key and i == 0 else related).append(faces[number - 1])
    if not seeds and not related:
        p.review_faces.setChecked(False)
        p.window.prompt.setText("Select valid source faces first")
        return
    p.toggle_dimensions(False)
    p.window.display()
    owners = {ref.partition(":")[0] for ref in p.wall_sources.value()}
    items = [entry for uid, entry in p.window.scene_ids.items() if uid not in owners and uid != p.uid]
    items.extend(dict(id=uid, shape=Part.makeCompound(faces), color=color, pickable=False)
                 for uid, faces, color in (("_thicken_seeds", seeds, (1, .42, .04)),
                                           ("_thicken_related", related, (.04, .68, .88))) if faces)
    p.window.view.scene.set_items(items)
    p.window.view.update()
    p.window.prompt.setText(f"{len(seeds)} seed faces in orange, {len(related)} other faces in blue")
    p.review_faces.setText("Return to wall")


def reset_review(p):
    p.review_faces.setChecked(False)
    p.review_faces.setText("Review faces")
    p.wall_review.setChecked(False)
    p.wall_review.setText("Inspect gashes")


def schedule(p, args):
    # Coalesce edits. Read the finished preview or the error of this attempt
    # after PartTask has evaluated the complete private candidate.
    p.wall_generation += 1
    revision = p.wall_generation
    reset_review(p)
    p.wall_gashes = []
    p.wall_failures = []
    p.wall_bad_boundary = None
    for widget in (p.wall_review, p.wall_alert, p.show_failure):
        widget.hide()

    def done():
        if (p.window.editor is not p or p.applied or revision != p.wall_generation
                or p.epoch != (p.d.owner, p.d.revision, p.d.work) or p.wall_sets.chains.active):
            return
        p.show_failure.setVisible(not p.change and bool(args.get("target")))
        if not args.get("target") or p.review_faces.isChecked() or p.wall_review.isChecked():
            return
        try:
            if p.change:
                raw, q = p.proposed, p.change.result.quantities
            else:
                values = p.linked_values.parameters()
                raw, params, _ = declare(values, p.kind, args)
                q = Quantities(p.d.units, params if params is not None else values)
            review(p, raw, q)
        except (ValueError, TypeError, KeyError, IndexError, RuntimeError, ArithmeticError, Part.OCCError) as exc:
            # Keep the original invalid-input message from the command. Never
            # claim a clean scan when a valid preview could not be inspected.
            if p.change:
                p.wall_alert.setText(f"Could not inspect all faces. {exc}")
                p.wall_alert.show()

    QTimer.singleShot(0, p, done)


def review(p, raw, q):
    shapes = p.d.active.shapes
    tolerance = q.read(raw.get("tolerance", "0.000001 mm"), "length")
    if tolerance <= 0:
        return
    chosen = selection(raw, q, shapes)
    faces = [face for _, _, _, face in chosen]
    if raw.get("pierce") or raw.get("regions"):
        try:
            faces = [face for face, _ in _regions(raw, q, shapes, tolerance)]
        except BoundaryFailure as exc:
            members = boundary_refs(raw)[exc.index]
            edges = []
            for uid, token in members:
                shape = shapes[uid]
                edges.extend([edge_by_token(shape, token)] if token else shape.Edges)
            p.wall_bad_boundary = str(exc), edges
            report(p)
            return
    p.wall_gashes = scan(faces, max(.01, tolerance * 10))
    if p.wall_gashes:
        largest = max(g.gap for g in p.wall_gashes)
        gap = largest / UNITS[p.d.units][0]
        issues = [g.reason for g in p.wall_gashes if g.reason and g.gap > tolerance]
        if largest > 10 * tolerance + 1e-10:
            detail = "Outside the repair budget. Inspect and repair the source."
        elif issues:
            detail = issues[0]
        elif raw.get("heal_gaps") and (raw.get("extend_repair") or largest <= tolerance):
            detail = "Repair enabled. Inspect the result before applying."
        else:
            detail = "Check the source or expand Settings to review repair."
        p.wall_alert.setText(f"Possible gashes: {len(p.wall_gashes)}. "
                             f"Largest gap {gap:.6g} {p.d.units}. {detail}")
        p.wall_alert.show()
        p.wall_review.show()
        edges = [e for g in p.wall_gashes for e in (g.first, g.second)]
        overlay(p, "_thicken_gashes", edges, (1, .22, .03))
    if not p.change:
        p.wall_failures = diagnose(raw, q, shapes)
        if p.wall_failures:
            report(p)
    elif not p.wall_gashes and any(rule != "Faces" for rule in raw.get("face_rules", ())):
        p.window.prompt.setText(f"{len(chosen)} faces selected. Edit the seed rule or adjust offsets.")


def report(p):
    if p.wall_bad_boundary:
        message, edges = p.wall_bad_boundary
        p.feedback.setText(message)
        overlay(p, "_thicken_boundary_failure", edges, (1, .25, .04), originals=True)
        return
    failures = p.wall_failures
    if not failures:
        p.window.prompt.setText("Review the boundary, join or Boolean target. No single failing face was isolated.")
        return
    lines, patches, owners = [], [], set()
    for ref, reason in failures:
        uid, _, name = ref.partition(":")
        if uid in p.entries and name.startswith("Face"):
            owners.add(uid)
            lines.append(f"{p.entries[uid]['name']} / {name} · {reason}")
            patches.append(p.d.active.shapes[uid].getElement(name))
    if patches:
        overlay(p, "_thicken_failures", patches, (1, .25, .04), originals=True, omit=owners)
        p.feedback.setText("\n".join(lines[:3]) + (f"\n{len(lines)-3} more" if len(lines) > 3 else ""))
