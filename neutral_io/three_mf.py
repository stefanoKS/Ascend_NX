"""3MF core mesh resources, rigid components and build instances."""

from dataclasses import dataclass
from pathlib import PurePosixPath
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from defusedxml.ElementTree import fromstring
import numpy as np

from core.frames import ABS, basis
from . import factor, input_path, staging
from .facets import check, validate, MAX_TRIANGLES


CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
MODEL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MIME = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"
NAMES = {
    "mm": "millimeter",
    "cm": "centimeter",
    "um": "micron",
    "in": "inch",
    "ft": "foot",
    "m": "meter",
}
NS = "{" + CORE + "}"


@dataclass
class Resource:
    name: str
    mesh: tuple | None = None
    children: tuple = ()


def _transform(raw, unit):
    if raw is None:
        return ABS
    values = np.asarray([float(x) for x in raw.split()])
    if values.size != 12 or not np.isfinite(values).all():
        raise ValueError("A 3MF placement requires twelve finite numbers")
    axes = values[:9].reshape(3, 3)
    if np.linalg.det(axes) <= 0 or not np.allclose(axes @ axes.T, np.eye(3), rtol=0, atol=1e-7):
        raise ValueError(
            "Only proper rigid 3MF transforms are supported. Remove scaling, reflection or shear"
        )
    # 3MF writes row-vector matrices. Each row is one local basis vector.
    return basis(
        tuple((values[9:] * factor(unit)).tolist()),
        tuple(axes[0].tolist()),
        tuple(axes[1].tolist()),
    )


def _placement(ref, unit):
    identifier, frame = ref
    values = (*frame.x, *frame.y, *frame.z, *(k / factor(unit) for k in frame.o))
    return dict(objectid=str(identifier), transform=" ".join(format(x, ".17g") for x in values))


def _load(path):
    try:
        with ZipFile(input_path(path)) as archive:
            if len(archive.infolist()) > 2048 or len(set(archive.namelist())) != len(
                archive.namelist()
            ):
                raise ValueError("Oversized or duplicate 3MF package entries")

            def xml(name, limit):
                if archive.getinfo(name).file_size > limit:
                    raise ValueError("Oversized 3MF XML part")
                return fromstring(archive.read(name), forbid_dtd=True)

            rels = xml("_rels/.rels", 1024 * 1024)
            paths = [r for r in rels.findall("{" + REL + "}Relationship") if r.get("Type") == MODEL]
            if len(paths) != 1 or paths[0].get("TargetMode", "Internal") != "Internal":
                raise ValueError("Expected a single embedded 3MF model")
            name = paths[0].attrib["Target"].lstrip("/")
            if ".." in PurePosixPath(name).parts or "\\" in name:
                raise ValueError("Invalid model location")
            types = xml("[Content_Types].xml", 1024 * 1024)
            if not any(
                e.get("ContentType") == MIME
                and (
                    e.get("PartName") == "/" + name or e.get("Extension") == name.rpartition(".")[2]
                )
                for e in types
            ):
                raise ValueError("Missing model content type")
            return xml(name, 128 * 1024 * 1024)
    except (RuntimeError, KeyError, ET.ParseError, BadZipFile, NotImplementedError) as exc:
        raise ValueError("Unreadable or incomplete 3MF package") from exc


def _mesh(node, scale):
    vertices = node.find(NS + "vertices")
    triangles = node.find(NS + "triangles")
    if vertices is None or triangles is None:
        raise ValueError("3MF mesh needs vertices and triangles")
    points = [
        tuple(float(v.attrib[k]) * scale for k in "xyz") for v in vertices.findall(NS + "vertex")
    ]
    faces = [
        tuple(int(t.attrib[k]) for k in ("v1", "v2", "v3"))
        for t in triangles.findall(NS + "triangle")
    ]
    data = validate(points, faces)
    check(data, True)
    return data


def read(path):
    model = _load(path)
    if model.tag != NS + "model" or model.get("requiredextensions", "").strip():
        raise ValueError("Choose a 3MF core model without required extensions")
    unit = {v: k for k, v in NAMES.items()}.get(model.get("unit", "millimeter"))
    scale = factor(unit)
    definitions = {}
    resources = model.find(NS + "resources")
    build = model.find(NS + "build")
    if resources is None or build is None or len(resources) > 10000:
        raise ValueError("Expected 3MF resources and build items")

    def ref(element):
        idx = int(element.attrib["objectid"])
        if idx not in definitions:
            raise ValueError("Missing, forward or cyclic 3MF component reference")
        return idx, _transform(element.get("transform"), unit)

    try:
        total = 0
        for source in resources.findall(NS + "object"):
            idx = int(source.attrib["id"])
            if idx < 1 or idx in definitions or source.get("type", "model") != "model":
                raise ValueError("Expected distinct positive object IDs and model-type resources")
            name = source.get("name") or f"Object {idx}"
            children = source.findall(NS + "components")
            meshes = source.findall(NS + "mesh")
            if len(meshes) + len(children) != 1:
                raise ValueError("Choose either mesh or component geometry for each resource")
            if meshes:
                data = _mesh(meshes[0], scale)
                total += len(data[1])
                if total > MAX_TRIANGLES:
                    raise ValueError("3MF transfer exceeds 500,000 triangles")
                definitions[idx] = Resource(name, mesh=data)
            else:
                refs = tuple(ref(c) for c in children[0].findall(NS + "component"))
                if not refs:
                    raise ValueError("Empty 3MF component list")
                definitions[idx] = Resource(name, children=refs)
        items = tuple(ref(item) for item in build.findall(NS + "item"))
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Malformed 3MF model resource") from exc
    if not items:
        raise ValueError("The 3MF build is empty")
    reachable = set()
    instances = 0

    def visit(ref, depth=0):
        nonlocal instances
        instances += 1
        if instances > 50000 or depth > 55:
            raise ValueError("3MF structure is too large or deeply nested")
        reachable.add(ref[0])
        for child in definitions[ref[0]].children:
            visit(child, depth + 1)

    for item in items:
        visit(item)
    warnings = [
        "Only rigid placements and mesh geometry transfer. Materials, production settings and appearance are excluded."
    ]
    if len(definitions) > len(reachable):
        warnings.append(
            f"{len(definitions) - len(reachable)} resources outside the build were omitted."
        )
        definitions = {key: value for key, value in definitions.items() if key in reachable}
    total = sum(len(v.mesh[1]) for v in definitions.values() if v.mesh is not None)
    report = dict(
        format="3MF",
        units=unit,
        triangles=total,
        definitions=len(definitions),
        instances=instances,
        watertight=True,
        warnings=warnings,
    )
    return definitions, items, report


def _xml(node):
    return ET.tostring(node, encoding="utf-8", xml_declaration=True)


def _verify(before, after):
    if len(before) != len(after):
        raise ValueError("3MF instance count changed during transfer")
    for (i, a), (j, b) in zip(before, after):
        if i != j or not np.allclose(
            [a.o, a.x, a.y, a.z], [b.o, b.x, b.y, b.z], rtol=1e-12, atol=1e-9
        ):
            raise ValueError("3MF occurrence placement changed during transfer")


def write(path, definitions, items, unit):
    scale = factor(unit)
    model = ET.Element("model", {"xmlns": CORE, "unit": NAMES[unit], "xml:lang": "und"})
    resources = ET.SubElement(model, "resources")
    for key, record in definitions.items():
        obj = ET.SubElement(resources, "object", id=str(key), type="model", name=record.name)
        if record.mesh is not None:
            check(record.mesh, True)
            part = ET.SubElement(obj, "mesh")
            vertices = ET.SubElement(part, "vertices")
            for row in record.mesh[0] / scale:
                ET.SubElement(
                    vertices, "vertex", {k: format(x, ".17g") for k, x in zip("xyz", row)}
                )
            triangles = ET.SubElement(part, "triangles")
            for a, b, c in record.mesh[1]:
                ET.SubElement(triangles, "triangle", v1=str(a), v2=str(b), v3=str(c))
        else:
            children = ET.SubElement(obj, "components")
            for child in record.children:
                ET.SubElement(children, "component", _placement(child, unit))
    build = ET.SubElement(model, "build")
    for item in items:
        ET.SubElement(build, "item", _placement(item, unit))
    types = ET.Element(
        "Types", xmlns="http://schemas.openxmlformats.org/package/2006/content-types"
    )
    ET.SubElement(
        types,
        "Default",
        Extension="rels",
        ContentType="application/vnd.openxmlformats-package.relationships+xml",
    )
    ET.SubElement(types, "Default", Extension="model", ContentType=MIME)
    relationships = ET.Element("Relationships", xmlns=REL)
    ET.SubElement(relationships, "Relationship", Target="/3D/3dmodel.model", Id="model", Type=MODEL)
    with staging(path, ".3mf") as file:
        with ZipFile(file, "w", ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", _xml(types))
            archive.writestr("_rels/.rels", _xml(relationships))
            archive.writestr("3D/3dmodel.model", _xml(model))
        restored, roots, report = read(file)
        if definitions.keys() != restored.keys() or unit != report["units"]:
            raise ValueError("3MF definition or unit mismatch during transfer")
        _verify(items, roots)
        for key, original in definitions.items():
            result = restored[key]
            _verify(original.children, result.children)
            if original.mesh is not None and (
                not np.array_equal(original.mesh[1], result.mesh[1])
                or not np.allclose(original.mesh[0], result.mesh[0], rtol=1e-12, atol=1e-10)
            ):
                raise ValueError("3MF triangle geometry changed during transfer")
    return report
