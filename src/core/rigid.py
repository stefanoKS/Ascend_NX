"""Composition, inverse and symmetry in column-vector, millimetre convention."""
from .frames import ABS, Frame, sub, dot, mul, triple


def pose(f):
    return [list(v) for v in (f.o,f.x,f.y,f.z)]


def unpack(data):
    if not isinstance(data,(tuple,list)) or len(data)!=4:
        raise ValueError("Expected a complete rigid transform")
    return Frame(*(triple(v) for v in data))


def compose(parent,local):
    return Frame(parent.point(local.o), *(parent.vector(v) for v in (local.x,local.y,local.z)))


def relative(parent,world):
    return Frame(parent.local_point(world.o),*(parent.local_vector(v) for v in (world.x,world.y,world.z)))


def inverse(frame):
    return relative(frame,ABS)


def mirrored(frame,plane):
    """Assembly reflection followed by definition-local reflection across YZ."""
    def reflect(v):
        return sub(v,mul(plane.z,2*dot(v,plane.z)))
    return Frame(plane.reflect(frame.o),mul(reflect(frame.x),-1),reflect(frame.y),reflect(frame.z))
