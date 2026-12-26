"""A bounded parser for one self-contained, static, rigid triangle scene."""

from dataclasses import dataclass
import json
import math
from struct import unpack_from

import numpy as np

from neutral_io import facets
from .common import (
    BASIS,
    MAX_BYTES,
    MAX_COORD,
    MAX_DEPTH,
    MAX_EXPANDED,
    MAX_IMPORT,
    MAX_JSON,
    MAX_NODES,
    MAX_TRIANGLES,
    Summary,
    decode_frame,
    linear_to_srgb,
    number,
    path_for,
    vector,
)


@dataclass
class Primitive:
    name: str
    data: tuple
    color: list
    opacity: float
    key: tuple


@dataclass
class Scene:
    roots: list
    nodes: list
    frames: list
    meshes: list
    names: list
    report: Summary


def _pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate GLB JSON property")
    return result


def _check(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("asset"), dict)
        or data["asset"].get("version") != "2.0"
    ):
        raise ValueError("Choose a glTF 2.0 binary asset")
    if data["asset"].get("minVersion", "2.0") != "2.0":
        raise ValueError("Unsupported minimum glTF version")
    if set(data) & {
        "images",
        "textures",
        "animations",
        "skins",
        "cameras",
        "extensionsRequired",
        "extensionsUsed",
    }:
        raise ValueError(
            "Use one static triangle scene without textures, animation, cameras or extensions"
        )
    stack = [(data, 0)]
    total = 0
    while stack:
        item, depth = stack.pop()
        total += 1
        if depth > 64 or total > 600000:
            raise ValueError("Excessive GLB JSON nesting or size")
        if isinstance(item, dict):
            if {"uri", "extensions"} & item.keys():
                raise ValueError("External resources, data URIs and extensions are excluded")
            stack.extend((v, depth + 1) for v in item.values())
        elif isinstance(item, list):
            stack.extend((v, depth + 1) for v in item)
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError("Non-finite GLB number")
        elif isinstance(item, str) and any(0xD800 <= ord(x) <= 0xDFFF for x in item):
            raise ValueError("Invalid Unicode in GLB text")


def unpack(content):
    if not 32 <= len(content) <= MAX_BYTES:
        raise ValueError("Choose a binary GLB between 32 bytes and 64 MiB")
    magic, version, size = unpack_from("<4sII", content)
    if magic != b"glTF" or version != 2 or size != len(content):
        raise ValueError("Invalid GLB 2 header or file length")
    offset = 12
    chunks = []
    for expected in (b"JSON", b"BIN\x00"):
        if offset + 8 > size:
            raise ValueError("Missing GLB chunk")
        length, kind = unpack_from("<I4s", content, offset)
        offset += 8
        if length % 4 or not length or kind != expected or offset + length > size:
            raise ValueError("Invalid GLB chunk type, length or padding")
        chunks.append(memoryview(content)[offset : offset + length])
        offset += length
    if offset != size or len(chunks[0]) > MAX_JSON:
        raise ValueError("Use only the JSON and BIN chunks and up to 8 MiB of JSON")
    try:
        data = json.loads(bytes(chunks[0]).decode("utf-8"), object_pairs_hook=_pairs)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid GLB metadata") from exc
    _check(data)
    buffers = _records(data, "buffers", 1)
    length = number(buffers[0]["byteLength"], "buffer size", minimum=1)
    if not 0 <= len(chunks[1]) - length <= 3 or any(chunks[1][length:]):
        raise ValueError("GLB buffer size or padding mismatch")
    return data, chunks[1][:length]


def _records(data, key, limit, optional=False):
    if optional and key not in data:
        return []
    group = data[key]
    if (
        not isinstance(group, list)
        or not 1 <= len(group) <= limit
        or not all(isinstance(r, dict) for r in group)
    ):
        raise ValueError("Invalid or excessive " + key)
    return group


def _ref(group, value, name):
    return group[number(value, name, maximum=len(group) - 1)]


def _label(value, default):
    if value is None:
        return default
    if not isinstance(value, str):
        raise ValueError("Use a text label for each node and mesh")
    return " ".join("".join(c if c.isprintable() else " " for c in value).split())[:100] or default


class Accessors:
    def __init__(self, meta, blob):
        self.views = _records(meta, "bufferViews", 50000)
        self.records = _records(meta, "accessors", 50000)
        self.blob = blob
        for view in self.views:
            number(view["buffer"], "buffer number", maximum=0)
            offset = number(view.get("byteOffset", 0), "buffer offset")
            size = number(view["byteLength"], "buffer length", minimum=1)
            if offset + size > len(blob):
                raise ValueError("A GLB buffer view exceeds the binary data")
        self.decoded_counts = {}
        self.attributes = {}

    def read(self, uid, role):
        record = _ref(self.records, uid, "accessor number")
        view = _ref(self.views, record["bufferView"], "view number")
        if "sparse" in record or record.get("normalized", False) is not False:
            raise ValueError("Use dense, non-normalized accessors")
        component_type = number(record["componentType"], "component type")
        scalar = role == "indices"
        if (
            scalar
            and component_type not in (5121, 5123, 5125)
            or not scalar
            and component_type != 5126
        ):
            raise ValueError("Use float32 vertex data and unsigned triangle indices")
        dtype = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[component_type])
        width = 1 if scalar else 2 if role == "TEXCOORD_0" else 3
        components = "SCALAR" if scalar else "VEC" + str(width)
        if record["type"] != components:
            raise ValueError("Unexpected " + role + " vector width")
        count = number(record["count"], "accessor count", minimum=1, maximum=MAX_TRIANGLES * 3)
        local = number(record.get("byteOffset", 0), "accessor byte offset")
        start = view.get("byteOffset", 0) + local
        length = width * dtype.itemsize
        stride = number(view.get("byteStride", length), "byte stride", minimum=length, maximum=252)
        if (
            start % dtype.itemsize
            or local % dtype.itemsize
            or stride % dtype.itemsize
            or "byteStride" in view
            and (scalar or stride % 4)
        ):
            raise ValueError("Misaligned GLB accessor")
        if local + stride * (count - 1) + length > view["byteLength"]:
            raise ValueError("GLB accessor exceeds its buffer view")
        self.decoded_counts[role] = self.decoded_counts.get(role, 0) + count
        if self.decoded_counts[role] > MAX_TRIANGLES * 3:
            raise ValueError("Too many GLB values for " + role)
        values = np.ndarray(
            (count, width),
            dtype=dtype,
            buffer=self.blob,
            offset=start,
            strides=(stride, dtype.itemsize),
        )
        if scalar:
            if count % 3 or values.max() == np.iinfo(dtype).max:
                raise ValueError("Invalid GLB triangle indices")
        else:
            if not np.isfinite(values).all():
                raise ValueError("Non-finite GLB vertex data")
            if role == "POSITION":
                for key, actual in (("min", values.min(axis=0)), ("max", values.max(axis=0))):
                    limit = vector(record[key], 3, "position bounds")
                    if np.max(abs(limit)) * 1000 > MAX_COORD or not np.allclose(
                        limit, actual, rtol=1e-6, atol=1e-9
                    ):
                        raise ValueError("Invalid GLB position bounds")
        return values

    def attribute(self, value, role, count):
        key = number(value, "attribute index"), role
        if key not in self.attributes:
            data = self.read(value, role)
            if role == "NORMAL" and not np.allclose(
                np.linalg.norm(data.astype(float), axis=1), 1, rtol=1e-4
            ):
                raise ValueError("Expected unit GLB normals")
            self.attributes[key] = len(data)
        if self.attributes[key] != count:
            raise ValueError("GLB attribute and position counts differ")


def _material(material):
    pbr = material.get("pbrMetallicRoughness", {})
    if not isinstance(pbr, dict) or any("Texture" in key for key in (*pbr, *material)):
        raise ValueError("Choose plain base colors without textures")
    rgba = vector(pbr.get("baseColorFactor", [1] * 4), 4, "base color")
    mode = material.get("alphaMode", "OPAQUE")
    if min(rgba) < 0 or max(rgba) > 1 or mode not in ("OPAQUE", "BLEND"):
        raise ValueError("Choose an opaque or blended RGBA base color in 0–1")
    return linear_to_srgb(rgba[:3]), float(rgba[3] if mode == "BLEND" else 1)


def _tree(meta):
    nodes = _records(meta, "nodes", MAX_NODES)
    scene = _records(meta, "scenes", 1)[0]
    number(meta.get("scene", 0), "scene index", maximum=0)
    visited = set()
    frames = [None] * len(nodes)

    def visit(ids, depth):
        if depth > MAX_DEPTH or not isinstance(ids, list) or not ids:
            raise ValueError("Invalid or over-deep GLB node hierarchy")
        for key in ids:
            node = _ref(nodes, key, "node number")
            if key in visited:
                raise ValueError("GLB nodes must form a tree without cycles or multiple parents")
            visited.add(key)
            if {"camera", "skin", "weights"} & node.keys():
                raise ValueError("Choose static rigid nodes")
            frames[key] = decode_frame(node)
            node["name"] = _label(node.get("name"), f"Component {key + 1}")
            if "children" in node:
                visit(node["children"], depth + 1)
            elif "mesh" not in node:
                raise ValueError("Each GLB leaf needs a triangle mesh")

    visit(scene["nodes"], 1)
    if len(visited) != len(nodes):
        raise ValueError("Remove nodes outside the active GLB scene")
    return scene["nodes"], nodes, frames


def _decode(content, for_import):
    meta, blob = unpack(content)
    roots, nodes, frames = _tree(meta)
    accessors = Accessors(meta, blob)
    colors = [_material(r) for r in _records(meta, "materials", 20000, True)]
    meshes = []
    names = []
    cache = {}
    triangles = 0
    for i, mesh in enumerate(_records(meta, "meshes", MAX_NODES)):
        if "weights" in mesh:
            raise ValueError("Morph targets are unsupported")
        label = _label(mesh.get("name"), f"Mesh {i + 1}")
        names.append(label)
        parts = []
        for n, primitive in enumerate(_records(mesh, "primitives", 10000)):
            attributes = primitive["attributes"]
            if (
                number(primitive.get("mode", 4), "primitive type") != 4
                or "targets" in primitive
                or not isinstance(attributes, dict)
                or attributes.keys() - {"POSITION", "NORMAL", "TEXCOORD_0"}
            ):
                raise ValueError("Choose static triangles with uniform material colors")
            pid = number(attributes["POSITION"], "position index")
            tid = number(primitive["indices"], "triangle index") if "indices" in primitive else None
            identity = (pid, tid)
            if identity not in cache:
                positions = accessors.read(pid, "POSITION")
                cells = (
                    accessors.read(tid, "indices").ravel()
                    if tid is not None
                    else np.arange(len(positions))
                )
                if len(cells) % 3 or cells.max() >= len(positions):
                    raise ValueError("GLB index outside the position table")
                triangles += len(cells) // 3
                if (
                    triangles > MAX_TRIANGLES
                    or for_import
                    and (triangles > MAX_IMPORT or len(cells) > 3 * facets.DISPLAY_LIMIT)
                ):
                    raise ValueError(
                        "Coarsen the GLB. Import allows 50,000 distinct triangles and 20,000 per primitive."
                    )
                used, cell_ids = np.unique(cells, return_inverse=True)
                points = (positions[used].astype(float) @ BASIS) * 1000
                # Positions split by normals or UV seams represent one display point.
                points, mapping = np.unique(points, axis=0, return_inverse=True)
                data = facets.validate(points, mapping.ravel()[cell_ids.ravel()].reshape((-1, 3)))
                if for_import:
                    facets.check(data, False)
                cache[identity] = (data, len(positions))
            data, count = cache[identity]
            for role in ("NORMAL", "TEXCOORD_0"):
                if role in attributes:
                    accessors.attribute(attributes[role], role, count)
            color, opacity = (
                _ref(colors, primitive["material"], "material index")
                if "material" in primitive
                else ([1.0, 1.0, 1.0], 1.0)
            )
            extras = primitive.get("extras")
            name = _label(
                extras.get("name") if isinstance(extras, dict) else None,
                label if n == 0 else label[:92] + f" {n + 1}",
            )
            parts.append(Primitive(name, data, color, opacity, identity))
        meshes.append(parts)
    uses = expanded = 0
    used = set()
    sizes = [sum(len(item.data[1]) for item in mesh) for mesh in meshes]
    for node in nodes:
        if "mesh" in node:
            expanded += _ref(sizes, node["mesh"], "mesh index")
            uses += 1
            used.add(node["mesh"])
    if len(used) != len(meshes) or expanded > MAX_EXPANDED:
        raise ValueError(
            "Remove unplaced meshes or reduce the expanded scene below five million triangles"
        )
    return Scene(
        roots,
        nodes,
        frames,
        meshes,
        names,
        Summary(len(nodes), len(meshes), uses, triangles, expanded, len(colors)),
    )


def decode(content, *, for_import=True):
    try:
        return _decode(content, for_import)
    except (
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        ArithmeticError,
        np.linalg.LinAlgError,
    ) as exc:
        raise ValueError("Invalid GLB data · " + str(exc)) from exc


def read(path):
    file = path_for(path)
    with file.open("rb") as handle:
        return decode(handle.read(MAX_BYTES + 1))
