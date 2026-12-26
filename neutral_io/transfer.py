"""Translate neutral geometry into disposable work-part changes and checked exports."""

from pathlib import Path

from core.design import component, feature, packed_shape, part, token, valid_name
from core.display import work_layer
from core.frames import ABS
from . import dxf, facets, iges, stl, three_mf


SUFFIXES = {"iges": (".igs", ".iges"), "stl": (".stl",), "3mf": (".3mf",), "dxf": (".dxf",)}


def file_type(path):
    suffix = Path(path).suffix.lower()
    for k, options in SUFFIXES.items():
        if suffix in options:
            return k
    raise ValueError("Use an IGES, STL, 3MF or DXF file extension")


def _name(label):
    return valid_name(" ".join(str(label).split())[:100] or "Geometry")


def _definition(mesh, unit, name, layer):
    attrs = {"construction": True}
    if layer != 1:
        attrs["layer"] = layer
    return feature("facet_mesh", _name(name), facets.encode(mesh, "3MF", unit), **attrs)


def _import_3mf(doc, path):
    resources, roots, report = three_mf.read(path)
    design = doc.design
    layer = work_layer(design)
    # An unplaced single build item belongs directly to the active part.
    # Additional items and positioned roots remain distinct occurrences.
    root = roots[0][0] if len(roots) == 1 and roots[0][1] == ABS else None
    mapping = {key: doc.target if key == root else token("P") for key in resources}
    if sum(len(o.mesh[1]) for o in resources.values() if o.mesh is not None) > 50000:
        raise ValueError("Use a coarser 3MF model of at most 50,000 distinct triangles for import")

    def add(parent, refs):
        for uid, pose in refs:
            parent["components"].append(component(mapping[uid], _name(resources[uid].name), pose))

    for key, record in resources.items():
        if key != root:
            design[mapping[key]] = part(_name(record.name))
        parent = design[mapping[key]]
        if record.mesh is not None:
            parent["features"].append(_definition(record.mesh, report["units"], record.name, layer))
        else:
            add(parent, record.children)
    active = design[doc.target]
    if root is None:
        add(active, roots)
    uid = (
        active["features"][-1]["id"]
        if root is not None and resources[root].mesh is not None
        else active["components"][-1]["id"]
    )
    return doc.plan_design(design, uid), report


def plan_import(doc, path, *, unit=None, frame=ABS, closed=True, join=False):
    """Preview only. The caller may commit the returned Change as one operation."""
    kind = file_type(path)
    title = _name(Path(path).stem)
    if kind == "3mf":
        return _import_3mf(doc, path)
    if kind == "stl":
        data, report = stl.read(path, unit, closed)
        record = facets.encode(data, "STL", unit)
        return doc.plan_feature("facet_mesh", title, record, construction=True), report
    if kind == "dxf":
        shape, report = dxf.read(path, unit, frame)
    else:
        shape, report = iges.read(path, join)
    args = dict(brep=packed_shape(shape), format=report["format"], units=report["units"])
    return doc.plan_feature("imported", title, args), report


def plan_conversion(doc, target):
    if target not in doc.active.facets:
        raise ValueError("Choose a reference mesh in this work part")
    change = doc.plan_feature("convert_mesh", "Faceted solid", dict(target=target))
    shape = change.model.parts[doc.target].shapes[change.uid]
    report = dict(
        format="Faceted solid",
        units="mm",
        solids=len(shape.Solids),
        faces=len(shape.Faces),
        volume_mm3=shape.Volume,
        warnings=["Coplanar triangles are combined. Curved surfaces remain faceted."],
    )
    return change, report


def _mesh(record, shape, deflection, angle):
    from faceted.fields import MESH_OPS

    if record["op"] == "facet_mesh":
        return facets.decode(record["args"])
    if record["op"] in MESH_OPS:
        return facets.validate(*shape.copy().tessellate(0.1))
    return facets.tessellate(shape, deflection, angle)


def _assembly(doc, path, deflection, angle):
    model = doc.model
    design = doc.design
    definitions = {}
    resources = {}
    skipped = 0

    def register(record):
        idx = len(resources) + 1
        resources[idx] = record
        return idx

    def visit(current):
        nonlocal skipped
        owner = model.owners[current]
        state = model.at(current)
        key = owner, getattr(state, "installed_key", owner)
        if key in definitions:
            return definitions[key]
        product = design[owner]
        members = []
        for uid, record in state.outputs.items():
            shape = state.shapes[uid]
            if uid not in state.facets:
                if record.get("construction") or not shape.Faces:
                    skipped += 1
                    continue
                if not shape.Solids:
                    raise ValueError(f"{record['name']} is a sheet. Choose a closed body for 3MF")
            data = _mesh(record, shape, deflection, angle)
            facets.check(data, True)
            members.append((register(three_mf.Resource(record["name"], mesh=data)), ABS))
        for child in product["components"]:
            cid = child["id"]
            if cid in state.poses:
                node = "/".join(filter(None, (current, cid)))
                members.append((visit(node), state.poses[cid]))
        if not members:
            raise ValueError(product["name"] + " has no closed bodies to export")
        if len(members) == 1 and not state.poses:
            idx = members[0][0]
            resources[idx].name = product["name"]
        else:
            idx = register(three_mf.Resource(product["name"], children=tuple(members)))
        definitions[key] = idx
        return idx

    root = visit(path)
    return resources, [(root, ABS)], skipped


def export(
    doc,
    path,
    target,
    *,
    unit="mm",
    frame=ABS,
    closed=True,
    deflection=0.1,
    angle=0.35,
    display_root="",
):
    """Only 3MF takes a product scope. The other choices export one work-part feature."""
    kind = file_type(path)
    if kind == "3mf" and target in ("@work", "@display"):
        scope = doc.work if target == "@work" else display_root
        if scope not in doc.model.owners:
            raise ValueError("The chosen product is unavailable")
        definitions, roots, skipped = _assembly(doc, scope, deflection, angle)
        report = three_mf.write(path, definitions, roots, unit)
        report["warnings"].append(
            f"Included hidden bodies at solved placements. Skipped {skipped} construction or curve features."
        )
        return report
    if target not in doc.active.shapes:
        raise ValueError("Choose one geometry feature in this work part")
    record = next(r for r in doc.design[doc.target]["features"] if r["id"] == target)
    shape = doc.active.shapes[target]
    if target in doc.active.facets and kind not in ("stl", "3mf"):
        raise ValueError("Convert the reference mesh before exchanging boundary geometry")
    if kind == "iges":
        return iges.write(path, shape)
    if kind == "dxf":
        return dxf.write(path, shape, unit, frame)
    data = _mesh(record, shape, deflection, angle)
    if kind == "stl":
        return stl.write(path, data, unit, closed)
    return three_mf.write(path, {1: three_mf.Resource(record["name"], mesh=data)}, [(1, ABS)], unit)
