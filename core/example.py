"""Synthetic T00 part for hands-on acceptance. No files or external references."""

from .model import Document


def example():
    d = Document("mm")
    a = d.add("csys", "Fixture A", offset=(100, 20, 5), angles=(0, 0, 90))
    d.parameter("Rise", "length", "12 mm")
    d.add(
        "plane", "Top", mode="offset", plane=a + ".XY", distance="Rise", width=64, height=48, grid=4
    )
    p = d.add("point", "Station", parent=a, xyz=(10, 4, "Rise"))
    r = d.add("point", "Reflection", mode="mirror", source=p, plane=a + ".YZ")
    d.add("axis", "Centerline", first=p, second=r)
    d.host.clearUndos()
    d.saved = d.state()
    return d
