"""Restore the edited feature's consumed Work Part inputs only while picking."""

from assembly.components.representation import apply_representation
from core.design import DEFAULT_COLOR
from core.display import apply_display
from core.frames import ABS


def restore_inputs(p, sources, owners):
    work = p.d.work
    model = p.d.model
    v = p.window.view
    display = getattr(p.window, "display_root", "")
    if (work in model.unloaded
            or display and work != display and not work.startswith(display + "/")):
        return
    if work:
        path = ""
        for component in work.split("/"):
            path = path + "/" + component if path else component
            if path in v.hidden or model.occurrences[path].get("hidden"):
                return
    for owner in sorted(o for o in owners if o):
        if (owner not in p.d.active.shapes or owner in sources or owner in v.hidden
                or work + "@" + owner in v.hidden or owner not in p.eligible
                or owner in p.d.active.outputs):
            continue
        data = p.entries[owner]
        if (data.get("hidden") or v.isolation and v.isolation not in (owner, work, p.uid)
                and not work.startswith(v.isolation + "/")
                and owner not in v.feature_groups.get(v.isolation, ())):
            continue
        item = dict(id=owner, feature=owner, path=work, shape=p.d.active.shapes[owner],
                    color=data.get("color", DEFAULT_COLOR), frame=ABS, preview=False,
                    context=False, pickable=True)
        # A feature has one layer. The display code resolves the full set,
        # including occurrence layers, reference sets and display overrides.
        if (apply_display(model, item, data)
                and not v.hidden_layers.intersection(item["layers"])
                and apply_representation(model, item, work) and item["pickable"]):
            item["filter_color"] = item["color"]
            sources[owner] = item


def restore_paths(p, sources):
    """On Edit, make the old path available even after removing a row."""
    sources.pop(p.uid, None)
    args = p.original.get("args", {})
    owners = {args.get("section"), args.get("guide"), *args.get("station_sources", ()),
              *args.get("sections", ()), *args.get("guides", ())}
    restore_inputs(p, sources, owners)
