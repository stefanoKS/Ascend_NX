"""Detached fixtures and image-space checks for the offline CPU render worker."""

from concurrent.futures import ThreadPoolExecutor
from math import sqrt
from threading import Event
import unittest

import numpy as np

from ui.rendering.lighting import DEFAULT, Lighting, StudioLighting
from ui.rendering.ray import Scene


CAMERA = dict(axes=((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)),
              focus=(0., 0., 0.), span=8., center=(.5, .5), eye=None)
ISO = dict(CAMERA, axes=((.8, .6, 0.), (-.36, .48, .8), (.48, -.64, .6)),
           focus=(0., 0., 1.), span=7.)
RED = (.85, .06, .04)
BLUE = (.04, .11, .82)
GREY = (.78, .78, .78)
LEFT = Lighting(direction=180, elevation=45, key=100, fill=0)


def panel(center=(0, 0, 0), width=2, height=2, color=RED, opacity=1., axes=CAMERA["axes"]):
    x, y, z = np.array(axes, dtype=float)
    u, v = width / 2 * x, height / 2 * y
    points = np.array(center) + np.array([-u-v, u-v, u+v, -u+v])
    return dict(points=points, normals=np.tile(z, (4, 1)), triangles=np.array([[0, 1, 2], [2, 3, 0]]),
                color=color, opacity=opacity)


def block(color=RED):
    points, normals, indices = [], [], []
    for i in range(3):
        x, y, z = np.roll(np.eye(3), i, axis=0)
        for sign in (1, -1):
            side = panel((0, 0, 1) + sign*z, axes=(x, sign*y, sign*z))
            indices.append(side["triangles"] + len(points) * 4)
            points.append(side["points"])
            normals.append(side["normals"])
    return dict(points=np.vstack(points), normals=np.vstack(normals), triangles=np.vstack(indices),
                color=color, opacity=1.)


def sphere(rings=12, center=(0., 0., 1.), color=BLUE):
    lat, lon = np.meshgrid(np.linspace(0, np.pi, rings + 1),
                           np.linspace(0, 2*np.pi, 2*rings + 1), indexing="ij")
    normals = np.column_stack(((np.sin(lat) * np.cos(lon)).ravel(),
                               (np.sin(lat) * np.sin(lon)).ravel(), np.cos(lat).ravel()))
    grid = np.arange(len(normals)).reshape(lat.shape)
    a, b, c, d = (g.ravel() for g in (grid[:-1, :-1], grid[1:, :-1],
                                       grid[1:, 1:], grid[:-1, 1:]))
    triangles = np.vstack((np.column_stack((a, b, c)), np.column_stack((c, d, a))))
    return dict(points=normals + center, normals=normals, triangles=triangles,
                color=color, opacity=1.)


def render(items, camera=CAMERA, lighting=DEFAULT, **kwargs):
    return Scene(tuple(items), camera, lighting).render(120, 80, **kwargs)


class RayTests(unittest.TestCase):
    def test_interactive_block(self):
        frame = Scene((block(),), ISO, DEFAULT).render(320, 200)
        self.assertEqual(frame.shape, (200, 320, 3))
        self.assertEqual(frame.dtype, np.float32)
        self.assertTrue(frame.flags.c_contiguous)
        self.assertTrue(np.isfinite(frame).all())
        self.assertTrue(np.all((frame >= 0) & (frame <= 1)))
        self.assertGreater(frame[100, 160, 0], frame[100, 160, 2] + .35)
        self.assertGreater(frame[-1, -1].mean(), frame[0, -1].mean() + .05)

    def test_quality_block(self):
        frame = Scene((block(),), ISO, DEFAULT).render(320, 200, quality="Quality")
        self.assertGreater(frame[100, 160, 0], frame[100, 160, 1] + .35)

    def test_studio_block(self):
        frame = Scene((block(),), ISO, DEFAULT).render(320, 200, quality="Studio")
        self.assertGreater(frame[100, 160, 0], frame[100, 160, 1] + .35)

    def test_color_finish_and_lighting(self):
        plate = panel(color=BLUE)
        model = render([plate])[40, 60]
        self.assertGreater(model[2], model[0] + .5)
        copper = render([plate], lighting=Lighting("Copper"))[40, 60]
        self.assertGreater(copper[0], copper[2] + .3)
        dark = render([plate], lighting=StudioLighting("Black rubber"))[40, 60]
        self.assertLess(dark.max(), .3)
        unlit = render([plate], lighting=Lighting(key=0, fill=0))[40, 60]
        self.assertLess(unlit[2], model[2] - .2)
        steel = render([plate], lighting=Lighting("Polished steel", elevation=90))[40, 60]
        self.assertGreater(steel.mean(), copper.mean() + .2)

    def test_true_cast_shadow_moves_on_ground_and_on_second_surface(self):
        box = block()
        right = Lighting(direction=0, elevation=45, key=100, fill=0)
        for items in ([box], [panel(width=10, height=7, color=GREY), panel((0, 0, 2))]):
            with self.subTest(ground=len(items) == 1):
                a = render(items, lighting=LEFT)
                b = render(items, lighting=right)
                self.assertLess(a[40, 80].mean(), a[40, 40].mean() - .12)
                self.assertGreater(b[40, 80].mean(), b[40, 40].mean() + .12)
                self.assertGreater(a[40, 100].mean(), a[40, 80].mean() + .12)
        # Check a strip away from the silhouette. Only the cast shadow moves.
        first = render([box], lighting=LEFT)
        shifted = render([box], lighting=LEFT, sample=2)
        self.assertGreater(np.abs(shifted[26:54, 74:97] - first[26:54, 74:97]).max(), .02)

    def test_partial_transmission_of_direct_light(self):
        receiver = panel(width=10, height=7, color=GREY)
        source = panel((0, 0, 2))
        levels = [
            render([receiver, dict(source, opacity=alpha)], lighting=LEFT)[40, 80].mean()
            for alpha in (0., .5, 1.)
        ]
        self.assertGreater(levels[0], levels[1] + .05)
        self.assertGreater(levels[1], levels[2] + .05)

    def test_perspective_zoom_and_off_center_transformed_view(self):
        item = panel((0, 0, 2))
        planar = render([item])
        perspective = render([item], camera=dict(CAMERA, eye=4))
        def reds(frame):
            return frame[:, :, 0] > frame[:, :, 2] + .3
        self.assertEqual(reds(planar).sum(), 20 * 20)
        self.assertEqual(reds(perspective).sum(), 40 * 40)
        axes = ((0., 1., 0.), (0., 0., 1.), (1., 0., 0.))
        offset = (7., -5., 4.)
        camera = dict(CAMERA, axes=axes, focus=offset, center=(.25, .75))
        item = panel(np.array(offset) + (0., 1., 1.), axes=axes)
        image = render([item], camera=camera)
        rows, cols = np.nonzero(reds(image))
        self.assertAlmostEqual(cols.mean(), 39.5)
        self.assertAlmostEqual(rows.mean(), 49.5)
        self.assertEqual(reds(render([panel((0, 0, 6))], camera=dict(CAMERA, eye=4))).sum(), 0)

    def test_transparency_occlusion_and_snapshot_ownership(self):
        front = panel((0, 0, 1), color=RED, opacity=.45)
        back = panel(color=BLUE)
        original = front["points"].copy()
        for key in ("points", "triangles", "normals"):
            front[key].flags.writeable = False
        scene = Scene((front, back), CAMERA, DEFAULT)
        blend = scene.render(120, 80)
        middle = blend[40, 60]
        self.assertGreater(middle[0], .4)
        self.assertGreater(middle[2], .4)
        self.assertLess(middle[1], .22)
        np.testing.assert_array_equal(blend, render([back, front]))
        np.testing.assert_array_equal(front["points"], original)
        blue = render([back])
        np.testing.assert_array_equal(blue, render([back, dict(front, opacity=0)]))
        self.assertLess(render([back, dict(front, opacity=1)])[40, 60, 2], .22)
        back["points"] += 40
        back["normals"][:] = 0
        back["triangles"][:] = 0
        np.testing.assert_array_equal(blend, scene.render(120, 80))

    def test_deterministic_progressive_edges_and_smooth_normals(self):
        shape = sphere()
        scene = Scene((shape,), CAMERA, DEFAULT)
        first = scene.render(120, 80)
        second = scene.render(120, 80, sample=1)
        np.testing.assert_array_equal(first, scene.render(120, 80))
        self.assertGreater(np.abs(first - second).max(), .25)
        self.assertGreater(np.std(first[35:45, 55:65, 2]), .03)
        blurred = (first + second) / 2
        self.assertGreater(np.abs(blurred - first).max(), .1)
        # A flat normal fallback is valid even for a two-sided clipping cap.
        cap = panel()
        cap["normals"][:] = 0
        cap["triangles"] = cap["triangles"][:, ::-1]
        self.assertGreater(render([cap])[40, 60, 0], .5)

    def test_distant_origin_odd_triangle_count_and_unused_vertices(self):
        # Section clipping can leave orphan vertices and zero-area triangles.
        ref = panel()
        offset = np.array([1.2e9, -6.2e8, 7.e8])
        points = np.vstack((ref["points"] + offset, (0., 0., -1e20)))
        normals = np.vstack((ref["normals"], np.zeros(3))).astype(np.float32)
        triangles = np.array([[0, 1, 2], [2, 3, 0], [1, 1, 1]], dtype=np.int32)
        shifted = dict(ref, points=points, normals=normals, triangles=triangles)
        other = dict(panel((0, 0, -2), color=BLUE), triangles=triangles[:1])
        distant = dict(other, points=other["points"] + offset)
        for value in (points, normals, triangles):
            value.flags.writeable = False
        a = render([ref, other], camera=CAMERA)
        b = render([shifted, distant], camera=dict(CAMERA, focus=offset))
        np.testing.assert_array_equal(a, b)

    def test_nearest_hit_across_overlapping_packets_and_coplanar_ties(self):
        # More ray/triangle combinations than fit in one packet, including
        # exact ties on two colored sheets. No cartesian-product allocation.
        bottom = panel(width=12, height=12, color=BLUE)
        top = panel((0, 0, 1), width=12, height=12)
        coincident = dict(top, color=BLUE, triangles=np.tile(top["triangles"], (65, 1)))
        lights = Lighting(key=0, fill=0)
        scene = Scene((bottom, top, coincident), CAMERA, lights)
        rgb = scene.render(28, 20)
        self.assertTrue(np.all(rgb[:, :, 0] > rgb[:, :, 2] + .25))
        np.testing.assert_array_equal(rgb, scene.render(28, 20))

    def test_studio_reflects_an_object_outside_primary_silhouette(self):
        # A 45 degree reflector turns the center ray toward +X. The upright
        # colored card does not cover any of those primary pixels.
        c = 1 / sqrt(2)
        mirror = panel((0, 0, 1), axes=((c, 0, -c), (0, 1, 0), (c, 0, c)), color=GREY)
        card = panel((2, 0, 1), axes=((0, 1, 0), (0, 0, -1), (-1, 0, 0)), color=RED)
        for quality in ("Quality", "Studio"):
            a = render([mirror, card], quality=quality)
            b = render([mirror, dict(card, color=BLUE)], quality=quality)
            self.assertGreater(a[40, 60, 0], b[40, 60, 0] + .002)
            self.assertLess(a[40, 60, 2], b[40, 60, 2] - .002)

    def test_worker_cancellation_during_build_and_trace(self):
        def after(n):
            calls = 0
            def check():
                nonlocal calls
                calls += 1
                return calls >= n
            return check
        with ThreadPoolExecutor(max_workers=1) as pool:
            event = Event()
            event.set()
            for cancel in (event.is_set, after(7)):
                job = pool.submit(Scene, (sphere(),), CAMERA, DEFAULT, cancelled=cancel)
                with self.assertRaises(InterruptedError):
                    job.result(timeout=10)
            scene = pool.submit(Scene, (block(),), ISO, DEFAULT).result(timeout=10)
            for cancel in (event.is_set, after(23)):
                frame = pool.submit(scene.render, 320, 200, quality="Studio",
                                    cancelled=cancel).result(timeout=10)
                self.assertIsNone(frame)
            event.clear()
            fresh = pool.submit(scene.render, 100, 60, quality="Studio",
                                cancelled=event.is_set).result(timeout=10)
            np.testing.assert_array_equal(fresh, scene.render(100, 60, quality="Studio"))

    def test_bad_inputs_fail_before_rendering(self):
        part = panel()
        for item in (None, {}, dict(part, triangles=np.zeros((0, 3), int)),
                     dict(part, triangles=np.zeros((1, 3), int)),
                     dict(part, triangles=np.array([[1, 1, -1]])),
                     dict(part, triangles=np.array([[0, 1, 4]])),
                     dict(part, triangles=np.array([[0., 1., 2.]])),
                     dict(part, points=np.full((4, 3), np.nan)),
                     dict(part, normals=np.zeros((3, 3))),
                     dict(part, color=(0., -1., 0.)), dict(part, opacity=1.1)):
            with self.subTest(item=str(item)[:40]), self.assertRaises(ValueError):
                Scene((item,), CAMERA, DEFAULT)
        with self.assertRaises(ValueError):
            Scene((), CAMERA, DEFAULT)
        with self.assertRaises(ValueError):
            Scene((part,), CAMERA, None)
        for change in (dict(eye=-1), dict(span=0), dict(center=(0, np.inf)), dict(focus=[0, 0]),
                       dict(axes=np.eye(2)), dict(axes=-np.eye(3)), dict(axes=np.ones((3, 3)))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                Scene((part,), dict(CAMERA, **change), DEFAULT)
        scene = Scene((part,), CAMERA, DEFAULT)
        for args in ((0, 2), (1, -3), (1., 2), (4000, 4000), (2, True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                scene.render(*args)
        for opts in (dict(sample=-1), dict(sample=True), dict(quality="Offline")):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                scene.render(1, 1, **opts)
        too_many = np.broadcast_to(np.array([0, 1, 2]), (1_000_001, 3))
        with self.assertRaisesRegex(ValueError, "triangles"):
            Scene((dict(part, triangles=too_many),), CAMERA, DEFAULT)
