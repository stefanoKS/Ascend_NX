"""Restore the edited feature's consumed Work Part inputs only while picking."""

from core.design import DEFAULT_COLOR
from core.frames import ABS


def restore_inputs(p, sources, owners):
    work = p.d.work
    v = p.window.view
    for owner in sorted(o for o in owners if o):
        if (owner not in p.d.active.shapes or owner in sources or owner in v.hidden
                or work + "@" + owner in v.hidden or owner not in p.eligible
                or owner in p.d.active.outputs):
            continue
        data = p.entries[owner]
        if (data.get("hidden") or set(data.get("layers", (1,))).intersection(v.hidden_layers)
                or v.isolation and v.isolation not in (owner, work, p.uid)
                and owner not in v.feature_groups.get(v.isolation, ())):
            continue
        sources[owner] = dict(id=owner, feature=owner, path=work, shape=p.d.active.shapes[owner],
                              color=data.get("color", DEFAULT_COLOR), frame=ABS,
                              layers=data.get("layers", (1,)), preview=False,
                              context=False, pickable=True)


def restore_paths(p, sources):
    """On Edit, make the old path available even after removing a row."""
    sources.pop(p.uid, None)
    args = p.original.get("args", {})
    owners = {args.get("section"), args.get("guide"), *args.get("station_sources", ()),
              *args.get("sections", ()), *args.get("guides", ())}
    restore_inputs(p, sources, owners)
