"""Single-file STEP exchange through the pinned FreeCAD/OCCT XDE runtime.

Products store exact local shapes. Occurrence frames map child coordinates
to parent coordinates. WCS, construction objects and edit history stay native.
"""

from collections import Counter, defaultdict, deque
from contextlib import contextmanager
import math
import os
from pathlib import Path
import tempfile
from threading import RLock

import FreeCAD as App
import Import
import Part

from core.frames import Frame
from ._p21 import TO_MM, Table, quote
from ._part_items import pack, unpack, local_shapes


# The OCCT transfer parameters live on the process, including the headless
# Import module. Take the lock for the entire transfer and revert to our
# application defaults even when the transfer or read-back is rejected.
_IO_LOCK = RLock()
_PROTOCOLS = {"AP214": "AP214IS", "AP203": "AP203", "AP242": "AP242DIS"}
_FILE_UNITS = {"mm": "MM", "in": "INCH"}


TRIAL_INPUT = "Trial input schema. Check the structure and metadata before use."


@contextmanager
def _writer(schema, units, *, surface_curves=False):
    if schema not in _PROTOCOLS:
        raise ValueError("Choose STEP AP214, AP242 or AP203")
    if units not in _FILE_UNITS:
        raise ValueError("Choose millimetres or inches for the STEP file")
    try:
        Part.setStaticValue("write.step.schema", _PROTOCOLS[schema])
        Part.setStaticValue("write.step.unit", _FILE_UNITS[units])
        if surface_curves:
            Part.setStaticValue("write.surfacecurve.mode", 1)
        yield
    finally:
        if surface_curves:
            Part.setStaticValue("write.surfacecurve.mode", 0)
        Part.setStaticValue("write.step.unit", "MM")
        Part.setStaticValue("write.step.schema", "AP214IS")


@contextmanager
def _temporary_document():
    active = App.activeDocument()
    doc = App.newDocument("Transfer")
    try:
        yield doc
    finally:
        App.closeDocument(doc.Name)
        if active is not None:
            App.setActiveDocument(active.Name)


def _placement(frame):
    if not isinstance(frame, Frame):
        raise ValueError("Each occurrence needs a rigid frame")
    axes = [App.Vector(*v) for v in (frame.x, frame.y, frame.z)]
    return App.Placement(App.Vector(*frame.o), App.Rotation(*axes, "XYZ"))


def _frame(placement):
    axes = (placement.Rotation.multVec(App.Vector(*v)) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    return Frame(tuple(placement.Base), *(tuple(v) for v in axes))


def _color(body):
    rgb = body.get("color")
    if rgb is not None:
        if len(rgb) != 3 or not all(math.isfinite(c) and 0 <= c <= 1 for c in rgb):
            raise ValueError("Supply three color channels in the range 0 to 1")
    return rgb


def _bounds(shape):
    b = shape.optimalBoundingBox(False, False)
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def _geometry(shape, *, with_bounds=True):
    if shape.isNull() or not shape.isValid():
        raise ValueError("Invalid or empty boundary representation")
    counts = Counter()
    moments = [0.0, 0.0, 0.0]
    curve_moments = [0.0, 0.0, 0.0]

    def inspect(item):
        kind = item.ShapeType
        if kind == "Solid":
            volume = item.Volume
            if not item.isClosed() or volume <= 0:
                raise ValueError("Open solid or incorrect orientation")
            counts["solids"] += 1
            counts["volume_mm3"] += volume
            # Part.read and native B-rep deserialization can return a generic
            # Part.Shape wrapper. The typed solid exposes the mass properties.
            for axis, coordinate in enumerate(item.Solids[0].CenterOfMass):
                moments[axis] += volume * coordinate
        elif kind in ("Face", "Shell"):
            counts["sheets"] += 1
            counts["open_sheets"] += int(kind == "Face" or not item.isClosed())
        elif kind in ("Edge", "Wire"):
            for edge in item.Edges:
                length = edge.Length
                if not math.isfinite(length) or length <= 0:
                    raise ValueError("STEP curve must have finite, positive length")
                counts["curve_edges"] += 1
                counts["curve_length_mm"] += length
                for axis, coordinate in enumerate(edge.CenterOfMass):
                    curve_moments[axis] += length * coordinate
        elif kind in ("Compound", "CompSolid"):
            for child in item.childShapes():
                inspect(child)
        else:
            raise ValueError(f"STEP body contains unsupported {kind} geometry")

    inspect(shape)
    area = shape.Area
    if not counts or (area <= 0 and not counts["curve_edges"]):
        raise ValueError("No solid, sheet or curve geometry to exchange")
    return dict(
        solids=counts["solids"],
        sheets=counts["sheets"],
        open_sheets=counts["open_sheets"],
        curve_edges=counts["curve_edges"],
        curve_length_mm=counts["curve_length_mm"],
        curve_centroid_mm=[m / counts["curve_length_mm"] for m in curve_moments]
        if counts["curve_edges"]
        else [],
        volume_mm3=counts["volume_mm3"],
        solid_centroid_mm=[m / counts["volume_mm3"] for m in moments] if counts["solids"] else [],
        area_mm2=area,
        bounds_mm=_bounds(shape) if with_bounds else [],
    )


def _compare_geometry(expected, actual):
    for key in (
        "solids",
        "sheets",
        "open_sheets",
        "curve_edges",
        "curve_length_mm",
        "curve_centroid_mm",
        "volume_mm3",
        "area_mm2",
        "bounds_mm",
        "solid_centroid_mm",
    ):
        left, right = expected[key], actual[key]
        if isinstance(left, list):
            if len(left) == len(right) and all(abs(a - b) <= 1e-5 for a, b in zip(left, right)):
                continue
        elif math.isclose(left, right, rel_tol=1e-7, abs_tol=1e-6):
            continue
        raise ValueError(f"STEP validation failed for {key}: {left} versus {right}")


def _instance_geometry(occurrences):
    """Validate definition-local topology once, then place its mass properties.

    The transfer uses rigid product frames. A transform on a duplicate B-rep
    can change OCCT's classification of a tightly trimmed cone even when
    neither the definition nor its edge parameters have changed. Never write
    or measure a fused assembly. The direct STEP reader remains a separate
    check of the actual file with the occurrences positioned by that reader.
    """
    resolved = {}
    counts = Counter()
    positions = []
    moments = {"solid": [0., 0., 0.], "curve": [0., 0., 0.]}
    for shape, frame in occurrences:
        key = id(shape)
        if key not in resolved:
            resolved[key] = _geometry(shape, with_bounds=False)
        v = resolved[key]
        for field in ("solids", "sheets", "open_sheets", "curve_edges",
                      "curve_length_mm", "volume_mm3", "area_mm2"):
            counts[field] += v[field]
        for kind, size in (("solid", "volume_mm3"), ("curve", "curve_length_mm")):
            if v[size]:
                world = frame.multVec(App.Vector(*v[kind+"_centroid_mm"]))
                for i, value in enumerate(world):
                    moments[kind][i] += value * v[size]
        placed = shape.copy()
        placed.Placement = frame.multiply(shape.Placement)
        positions.append(placed)
    if not positions:
        raise ValueError("No geometry to exchange")
    for kind, size in (("solid", "volume_mm3"), ("curve", "curve_length_mm")):
        counts[kind+"_centroid_mm"] = ([a/counts[size] for a in moments[kind]]
                                       if counts[size] else [])
    counts["bounds_mm"] = _bounds(Part.makeCompound(positions))
    return dict(counts)


def _report(root, products, schema="AP214", units="mm"):
    placed = []
    seen = set()
    occurrences = 0

    def visit(uid, world, stack):
        nonlocal occurrences
        if uid in stack or len(stack) > 128:
            raise ValueError("Cyclic or excessively deep product structure")
        if uid not in products:
            raise ValueError("Unresolved STEP product reference")
        product = products[uid]
        quote(product["name"])
        if not (product["bodies"] or product["children"]):
            raise ValueError("An empty product cannot be exchanged")
        seen.add(uid)
        for body in product["bodies"]:
            quote(body["name"])
            _color(body)
            placed.append((body["shape"], world))
        for child in product["children"]:
            quote(child["name"])
            occurrences += 1
            if occurrences > 100000:
                raise ValueError("STEP instance limit exceeded")
            visit(child["definition"], world.multiply(_placement(child["frame"])), stack | {uid})

    visit(root, App.Placement(), set())
    metrics = _instance_geometry(placed)
    warnings = []
    if len(seen) != len(products):
        warnings.append("Excluded definitions outside the requested root")
    if schema != "AP214":
        warnings.append(TRIAL_INPUT)
    return dict(
        schema=schema,
        units="mm",
        source_units=units,
        source_to_mm=TO_MM[units],
        definitions=len(seen),
        occurrences=occurrences,
        translator=f"FreeCAD {'.'.join(App.Version()[:3])} / OCCT {Part.OCC_VERSION}",
        warnings=warnings,
        failed_entities=[],
        repairs=[],
        losses=[
            "STEP exchanges base geometry and placements. Feature history, datums and mates stay native."
        ],
        **metrics,
    )


def _export(path, root, products, schema, units):
    labels = {}
    occurrences = defaultdict(deque)
    with _temporary_document() as doc:
        parts = {}

        def add(kind, name, prefix, body=None):
            token = f"{prefix}{len(labels)}A"
            labels[token] = (name, prefix == "Body", body)
            obj = doc.addObject(kind, token)
            obj.Label = token
            return obj

        def build(uid):
            if uid in parts:
                return parts[uid]
            node = products[uid]
            if len(node["bodies"]) > 1 and not node["children"]:
                shape, metadata = pack(node["bodies"])
                part = parts[uid] = add("Part::Feature", node["name"], "Product", metadata)
                part.Shape = shape
                return part
            if len(node["bodies"]) == 1 and not node["children"]:
                # XDE emits an extra assembly level for every App::Part.
                # A leaf definition is itself the linked shape. Keep a
                # local shape placement separate from its occurrence pose.
                body = node["bodies"][0]
                part = parts[uid] = add("Part::Feature", node["name"], "Product", body)
                shape = body["shape"].copy()
                part.Shape = shape if shape.Placement.isIdentity() else Part.makeCompound([shape])
                return part
            part = parts[uid] = add("App::Part", node["name"], "Product")
            if node["bodies"]:
                shape, metadata = pack(node["bodies"])
                if not shape.Placement.isIdentity():
                    raise ValueError("Cannot place local assembly geometry at its own origin")
                metadata["local_compound"] = True
                o = add("Part::Feature", node["bodies"][0]["name"], "Body", metadata)
                o.Shape = shape
                part.addObject(o)
                occurrences[part.Label, o.Label].append(node["bodies"][0]["name"])
            for child in node["children"]:
                definition = build(child["definition"])
                link = add("App::Link", child["name"], "Use")
                link.LinkedObject = definition
                link.LinkTransform = False
                link.Placement = _placement(child["frame"])
                part.addObject(link)
                occurrences[part.Label, definition.Label].append(child["name"])
            return part

        assembly = build(root)
        doc.recompute()
        # A spatial circle alone is insufficient on an arbitrary trimmed
        # spline. Transfer its explicit parametric trims as well. Reprojecting
        # them on read can perturb the boundary even with an exact 3D circle.
        keep_trims = any(
            len(face.Wires) > 1 and isinstance(face.Surface, (Part.BSplineSurface, Part.BezierSurface))
            for node in products.values() for body in node["bodies"] for face in body["shape"].Faces
        )
        with _writer(schema, units, surface_curves=keep_trims):
            Import.export([assembly], str(path), exportHidden=True)
    table = Table(path)
    if table.schema != schema or table.units != units:
        raise ValueError(
            f"Translator returned {table.schema} {table.units}. Expected {schema} {units}"
        )
    retained = table.finish_export(labels, occurrences)
    table.save(path)
    return retained


def _transfer(path, table):
    """Reconcile the XDE tree with PRODUCT and NEXT_ASSEMBLY_USAGE_OCCURRENCE."""
    warnings = list(table.warnings)
    products = {}
    styled = table.styled_bodies() if table.own_profile else None
    table.tag_products()
    table.save(path)
    with _temporary_document() as doc:
        transferred = Import.insert(
            str(path), doc.Name, useLinkGroup=True, merge=False, importHidden=True
        )
        colors = {obj.Name: rgb for obj, rgb in transferred or []}
        doc.recompute()
        by_label = {f"Item{k}A": k for k in table.products}
        objects = {by_label[obj.Label]: obj for obj in doc.Objects if obj.Label in by_label}
        if set(objects) != set(table.products):
            raise ValueError(
                "STEP product transfer incomplete. Refusing to flatten or omit objects"
            )
        roots = set(objects) - {child for _, child in table.uses}
        if len(roots) != 1:
            raise ValueError("Expected a single unambiguous root product")
        root = roots.pop()

        def body(obj, name, local):
            shape = obj.Shape.copy()
            if local:
                shape.Placement = App.Placement()
            out = dict(name=name, shape=shape)
            palette = colors.get(obj.Name, [])
            if (
                palette
                and table.kinds["STYLED_ITEM"]
                and (styled is None or by_label[obj.Label] in styled)
            ):
                if len(set(map(tuple, palette))) > 1:
                    warnings.append("Per-face colors cannot be represented as a single body color")
                else:
                    out["color"] = list(palette[0][:3])
            return out

        consumed = set()
        for uid, obj in objects.items():
            name, marked = table.products[uid]
            if marked:
                if obj.TypeId != "Part::Feature" or uid == root:
                    raise ValueError("Unexpected body reference in STEP structure")
                continue
            node = products[uid] = dict(name=name, bodies=[], children=[])
            if obj.TypeId == "Part::Feature":
                if uid in table.item_order or uid in table.item_data and not table.own_profile:
                    shape = obj.Shape.copy()
                    if uid != root:
                        shape.Placement = App.Placement()
                    records = unpack(table, uid, shape, colors.get(obj.Name, []), warnings)
                    if records is not None:
                        node["bodies"].extend(records)
                        continue
                node["bodies"].append(body(obj, table.body_names.get(uid, name), uid != root))
                continue
            if obj.TypeId != "App::LinkGroup" or (uid == root and not obj.Placement.isIdentity()):
                raise ValueError("Unsupported STEP root placement or product container")
            local = []
            for use in obj.ElementList:
                target = use.LinkedObject if use.TypeId == "App::Link" else use
                if target.Label not in by_label:
                    local.append(use)
                    continue
                child = by_label[target.Label]
                names = table.uses[uid, child]
                if not names:
                    raise ValueError("Unmatched STEP occurrence")
                use_name = names.pop(0)
                child_name, is_body = table.products[child]
                if is_body:
                    if child in consumed or use != target:
                        raise ValueError("Body marker on shared product")
                    consumed.add(child)
                    node["bodies"].append(body(target, child_name, False))
                else:
                    node["children"].append(
                        dict(
                            name=use_name,
                            definition=child,
                            frame=_frame(use.Placement),
                        )
                    )
            if local:
                node["bodies"].extend(local_shapes(table, uid, local, colors, warnings))
        if any(table.uses.values()) or set(objects) != set(products) | consumed:
            raise ValueError("STEP transfer dropped a definition or occurrence")
    return root, products, warnings


def _read(path, *, preserve=False):
    table = Table(path)
    with tempfile.TemporaryDirectory() as folder:
        root, products, warnings = _transfer(Path(folder) / "input.step", table)
    if not table.own_profile:
        from ._curves import separate

        separate(products, warnings)
    report = _report(root, products, table.schema, table.units)
    if report["definitions"] != len(products):
        raise ValueError("Disconnected STEP product structure")
    # Independent API on the same OCCT kernel. Check the actual exchange file,
    # with occurrence placements applied by the kernel's direct shape reader.
    _compare_geometry(report, _geometry(Part.read(str(path))))
    if not table.kinds["PCURVE"] and table.kinds["B_SPLINE_SURFACE_WITH_KNOTS"]:
        # Compare both raw readers first, then recover any missing trims
        # against the analytic boundaries before reporting the delivered model.
        from ._trims import restore
        if restore(products,warnings):
            report=_report(root,products,table.schema,table.units)
    if table.kinds["STYLED_ITEM"] and not table.own_profile:
        warnings.append(
            "Body colors reflect the host transfer. Missing colors may use host defaults. Per-face and occurrence overrides are not preserved."
        )
    if report["curve_edges"]:
        report["losses"].append(
            "Model curves transfer as exact edges. Wire grouping, line styles, colors and sketch constraints may change."
        )
    report["warnings"].extend(dict.fromkeys(warnings))
    if preserve:
        from ._precision import capture
        capture(table, products)
    return root, products, report


def _verify(root, products, imported, staged, *, colors=True):
    mapped = {}

    def check(left, right):
        if left in mapped:
            if mapped[left] != right:
                raise ValueError("Shared STEP definition was duplicated")
            return
        if right in mapped.values():
            raise ValueError("Distinct STEP definitions were merged")
        mapped[left] = right
        a, b = products[left], staged[right]
        if (
            a["name"] != b["name"]
            or len(a["children"]) != len(b["children"])
            or len(a["bodies"]) != len(b["bodies"])
        ):
            raise ValueError("STEP validation found a product name or structure mismatch")
        for src, dst in zip(a["bodies"], b["bodies"]):
            if src["name"] != dst["name"]:
                raise ValueError("STEP body name mismatch")
            _compare_geometry(_geometry(src["shape"]), _geometry(dst["shape"]))
            if (
                colors
                and src["shape"].Faces
                and _color(src) is not None
                and (not dst.get("color") or math.dist(src["color"], dst["color"]) > 1e-5)
            ):
                raise ValueError("STEP body color mismatch")
        for src, dst in zip(a["children"], b["children"]):
            if src["name"] != dst["name"]:
                raise ValueError("STEP occurrence name mismatch")
            f, g = src["frame"], dst["frame"]
            if (
                math.dist(f.o, g.o) > 1e-6
                or max(math.dist(f.x, g.x), math.dist(f.y, g.y), math.dist(f.z, g.z)) > 1e-9
            ):
                raise ValueError("STEP occurrence transform mismatch")
            check(src["definition"], dst["definition"])

    check(root, imported)


def read_step(path):
    """Stage a complete STEP product graph in millimetres; raise ValueError on failure."""
    try:
        with _IO_LOCK:
            return _read(Path(path).absolute(), preserve=True)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "STEP read failed. Check the file, product structure and exact geometry."
        ) from exc


def write_step(path, root, products, *, schema="AP214", units="mm", include_curves=False):
    """Write exact geometry after checking schema, scale, hierarchy, names and poses."""
    try:
        dest = Path(path).absolute()
        report = _report(root, products)
        report.update(schema=schema, output_units=units)
        if report["curve_edges"] and not include_curves:
            raise ValueError("Enable model curves to export standalone edges and wires.")
        if schema == "AP203":
            report["losses"].append("AP203 configuration control omits body colors.")
        if schema == "AP242":
            report["losses"].append(
                "AP242 exports geometry and structure. Model annotations and semantic PMI stay in the native project."
            )
        with _IO_LOCK, tempfile.TemporaryDirectory(prefix=".step-", dir=dest.parent) as folder:
            stage = Path(folder) / "part.step"
            retained = _export(stage, root, products, schema, units)
            if retained:
                report["retained_step_solids"] = retained
            imported, staged, observed = _read(stage)
            if observed["schema"] != schema or observed["source_units"] != units:
                raise ValueError("STEP validation failed for the protocol or declared units")
            if report["curve_edges"]:
                report["losses"].extend(
                    msg for msg in observed["losses"] if msg not in report["losses"]
                )
            _compare_geometry(report, observed)
            _verify(root, products, imported, staged, colors=schema != "AP203")
            report["warnings"].extend(w for w in observed["warnings"] if w != TRIAL_INPUT)
            with stage.open("rb+") as handle:
                os.fsync(handle.fileno())
            os.replace(stage, dest)
        return report
    except ValueError:
        raise
    except OSError as exc:
        raise ValueError(
            "STEP save failed. Check the destination, permissions and file lock."
        ) from exc
    except Exception as exc:
        raise ValueError(
            "STEP transfer failed. Check product references, bodies and placements."
        ) from exc
