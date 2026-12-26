"""A parameter-driven mounting rail using ordinary block and hole features."""

from assembly.links import member_kind
from core.design import feature, valid_name
from core.display import work_layer


RAIL = dict(length="120 mm", width="32 mm", height="8 mm", inset="12 mm", diameter="8 mm")


def check_rail(q, rule):
    count = rule["count"]
    if type(count) is not int or not 2 <= count <= 24 or set(rule["parameters"]) != set(RAIL):
        raise ValueError("A rail needs 2 to 24 holes and five dimensions")
    v = {key: q.read(form, "length") for key, form in rule["parameters"].items()}
    if (
        min(v.values()) <= 0
        or v["width"] <= v["diameter"]
        or 2 * v["inset"] <= v["diameter"]
        or v["length"] - 2 * v["inset"] <= (count - 1) * v["diameter"]
    ):
        raise ValueError("Use positive rail dimensions. Leave space around and between the bores.")


def rail(doc, name, plane, count, dimensions):
    name = valid_name(name.strip())
    if not name.isidentifier() or name.startswith("_") or len(name) > 40:
        raise ValueError("Use a short parameter prefix beginning with a letter")
    if member_kind(doc, doc.target, plane) != "plane":
        raise ValueError("Select a support plane for the rail")
    n = doc.result.quantities.read(count, None)
    if not n.is_integer():
        raise ValueError("Enter a whole number of bores")
    n = int(n)
    check_rail(doc.result.quantities, dict(count=n, parameters=dimensions))
    graph = doc.design
    params = doc.meta["parameters"]
    p = {key: name + "_" + key for key in RAIL}
    for key, identifier in p.items():
        if identifier in params:
            raise ValueError(
                "Use a new rail prefix. The expression " + identifier + " already exists."
            )
        params[identifier] = ["length", dimensions[key]]
    base = feature(
        "block",
        name + " · Blank",
        dict(
            plane=plane,
            x="-" + p["length"] + "/2",
            y="-" + p["width"] + "/2",
            z=0,
            length=p["length"],
            width=p["width"],
            height=p["height"],
        ),
        rail_rule=dict(count=n, parameters=p),
    )
    records = [base]
    for i in range(n):
        x = f"({p['length']}/2-{p['inset']})*({2 * i + 1 - n})/{n - 1}"
        records.append(
            feature(
                "hole",
                f"{name} · Bore {i + 1}",
                dict(
                    plane=plane,
                    target=records[-1]["id"],
                    x=x,
                    y=0,
                    diameter=p["diameter"],
                    through=True,
                    reverse=True,
                ),
            )
        )
    layer = work_layer(graph)
    if layer != 1:
        for rec in records:
            rec["layer"] = layer
    graph[doc.target]["features"].extend(records)
    return doc.plan_design(graph, records[-1]["id"], parameters=params)
