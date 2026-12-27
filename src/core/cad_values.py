"""Read-only access to value properties on the pinned FreeCAD Python wrappers.

The standard access path additionally associates each returned mutable vector,
box or placement with the original geometry so it can propagate in-place edits.
With FreeCAD 26.3 a weakref remains allocated on each access even when both
wrappers are gone. Direct descriptor reads yield the same value without that
parent callback. These helpers are for read-only calculations. All assignments
still use the normal FreeCAD API. See tests.integration.test_cad_values.
"""


def location(geometry):
    return object.__getattribute__(geometry,"Location")


def point(vertex):
    return object.__getattribute__(vertex,"Point")


def center_of_mass(shape):
    return object.__getattribute__(shape,"CenterOfMass")


def center(geometry):
    # Since FreeCAD 26.3 the center of a conic is its Location. Surfaces
    # such as cylinders and bounding boxes still expose Center.
    import Part
    if isinstance(geometry, (Part.Conic, Part.ArcOfConic)):
        return location(geometry)
    return object.__getattribute__(geometry,"Center")


def axis(geometry):
    return object.__getattribute__(geometry,"Axis")


def bounds(shape):
    return object.__getattribute__(shape,"BoundBox")


def pose(shape):
    return object.__getattribute__(shape,"Placement")


def rotation(placement):
    return object.__getattribute__(placement,"Rotation")
