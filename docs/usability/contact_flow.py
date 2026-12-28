"""Fixed-pixel check used by check_new_model.py --contacts."""

from hashlib import sha256
import json
from math import dist, hypot
from pathlib import Path


def check(window, folder, index, source):
    from PySide6.QtCore import QPointF
    from check_installed_picks import device_pointer
    from part_flow import POINTERS, pointer, pump
    from verification.actions import reopened, undo_redo
    from verification.snapshot import fingerprint

    here = Path(__file__).resolve().parent
    earlier = json.loads((here / "evidence/U21-fractional.json").read_text("utf8"))
    target = earlier["stationary_cases"][index]
    expected = target["after"]
    doc, view, panel = window.doc, window.view, window.editor
    screen = view.screen()
    setup = earlier["display"]
    assert screen.devicePixelRatio() == setup["scale"]
    assert list(view.size().toTuple()) == setup["view_px"]
    assert list(window.size().toTuple()) == setup["window_px"]
    assert (window.appearance.language, window.appearance.theme) == ("ja", "dark")
    assert panel.solved[0]["diameter"] == 20
    assert dist(panel.clicks[0], earlier["sketch"]["start_mm"]) < 1e-9
    prior, depth = doc.state(), doc.depth
    pixel = target["screen_px"]
    position = view.mapFromGlobal(QPointF(*pixel) / setup["scale"])
    assert dist(position.toTuple(), expected["hover_local_px"]) < 1e-7
    capture = {}
    hovered = {}

    def snap(phase):
        name = f"U21-contact-{index + 1}-{phase}.png"
        pixmap = view.grab()
        assert pixmap.save(str(folder / name))
        capture[phase] = dict(file=name, sha256=sha256((folder / name).read_bytes()).hexdigest(),
                              width=pixmap.width(), height=pixmap.height())

    def at_hover():
        pt, cue = panel.overlay.cursor
        assert cue == expected["cue"] and dist(pt, expected["preview_endpoint_mm"]) < 1e-9
        assert dist(panel.overlay.pointer.toTuple(), position.toTuple()) < 1e-7
        hovered.update(point_mm=list(pt), cue=cue)
        snap("hover")

    # Route the three events through the top-level Qt window. The helper
    # verifies the actual view recipient, event order and exact positions.
    events = device_pointer(view, position, on_hover=at_hover)
    assert len(hovered) == 2 and len(events) == 3
    for _, local, desktop in events:
        assert dist(local.toTuple(), position.toTuple()) < 1e-7
        assert dist((desktop * setup["scale"]).toTuple(), pixel) < 1e-7
    assert (doc.state(), doc.depth) == (prior, depth)
    snap("accepted")
    assert panel.change and len(panel.solved) == 2
    uid = panel.change.uid

    def validate(elements, relations):
        line = elements[1]
        xy = [line["x2"], line["y2"]]
        assert abs(hypot(*xy) - 10) < 1e-8
        assert dist(xy, hovered["point_mm"]) < 1e-8
        kinds = [r["type"] for r in relations]
        assert "point_on_curve" in kinds and kinds == expected["accepted_relations"]
        tangent = "tangent" in kinds
        assert tangent == (hovered["cue"] == "Tangent 1")
        dot = sum((line[k] - x) * x for k, x in zip(("x", "y"), xy))
        assert (abs(dot) < 1e-7) == tangent
        if tangent:
            assert any(r.get("automatic") and r["type"] == "tangent" for r in relations)
        return xy, kinds

    accepted, kinds = validate(panel.solved, panel.relations)
    pointer(panel.mode_bar.finish)
    assert window.editor is None and doc.depth == depth + 1
    assert len(doc.active.shapes[uid].Edges) == 2
    with reopened(doc) as other:
        args = other.design[other.target]["features"][-1]["args"]
        point, saved = validate(other.active.sketches[uid]["elements"], args["relations"])
        assert saved == kinds and dist(point, accepted) < 1e-8
    undo_redo(doc, prior)
    pump()
    assert len(doc.active.shapes[uid].Edges) == 2 and doc.depth == depth + 1
    assert fingerprint(here.parents[1]) == source
    return dict(source_sha256=source, scale=setup["scale"], language="ja", theme="dark",
                pixels=setup["physical_px"], screen_px=pixel, local_px=list(position.toTuple()),
                events=[kind.name for kind, _, _ in events], same_view=True,
                hover=hovered, accepted_mm=accepted, saved_mm=point, relations=saved,
                error_mm=dist(accepted, hovered["point_mm"]), images=capture,
                native_reopen=True, undo_redo=True, undo_steps=1, presses=len(POINTERS))
