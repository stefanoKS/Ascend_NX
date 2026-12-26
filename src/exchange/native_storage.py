"""Check fresh STEP solids at the native storage boundary.

Only the importer can retry an otherwise valid STEP body. The ordinary
native project reader continues to reject invalid serialized geometry.
"""

import base64
from math import isfinite, ulp
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import zlib

import Part

from core import design


def _single_change(before, after, old, new):
    """Prove that exactly one stored float changed and no other byte did."""
    if len(before) != len(after) or old == new:
        return False
    # The pinned Windows OCCT binary BREP is little endian. A different
    # representation must fail closed rather than guessing where to patch.
    old_bytes, new_bytes = pack("<d", old), pack("<d", new)
    pos = before.find(old_bytes)
    while pos >= 0:
        if after[pos:pos+8] == new_bytes:
            return before[:pos] == after[:pos] and before[pos+8:] == after[pos+8:]
        pos = before.find(old_bytes, pos + 1)
    return False


def _line_candidate(face):
    if not isinstance(face.Surface, Part.Plane) or len(face.Wires) != 1:
        return None
    # Inspect a detached face. Never run ShapeFix on the model being saved.
    copy = face.copy()
    choices = []
    for i, edge in enumerate(copy.Edges):
        if edge.Degenerated or not isinstance(edge.Curve, Part.Line):
            continue
        old = edge.getTolerance(1, Part.Edge)
        extent = max(1., *map(abs, edge.ParameterRange))
        if not isfinite(extent):
            return None
        Part.ShapeFix.Edge().fixSameParameter(edge, copy)
        new = edge.getTolerance(1, Part.Edge)
        if new == old:
            continue
        # Allow at most four representable parameter steps, with a hard cap
        # of one billionth of a millimetre even for remote line origins.
        if not 0 < new-old <= min(4*ulp(extent), 1e-9):
            return None
        choices.append((i, old, new))
    if len(choices) != 1 or not copy.isValid():
        return None
    return choices[0]


def _recheck(data, label):
    """Retry one invalid plane on an in-memory, freshly generated binary body."""
    # This argument is created by design.from_products below. Never decode
    # arbitrary project payloads here.
    blob = zlib.decompress(base64.b64decode(data, validate=True))
    if not blob.startswith(design._BINARY_HEADER):
        raise ValueError("Expected a binary STEP body")
    with TemporaryDirectory() as tmp:
        file = Path(tmp)/"body.bin"
        file.write_bytes(blob)
        shape = Part.Shape()
        shape.importBinary(str(file))
        invalid = [(i, f) for i, f in enumerate(shape.Faces, 1) if not f.isValid()]
        if len(invalid) != 1:
            raise ValueError("Cannot verify the stored STEP body")
        face_id, face = invalid[0]
        correction = _line_candidate(face)
        if correction is None:
            raise ValueError("STEP face cannot be restored within floating-point precision")
        edge_id, old, new = correction
        edge = face.Edges[edge_id]
        if edge.getTolerance(1, Part.Edge) != old or not isinstance(edge.Curve, Part.Line):
            raise ValueError("Ambiguous STEP edge")
        # Compare two serializations of this same read-back instance. The
        # reader itself can reorder internal records relative to its input.
        shape.exportBinary(str(file))
        before = file.read_bytes()
        edge.fixTolerance(new, Part.Edge)
        shape.exportBinary(str(file))
        after = file.read_bytes()
        if not _single_change(before, after, old, new) or not shape.isValid():
            raise ValueError("STEP body would require a geometric change")
    value = base64.b64encode(zlib.compress(after)).decode("ascii")
    design.unpacked_shape(value)  # Require the normal, strict native reader to accept it.
    return value, (f"{label} · face {face_id}, edge {edge_id+1} · straight-edge tolerance "
                   f"increased by {new-old:.6g} mm for native storage. Geometry unchanged.")


def import_plan(doc, root, products, report):
    """Return an uncommitted design. Never retry broken input, history or file I/O."""
    graph = design.from_products(root, products)
    try:
        return doc.plan_design(graph)
    except ValueError as exc:
        error = exc
        while error is not None and not isinstance(error, design.InvalidStoredShape):
            error = error.__cause__
        if error is None:
            raise
    # Repeat from the validated STEP source, without decimal serialization.
    graph = design.from_products(root, products, binary=True)
    repairs = []
    for part in graph.values():
        for feature in part["features"]:
            args = feature["args"]
            try:
                design.unpacked_shape(args["brep"])
            except design.InvalidStoredShape:
                value, message = _recheck(args["brep"], feature["name"])
                args["brep"] = value
                args.pop("step_solid", None)
                repairs.append(message)
    proposal = doc.plan_design(graph)
    report.setdefault("repairs", []).extend(repairs)
    if not repairs:
        report.setdefault("warnings", []).append("Used binary BREP to preserve STEP precision.")
    return proposal
