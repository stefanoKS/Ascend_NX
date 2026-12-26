"""Screen labels attached to model-space geometry. Persistent state lives in the model."""


def sync(view, model, work, scene, preview=""):
    view.annotation_hits = {}
    view.annotation_items = []
    if getattr(model, "annotations", None):
        from .labels import positions

        view.annotation_items = positions(model, work, scene, preview)


def paint(view):
    view.annotation_hits = {}
    if getattr(view, "annotation_items", None) and not view.overlay:
        from .labels import labels

        labels(view)


def hit(view, pos):
    if view.pick_filter not in ("all", "annotation") or view.overlay:
        return ""
    for uid, box in reversed(getattr(view, "annotation_hits", {}).items()):
        if box.contains(pos):
            return uid
    return ""
