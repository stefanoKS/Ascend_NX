"""T15 read-only extraction on the FreeCAD 26.3 Python types."""
import gc
import unittest
import weakref

import FreeCAD as App
import Part

from core import cad_values as read


class CadValues(unittest.TestCase):
    def test_translated_ellipse_circle_and_trimmed_arc_use_current_location(self):
        import warnings
        circle = Part.Circle(App.Vector(5, 7, 11), App.Vector(1, 2, 3), 13)
        ellipse = Part.Ellipse(App.Vector(2, 3, 6), 8, 4)
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            for curve in (circle, ellipse, Part.ArcOfCircle(circle, 0, 1)):
                self.assertEqual(tuple(read.center(curve)), tuple(curve.Location))

    def test_exact_values_for_transformed_geometry(self):
        part=Part.makeCylinder(2,15,App.Vector(1,2,3),App.Vector(2,-1,1))
        part.translate(App.Vector(-4,5,3))
        wall=next(f for f in part.Faces if isinstance(f.Surface,Part.Cylinder))
        axis=wall.Surface
        box=part.BoundBox
        self.assertEqual(tuple(read.center_of_mass(wall)),tuple(wall.CenterOfMass))
        self.assertEqual(tuple(read.center(axis)),tuple(axis.Center))
        self.assertEqual(tuple(read.axis(axis)),tuple(axis.Axis))
        self.assertEqual(tuple(read.center(read.bounds(part))),tuple(box.Center))
        self.assertEqual(read.pose(part).toMatrix(),part.Placement.toMatrix())
        self.assertEqual(read.rotation(read.pose(part)).Q,part.Placement.Rotation.Q)
        self.assertEqual(tuple(read.point(part.Vertexes[0])),tuple(part.Vertexes[0].Point))

    def test_face_values_do_not_retain_weak_refs(self):
        shape=Part.makeCylinder(2,15)
        wall=shape.Faces[0]
        def take():
            read.center_of_mass(wall)
            read.center(wall.Surface)
            read.axis(wall.Surface)
            read.rotation(read.pose(shape))
            read.center(read.bounds(shape))
        def count():
            gc.collect()
            return sum(1 for o in gc.get_objects() if type(o) is weakref.ReferenceType)
        take()
        count()
        before=count()
        for _ in range(500):
            take()
        self.assertLess(count()-before,30)
