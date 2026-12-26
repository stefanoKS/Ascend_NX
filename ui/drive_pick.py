"""Use exact face or circular-edge preselection to start a local driving dimension."""

import Part
from direct.driving import cylinder
from direct.seeds import face_seed, resolve


def support(shape, detail):
    if detail.startswith("Edge") and detail[4:].isdigit():
        i = int(detail[4:])
        if not 0 < i <= len(shape.Edges):
            raise ValueError("Select an edge on this solid")
        rim = shape.Edges[i - 1]
        if not isinstance(rim.Curve, Part.Circle):
            raise ValueError("Pick a cylindrical wall or its circular rim")
        walls = [
            n
            for n, f in enumerate(shape.Faces, 1)
            if isinstance(f.Surface, Part.Cylinder) and any(e.isSame(rim) for e in f.Edges)
        ]
        if len(walls) != 1:
            raise ValueError("The rim needs a unique adjoining cylinder. Pick its wall.")
        detail = "Face" + str(walls[0])
    return face_seed(shape, detail)


def choices(w):
    body, _, detail = w.view.selected.partition(":")
    if w.editor or body not in w.doc.active.outputs or not detail:
        return ()
    shape = w.doc.active.shapes[body]
    try:
        if len(shape.Solids) != 1:
            return ()
        key = support(shape, detail)
        wall = resolve(shape, key)
        is_round = cylinder(wall) is not None
    except (Part.OCCError, ValueError, RuntimeError, IndexError):
        return ()
    gap = ("Drive distance…", "linear_dimension/Pick")
    if is_round:
        return (
            ("Drive diameter…", "radial_dimension/Diameter"),
            ("Drive radius…", "radial_dimension/Radius"),
            gap,
        )
    return (gap, ("Drive angle…", "angular_dimension/From reference"))


def activate(w):
    choices_here = choices(w)
    if not choices_here:
        return False
    w.command(choices_here[0][1])
    return True


def ready(p):
    if not p.drive_pick:
        return
    if p.kind == "radial_dimension":
        focus(p)
    else:
        p.arm_reference()


def focus(p):
    field = p.fields[p.drive_key]
    if p.dimensions is not None and p.drive_key in p.dimensions.segments:
        field = p.dimensions.boxes[p.drive_key][1]
    field.setFocus()
    field.selectAll()


def picked(p):
    if not p.drive_pick or p.active not in ("face2", "base") or not p.use_input.isEnabled():
        return
    p.drive_pick = False
    p.arm("")
    p.use_input.click()
    focus(p)
    p.window.prompt.setText("Type the new value in the highlighted dimension")


def initialize(p, preset):
    p.drive_pick = False
    if p.uid:
        return
    body, _, detail = p.window.view.selected.partition(":")
    if not detail or body not in p.d.active.shapes:
        return
    if detail.startswith("Edge"):
        p.args["face"] = support(p.d.active.shapes[body], detail)
        p.args["target"] = body
    if p.kind == "radial_dimension":
        from core.units import UNITS

        wall = resolve(p.d.active.shapes[body], p.args["face"])
        if cylinder(wall) is None:
            raise ValueError("Pick a cylindrical face or circular rim")
        r = wall.Surface.Radius / UNITS[p.d.units][0]
        p.drive_opts.update(radius=f"{r:.13g}", diameter=f"{2 * r:.13g}")
        p.drive_pick = True
    elif (
        preset == "Pick"
        or preset == "From reference"
        or (p.kind == "linear_dimension" and p.args["face"].startswith(("Bore ", "Outer ")))
    ):
        p.args["face2"] = ""
        p.drive_pick = True
