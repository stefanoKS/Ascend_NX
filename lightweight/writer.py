"""Tessellate an isolated copy of each installed BRep and retain rigid scene instances."""

from dataclasses import replace
import json
from math import dist, isfinite, pi
from struct import pack

import numpy as np

from core.design import DEFAULT_COLOR
from core.frames import ABS
from core.rigid import pose
from neutral_io import staging
from neutral_io.transfer import _mesh
from .common import (
    BASIS,
    MAX_BYTES,
    MAX_COORD,
    MAX_DEPTH,
    MAX_JSON,
    MAX_NODES,
    MAX_TRIANGLES,
    matrix,
    path_for,
    srgb_to_linear,
)
from .reader import decode


def _chunk(kind, raw, pad):
    content = raw + pad * (-len(raw) % 4)
    return pack("<I4s", len(content), kind) + content


def _attributes(points, cells):
    """Keep sharp edges and average the normals on rounded runs."""
    p = (points @ BASIS.T / 1000).astype("<f4")
    if np.max(abs(points)) > MAX_COORD:
        raise ValueError("GLB vertex coordinates are out of range")
    a, b, c = p.astype(float)[cells.T]
    normals = np.cross(b - a, c - a)
    size = np.linalg.norm(normals, axis=1)
    if np.any(size == 0):
        raise ValueError(
            "A triangle collapses at GLB precision. Place geometry nearer its local origin."
        )
    normals /= size[:, None]
    average = np.zeros_like(p, dtype=float)
    for j in range(3):
        np.add.at(average, cells[:, j], normals)
    norms = np.linalg.norm(average, axis=1)
    average /= np.maximum(norms, 1e-15)[:, None]
    flat = cells.ravel()
    smooth = average[flat]
    face = np.repeat(normals, 3, axis=0)
    corner = np.where((np.einsum("ij,ij->i", face, smooth) > 0.8)[:, None], smooth, face)
    packed, mapping = np.unique(
        np.column_stack((p[flat], corner)).astype("<f4"), axis=0, return_inverse=True
    )
    indices = mapping.ravel().astype("<u2" if len(packed) <= 65535 else "<u4")
    return packed[:, :3], packed[:, 3:], indices


class Writer:
    def __init__(self, doc, deflection, angle, visible):
        self.design = doc.design
        self.model = doc.model
        self.deflection = deflection
        self.angle = angle
        self.visible = visible
        self.meta = dict(
            asset=dict(version="2.0", generator="Ascend NX lightweight review"),
            scene=0,
            nodes=[],
            meshes=[],
            materials=[],
            bufferViews=[],
            accessors=[],
        )
        self.blob = bytearray()
        self.geometry = {}
        self.variants = {}
        self.palette = {}
        self.frames = []
        self.sharing = {}
        self.skipped = 0
        self.triangles = 0

    def accessor(self, values, component, positions=False):
        data = values.tobytes(order="C")
        indices = component != 5126
        self.blob.extend(b"\0" * (-len(self.blob) % 4))
        if len(data) + len(self.blob) > MAX_BYTES:
            raise ValueError("Use a coarser tessellation for the 64 MiB GLB limit")
        views = self.meta["bufferViews"]
        views.append(
            dict(
                buffer=0,
                byteOffset=len(self.blob),
                byteLength=len(data),
                target=34963 if indices else 34962,
            )
        )
        self.blob.extend(data)
        records = self.meta["accessors"]
        record = dict(
            bufferView=len(views) - 1,
            componentType=component,
            count=len(values),
            type="SCALAR" if indices else "VEC3",
        )
        if positions:
            record.update(min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist())
        records.append(record)
        return len(records) - 1

    def material(self, color, alpha):
        key = (*color, alpha)
        if key not in self.palette:
            pbr = dict(
                baseColorFactor=[*srgb_to_linear(color), alpha],
                metallicFactor=0.05,
                roughnessFactor=0.68,
            )
            material = dict(pbrMetallicRoughness=pbr, doubleSided=True)
            if alpha < 1:
                material["alphaMode"] = "BLEND"
            self.palette[key] = len(self.meta["materials"])
            self.meta["materials"].append(material)
        return self.palette[key]

    def mesh(self, path, name):
        state = self.model.at(path)
        styles = self.model.display.get("appearance", {})
        style = {}
        prefix = ""
        for part in path.split("/") if path else ():
            prefix = "/".join(filter(None, (prefix, part)))
            style.update(styles.get(prefix, {}))
        selected = []
        for fid, r in state.outputs.items():
            if self.visible is not None and (path, fid) not in self.visible:
                self.skipped += 1
                continue
            if fid not in state.facets and (r.get("construction") or not state.shapes[fid].Faces):
                self.skipped += 1
                continue
            appearance = style | styles.get(path + "@" + fid, {})
            rgb = appearance.get("color", r.get("color", DEFAULT_COLOR))
            material = self.material(rgb, appearance.get("opacity", 1))
            selected.append((fid, material))
        if not selected:
            return None
        key = id(state), tuple(selected)
        if key in self.variants:
            return self.variants[key]
        primitives = []
        for fid, material in selected:
            identity = id(state), fid
            record = state.outputs[fid]
            if identity not in self.geometry:
                points, cells = _mesh(record, state.shapes[fid], self.deflection, self.angle)
                self.triangles += len(cells)
                if self.triangles > MAX_TRIANGLES:
                    raise ValueError(
                        "Use a coarser tessellation for the 500,000 triangle export limit"
                    )
                pos, normals, corners = _attributes(points, cells)
                attributes = dict(
                    POSITION=self.accessor(pos, 5126, True), NORMAL=self.accessor(normals, 5126)
                )
                indices = self.accessor(corners, 5123 if corners.itemsize == 2 else 5125)
                self.geometry[identity] = dict(
                    attributes=attributes, indices=indices, mode=4, extras=dict(name=record["name"])
                )
            primitives.append(dict(self.geometry[identity], material=material))
        meshes = self.meta["meshes"]
        self.variants[key] = len(meshes)
        meshes.append(dict(name=name, primitives=primitives))
        return len(meshes) - 1

    def visit(self, path, frame, depth):
        if depth > MAX_DEPTH:
            raise ValueError("Choose a smaller subtree for GLB export")
        state = self.model.at(path)
        owner = self.model.owners[path]
        definition = self.design[owner]
        name = definition["name"]
        children = []
        for use in definition["components"]:
            cid = use["id"]
            branch = "/".join(filter(None, (path, cid)))
            if branch in self.model.world:
                child = self.visit(branch, state.poses[cid], depth + 1)
                if child is not None:
                    children.append(child)
        mesh = self.mesh(path, name)
        if mesh is None and not children:
            return None
        number = self.sharing.setdefault(id(state), len(self.sharing))
        label = self.model.occurrences[path]["name"] if path else name
        node = dict(
            name=label,
            matrix=matrix(frame),
            extras=dict(gptNxDefinition=number, definitionName=name),
        )
        if children:
            node["children"] = children
        if mesh is not None:
            node["mesh"] = mesh
        self.frames.append(frame)
        if len(self.frames) > MAX_NODES:
            raise ValueError("Choose at most 10,000 GLB nodes")
        self.meta["nodes"].append(node)
        return len(self.frames) - 1

    def finish(self, root):
        result = self.visit(root, ABS, 1)
        if result is None:
            raise ValueError("Choose a product containing solid, surface or facet geometry")
        self.meta["scenes"] = [dict(name=self.meta["nodes"][result]["name"], nodes=[result])]
        self.meta["buffers"] = [dict(byteLength=len(self.blob))]
        metadata = json.dumps(
            self.meta, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
        if len(metadata) > MAX_JSON:
            raise ValueError("Choose a smaller assembly for the GLB metadata limit")
        payload = _chunk(b"JSON", metadata, b" ") + _chunk(b"BIN\0", bytes(self.blob), b"\0")
        content = pack("<4sII", b"glTF", 2, 12 + len(payload)) + payload
        checked = decode(content, for_import=False)
        if checked.report.triangles != self.triangles or len(checked.frames) != len(self.frames):
            raise ValueError("GLB triangle or placement verification failed")
        for a, b in zip(checked.frames, self.frames):
            if any(dist(x, y) > 1e-7 for x, y in zip(pose(a), pose(b))):
                raise ValueError("GLB transform verification failed")
        return content, replace(checked.report, skipped=self.skipped)


def prepare(doc, root="", *, deflection=0.2, angle=0.35, visible=None):
    if (
        root not in doc.model.owners
        or not isfinite(deflection)
        or deflection <= 1e-7
        or not 0 < angle < pi
    ):
        raise ValueError("Choose a product, positive deflection and an angle between 0° and 180°")
    return Writer(doc, deflection, angle, visible).finish(root)


def write(path, content):
    output = path_for(path, writing=True)
    with staging(output, ".glb") as temporary:
        temporary.write_bytes(content)
        actual = temporary.read_bytes()
        if actual != content:
            raise ValueError("GLB write verification failed")
        decode(actual, for_import=False)
    return output


def export(doc, path, root="", **options):
    content, report = prepare(doc, root, **options)
    write(path, content)
    return report
