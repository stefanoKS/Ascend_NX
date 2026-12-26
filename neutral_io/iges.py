"""Single-part IGES transfer through the bundled OCCT reader and writer."""

from math import isclose
import re

from . import input_path, staging


def _header(path):
    rows = input_path(path).read_bytes().splitlines()
    if not rows or any(len(row) != 80 for row in rows):
        raise ValueError("Expected standard 80-column IGES records")
    sections = {key: [] for key in "SGDPT"}
    previous = 0
    for row in rows:
        key = chr(row[72])
        if key not in sections or previous > "SGDPT".index(key):
            raise ValueError("Unexpected IGES section")
        previous = "SGDPT".index(key)
        if int(row[73:]) != len(sections[key]) + 1:
            raise ValueError("Incomplete IGES section numbering")
        sections[key].append(row[:72])
    if not all(sections.values()) or len(sections["T"]) != 1 or len(sections["D"]) % 2:
        raise ValueError("Incomplete IGES record sections")
    end = sections["T"][0]
    for i, k in enumerate("SGDP"):
        if chr(end[8 * i]) != k or int(end[8 * i + 1 : 8 * i + 8]) != len(sections[k]):
            raise ValueError("IGES record counts do not match the termination section")
    if any(int(line[:8]) in (308, 408, 416) for line in sections["D"][::2]):
        raise ValueError("Use STEP for structured or externally linked products")
    # Skip Hollerith strings by length so embedded punctuation in a title
    # or filename cannot be mistaken for a unit declaration.
    line = b"".join(sections["G"]).decode("latin1")
    fields = []
    while len(fields) < 15:
        line = line.lstrip()
        match = re.match(r"(\d+)[Hh]", line)
        if match:
            size = int(match[1])
            start = match.end()
            fields.append(line[start : start + size])
            line = line[start + size :].lstrip()
            if not line.startswith(","):
                raise ValueError("Unexpected global parameter separator")
            line = line[1:]
        else:
            value, comma, line = line.partition(",")
            if not comma:
                raise ValueError("Missing IGES global parameters")
            fields.append(value.strip())
    if fields[0] not in ("", ",") or fields[1] not in ("", ";"):
        raise ValueError("Nonstandard IGES delimiters")
    if float(fields[12].upper().replace("D", "E")) != 1:
        raise ValueError("Only 1:1 model space IGES is supported")
    aliases = {1: ("in", "IN", "INCH"), 2: ("mm", "MM"), 6: ("m", "M"), 10: ("cm", "CM")}
    units = aliases.get(int(fields[13] or 0))
    if not units or fields[14].strip().upper() not in units[1:]:
        raise ValueError("IGES units are missing, conflicting or unsupported")
    return units[0]


def read(path, join=False):
    import Part
    from modeling.surfaces import free_edges

    unit = _header(path)
    warnings = [
        "IGES transfers part geometry only. Product structure, appearance and history are excluded."
    ]
    try:
        shape = Part.read(str(path))
        if shape.isNull() or not shape.Faces or not shape.isValid():
            raise ValueError("Expected valid IGES surfaces")
        if any(not shape.ancestorsOfType(edge, Part.Face) for edge in shape.Edges):
            raise ValueError("Standalone IGES curves are outside this surface transfer")
        before = len(free_edges(shape))
        if join and before and len(shape.Faces) > 1:
            area = shape.Area
            shape.sewShape()
            if not shape.isValid() or not isclose(shape.Area, area, rel_tol=1e-7, abs_tol=1e-6):
                raise ValueError("The requested joining would change the transferred area")
            if (
                len(shape.Shells) == 1
                and shape.isClosed()
                and len(shape.Shells[0].Faces) == len(shape.Faces)
            ):
                solid = Part.makeSolid(shape.Shells[0])
                if solid.Volume < 0:
                    solid.reverse()
                if not solid.isValid() or solid.Volume <= 0:
                    raise ValueError("Joined IGES shell does not form a valid solid")
                solid.check(True)
                shape = solid
            warnings.append("Joined coincident boundaries using OCCT sewing.")
        remaining = free_edges(shape)
        info = dict(
            format="IGES",
            units=unit,
            solids=len(shape.Solids),
            faces=len(shape.Faces),
            area_mm2=shape.Area,
            unjoined_before=before,
            boundary_edges=len(remaining),
            open_length_mm=sum(e.Length for e in remaining),
            warnings=warnings,
        )
        return shape, info
    except (Part.OCCError, RuntimeError) as exc:
        raise ValueError("Cannot transfer the selected IGES surfaces") from exc


def write(path, shape):
    import Part

    if (
        not shape.Faces
        or not shape.isValid()
        or any(not shape.ancestorsOfType(e, Part.Face) for e in shape.Edges)
    ):
        raise ValueError("Choose one valid body or sheet containing no standalone curves")
    with staging(path, ".igs") as stage:
        shape.copy().exportIges(str(stage))
        back, report = read(stage, bool(shape.Solids))
        if (
            report["units"] != "mm"
            or len(shape.Solids) != len(back.Solids)
            or len(shape.Faces) != len(back.Faces)
        ):
            raise ValueError("IGES read-back could not preserve the body topology")
        a, b = (s.optimalBoundingBox(False, False) for s in (shape, back))
        for key in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax"):
            if abs(getattr(a, key) - getattr(b, key)) > 1e-5:
                raise ValueError("IGES bounds changed during transfer")
        if not isclose(shape.Area, back.Area, rel_tol=1e-7, abs_tol=1e-6) or (
            shape.Solids and not isclose(shape.Volume, back.Volume, rel_tol=1e-7, abs_tol=1e-6)
        ):
            raise ValueError("IGES area or volume changed during transfer")
    return report
