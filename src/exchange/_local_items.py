"""Keep local geometry on an assembly product in our own generated STEP files.

The host writes Part::Feature members of App::Part as assembly children. Each
local shape is staged in one identity-placed compound. Reattach the resulting
shape representation without an occurrence, leaving real components untouched.
"""

from collections import defaultdict
import re

from ._part_items import description


def type_local_items(table, rep, root, relation, presentation, add):
    # NX's AP242 reader can skip a generic representation or one placed
    # in a different context. Give each kind a representation of its own,
    # in the parent's context. Retain the staged geometry entity IDs.
    kinds = {
        "MANIFOLD_SOLID_BREP": "ADVANCED_BREP_SHAPE_REPRESENTATION",
        "BREP_WITH_VOIDS": "ADVANCED_BREP_SHAPE_REPRESENTATION",
        "SHELL_BASED_SURFACE_MODEL": "MANIFOLD_SURFACE_SHAPE_REPRESENTATION",
        "GEOMETRIC_CURVE_SET": "GEOMETRICALLY_BOUNDED_WIREFRAME_SHAPE_REPRESENTATION",
        "GEOMETRIC_SET": "GEOMETRICALLY_BOUNDED_SURFACE_SHAPE_REPRESENTATION",
    }
    groups = defaultdict(list)
    for item in table.refs[rep][:-1]:
        if item in table.kinds["AXIS2_PLACEMENT_3D"]:
            continue
        name = next((target for key, target in kinds.items() if item in table.kinds[key]), None)
        if not name:
            raise ValueError("Unsupported shape item in a local STEP representation")
        groups[name].append("#" + item)
    if not groups:
        raise ValueError("An assembly local representation has no geometry")
    context = table.refs[root][-1]
    for i, (kind, items) in enumerate(groups.items()):
        label = f"{kind}('',({','.join(items)}),#{context})"
        if i == 0:
            table.rows[rep] = f"#{rep} = {label};"
            table.rows[relation] = (
                f"#{relation} = SHAPE_REPRESENTATION_RELATIONSHIP('','',#{root},#{rep});"
            )
        else:
            key = add(label)
            add(f"SHAPE_REPRESENTATION_RELATIONSHIP('','',#{root},{key})")
    if presentation:
        table.rows[presentation] = re.sub(r"#\d+\);$", f"#{context});", table.rows[presentation])


def attach(table, bodies, quote, string, presentations, add):
    auxiliary = {k: v for k, v in bodies.items() if v.get("local_compound")}
    if not auxiliary:
        return
    refs = dict(table.refs)
    # These extra records are needed only for our generated XDE structure.
    for kind, keys in table.kinds.items():
        if (
            kind.startswith(
                ("CC_DESIGN", "CONTEXT_DEPENDENT_SHAPE", "ITEM_DEFINED_TRANSFORMATION", "APPLIED_")
            )
            or kind == ""
        ):
            for k in keys:
                refs[k] = re.findall(r"#(\d+)", string.sub("", table.rows[k]))[1:]
    users = defaultdict(set)
    for k, targets in refs.items():
        for child in targets:
            users[child].add(k)

    catalog = {}
    for k in table.kinds["SHAPE_DEFINITION_REPRESENTATION"]:
        binding, rep = refs[k][:2]
        product = table.product(refs[binding][0])
        catalog[product] = rep

    uses = {}
    for k in table.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]:
        parent, child = (table.product(key) for key in refs[k][:2])
        if child in auxiliary:
            if child in uses:
                raise ValueError("Local STEP shape was instanced by the translator")
            uses[child] = (parent, k)

    def only(source, kind):
        choices = users[source].intersection(table.kinds[kind])
        if len(choices) != 1:
            raise ValueError("Cannot identify the generated local STEP relationship")
        return next(iter(choices))

    drop = set()
    for child, body in auxiliary.items():
        if child not in uses:
            raise ValueError("Cannot find the local shape in the generated assembly")
        parent, occurrence = uses[child]
        root = catalog[parent]
        rep = catalog[child]
        link = only(occurrence, "PRODUCT_DEFINITION_SHAPE")
        context = only(link, "CONTEXT_DEPENDENT_SHAPE_REPRESENTATION")
        relation = refs[context][0]
        transform = refs[relation][-1]
        if (
            set(refs[relation][:-1]) != {rep, root}
            or transform not in table.kinds["ITEM_DEFINED_TRANSFORMATION"]
            or users[transform] != {relation}
            or users[relation] != {context}
        ):
            raise ValueError("Ambiguous local STEP transform")
        # Only a newly staged, identity-placed holder may be removed here.
        # Leave the parent origin and axes used by any other links alone.
        axis = refs[transform][-1]
        if axis != refs[root][0] and users[axis] == {root, transform}:
            items = [i for i in refs[root][:-1] if i != axis]
            if not items:
                raise ValueError("Missing origin on the parent STEP representation")
            axes = ",".join("#" + key for key in items)
            table.rows[root] = f"#{root} = SHAPE_REPRESENTATION('',({axes}),#{refs[root][-1]});"
            drop.add(axis)
            users[axis].discard(root)
        drop.update((child, relation, transform))
        if len(body["owners"]) > 1:
            info = quote(description(body))
            fields = iter((*[quote(n) for n in table.strings(parent)[:2]], info))
            table.rows[parent] = string.sub(lambda _: next(fields), table.rows[parent], count=3)

        # AP203 links separate BRep and surface representations to an
        # origin-only holder. Attach each directly to its real product.
        links = users[rep].intersection(table.kinds["SHAPE_REPRESENTATION_RELATIONSHIP"])
        if links:
            if any(i not in table.kinds["AXIS2_PLACEMENT_3D"] for i in refs[rep][:-1]):
                raise ValueError("Unexpected combination of local representation items")
            for k in links:
                table.rows[k] = re.sub(r"#" + rep + r"(?!\d)", "#" + root, table.rows[k])
                users[rep].remove(k)
            drop.add(rep)
        else:
            if table.schema in ("AP242", "AP214"):
                type_local_items(table, rep, root, relation, presentations.get(child), add)
            else:
                table.rows[relation] = (
                    f"#{relation} = SHAPE_REPRESENTATION_RELATIONSHIP('','',#{root},#{rep});"
                )
            users[transform].discard(relation)
            drop.remove(relation)
            # The occurrence's product definition shape is removed below.
            drop.add(context)
    # Cascade through the auxiliary product definition, assignment and
    # occurrence records. Never remove a real product, use or representation.
    todo = list(drop)
    while todo:
        old = todo.pop()
        for k in users[old] - drop:
            todo.append(k)
            drop.add(k)
    real = (set(table.products) - auxiliary.keys()) | (
        set(table.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]) - {use for _, use in uses.values()}
    )
    if drop.intersection(real) or drop.intersection(
        catalog[p] for p in table.products if p not in auxiliary
    ):
        raise ValueError("Local STEP transfer would change the assembly tree")
    for key in drop:
        del table.rows[key]
