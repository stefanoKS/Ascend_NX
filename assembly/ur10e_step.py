"""Turn the manufacturer's seven-occurrence UR10e/UR12e STEP into a driven assembly.

All geometry comes from the selected local archive or STEP via the normal
assembly-preserving importer. The vendor download is never bundled. Unknown
product structures and different export poses are rejected before any edit.
"""

from contextlib import contextmanager
from hashlib import sha256
from math import dist
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from core import design
from core.frames import ABS, Frame, X, Z
from core.model import placement
from core.rigid import compose, relative
from .ur10e import AS_SUPPLIED, NAMES, READY, assemble, frames, joint_frames

CODES = ("C-1000487", "C-1000488", "C-1000489", "C-1000490",
         "C-1000491", "C-1000492", "C-2007000")
COUNTS = (16, 1, 1, 1, 2, 1, 1)
# SolidWorks +Y up, +Z towards the tool. UR base +Z up, -Y towards the tool.
BASE_FROM_EXPORT = Frame((0, 0, 0), X, Z, (0, -1, 0))
MAX_SOURCE = 160 * 1024 * 1024


@contextmanager
def source_step(source):
    path = Path(source)
    if path.stat().st_size > MAX_SOURCE:
        raise ValueError("The UR10e benchmark expects a file under 160 MiB")
    if path.suffix.lower() in (".step", ".stp"):
        yield path
        return
    if path.suffix.lower() != ".zip":
        raise ValueError("Select the UR10e/UR12e ZIP, STEP or STP file")
    with TemporaryDirectory() as folder:
        target = Path(folder) / "source.step"
        try:
            with ZipFile(path) as archive:
                choices = [entry for entry in archive.infolist()
                           if Path(entry.filename).suffix.lower() in (".step", ".stp")]
                if len(choices) != 1 or not 0 < choices[0].file_size <= MAX_SOURCE:
                    raise ValueError("Select a single UR10e STEP or the original UR10e/UR12e ZIP")
                # No paths or executable files from the ZIP are ever installed.
                with archive.open(choices[0]) as src, target.open("wb") as dst:
                    copyfileobj(src, dst)
        except (BadZipFile, RuntimeError, EOFError, NotImplementedError) as exc:
            raise ValueError("Cannot read the UR10e archive. Select an unencrypted STEP file.") from exc
        yield target


def _cylinders(shapes):
    import Part
    for shape in shapes:
        for face in shape.Faces:
            surface = face.Surface
            if isinstance(surface, Part.Cylinder):
                yield surface


def _centers(shapes):
    """Confirm both sides of every hinge from cylindrical surfaces in STEP space."""
    surfaces = [list(_cylinders(link)) for link in shapes]
    measurements = []
    specs = (
        (1, 75, (0, 0, 0)), (2, 75, (0, 180.7, 0)),
        (2, 58, (0, 793.4, 0)), (2, 45, (0, 1364.95, 0)),
        (1, 45, (0, 0, 174.15)), (2, 45, (0, 1484.8, 0)),
    )
    for i, (axis, radius, expected) in enumerate(specs):
        points = []
        for half in (i, i + 1):
            hits = []
            for cylinder in surfaces[half]:
                if abs(cylinder.Radius-radius) > .001 or abs(cylinder.Axis[axis]) < 1-1e-10:
                    continue
                point = tuple(0. if j == axis else x for j, x in enumerate(cylinder.Center))
                if dist(point, expected) <= .01:
                    hits.append(point)
            if not hits or any(dist(point, hits[0]) > .001 for point in hits):
                raise ValueError(f"J{i+1} · Expected a unique mating axis on {NAMES[half]}")
            points.append(hits[0])
        gap = dist(*points)
        if gap > .01:
            raise ValueError(f"J{i+1} · Axes in the STEP source do not agree")
        measurements.append(dict(joint=i+1, radius_mm=radius, separation_mm=gap,
                                 center_mm=list(points[1]), axis="XYZ"[axis]))
    return measurements


def flange_center(shape):
    """Center of the actual end annulus. Works in export or link-local coordinates."""
    import Part
    hits = []
    for edge in shape.Edges:
        if edge.Degenerated:
            continue
        try:
            circle = edge.Curve
        except TypeError:
            continue
        if isinstance(circle, Part.Circle) and abs(circle.Radius-30.4) < 1e-5:
            hits.append(tuple(circle.Location))
    if not hits or any(dist(x, hits[0]) > .001 for x in hits):
        raise ValueError("Expected the UR tool flange rim at the end of Wrist 3")
    return hits[0]


def measured_parts(root, products, report):
    top = products[root]
    if (report["solids"] != sum(COUNTS) or report["units"] != "mm" or
            top["bodies"] or len(top["children"]) != 7 or len(products) != 8):
        raise ValueError("Select the official seven-link UR10e/UR12e STEP assembly")
    by_code = {products[c["definition"]]["name"]: c for c in top["children"]}
    if set(by_code) != set(CODES):
        raise ValueError("Unknown link identifiers. Use the October 2025 UR10e/UR12e export.")
    children = [by_code[code] for code in CODES]
    world = []
    for c, count in zip(children, COUNTS, strict=True):
        node = products[c["definition"]]
        if node["children"] or sum(len(body["shape"].Solids) for body in node["bodies"]) != count:
            raise ValueError("Check the solids and subassemblies of " + node["name"])
        shapes = []
        t = placement(c["frame"])
        for body in node["bodies"]:
            s = body["shape"].copy()
            s.Placement = t * s.Placement
            shapes.append(s)
        world.append(shapes)

    pairs = _centers(world)
    rim = flange_center(world[-1][0])
    expected = (0, 1484.8, 290.7)
    if dist(rim, expected) > .01 or dist(rim[:2], pairs[-1]["center_mm"][:2]) > .001:
        raise ValueError("The expected upright UR10e tool center was not found")
    # Preserve the measured wrist offset (about 4.53 micrometres above nominal).
    _, lift, elbow, bend, roll, _ = (p["center_mm"] for p in pairs)
    axes = joint_frames(shoulder=lift[1], upper=elbow[1]-lift[1],
                        forearm=bend[1]-elbow[1], wrist=roll[2],
                        wrist_distance=rim[1]-bend[1], flange=rim[2]-roll[2])
    supplied = frames(AS_SUPPLIED, axes)
    result = {root: dict(name="UR10e", bodies=[], children=[])}
    placements = []
    for c, pieces, local in zip(children, world, supplied, strict=True):
        pid = c["definition"]
        src = products[pid]
        records = []
        # The STEP solids stay definition-local. Put the joint datums in those
        # exact frames, avoiding a second geometric transform of curved trims.
        basis = relative(local, compose(BASE_FROM_EXPORT, c["frame"]))
        if c is children[-1]:
            # Give the end effector an outward local Z and place ABS on its rim.
            basis = ABS
            pieces[0].Placement = placement(relative(local, BASE_FROM_EXPORT)) * pieces[0].Placement
        placements.append(basis)
        for s, b in zip(pieces, src["bodies"], strict=True):
            name = b["name"] if b["name"].strip().upper() not in ("", "NONE") else src["name"]
            record = dict(b, name=name, shape=s if c is children[-1] else b["shape"])
            if c is children[-1]:
                # The wrist geometry now uses the flange as its local origin.
                record.pop("step_solid", None)
                record.pop("_step_identity", None)
            records.append(record)
        result[pid] = dict(src, bodies=records)
        result[root]["children"].append(dict(c, frame=compose(local, basis)))
    if dist(flange_center(world[-1][0]), (0, 0, 0)) > 1e-5:
        raise ValueError("The link-local tool center missed the flange rim")
    evidence = dict(axes=pairs, flange_export_mm=rim, nominal_delta_mm=dist(rim, expected),
                    wrist_offset_mm=-axes[4].o[1], source_pose_deg=AS_SUPPLIED,
                    solids_per_link=COUNTS)
    return result, axes, placements, evidence


def build(root, products, report, angles=READY, progress=None):
    pieces, axes, placements, evidence = measured_parts(root, products, report)
    if progress:
        progress("Preserving the exact link geometry")
    graph = design.from_products(root, pieces, binary=True)
    if progress:
        progress("Solving the six joint constraints")
    doc = assemble(graph, axes, angles, placements=placements)
    return doc, dict(evidence, step=report)


def from_step(source, angles=READY, progress=None):
    """Return an unsaved native project and the measurement report."""
    from exchange.step import read_step
    with source_step(source) as path:
        digest = sha256(path.read_bytes()).hexdigest()
        if progress:
            progress("Reading and checking the STEP assembly")
        root, products, report = read_step(path)
    doc, audit = build(root, products, report, angles, progress)
    return doc, dict(audit, sha256=digest)
