"""Default controls for measurement-driven modeling and faceted features."""

MESH_OPS = {"implicit_geometry", "facet_equation"}
CONSTRUCTION = MESH_OPS | {"point_cloud"}
CHOICES = {
    "units": ("mm", "in", "cm", "m"),
    "field": ("Sphere", "Union", "Intersection", "Difference", "Torus"),
    "surface": ("Plane", "Cylinder"),
}
_DOMAIN = dict(frame="ABS", radius=8, extent=16, cells=13)
_SCAN = [[3 * i, 3 * j, (i * i + j * j) / 8] for i in range(-3, 4) for j in range(-3, 4)]
CAGE = [[x, y, z] for z in (-6, 6) for x, y in ((-10, -8), (10, -8), (10, 8), (-10, 8))]
DEFAULTS = {
    "point_cloud": dict(
        frame="ABS",
        units="mm",
        points=_SCAN,
        stride=1,
        slice_cloud=False,
        plane="ABS.XY",
        offset=0,
        width=1,
    ),
    "implicit_geometry": dict(**_DOMAIN, field="Sphere", secondary=5, separation=7),
    "facet_equation": dict(**_DOMAIN, equation="sqrt(x*x+y*y+z*z)-r"),
    "lattice": dict(
        target="", frame="ABS", x_cells=2, y_cells=2, z_cells=2, thickness=1, keep_original=True
    ),
    "mesh_repair": dict(target="", raw_mesh=None, weld="0.00001 mm", fill_holes=True, max_gap=10),
    "reverse_engineering": dict(
        source="", surface="Plane", frame="ABS", margin=1, tolerance="0.1 mm"
    ),
    "rapid_surface": dict(
        source="", frame="ABS", u_poles=4, v_poles=4, smoothing=0, tolerance="0.1 mm"
    ),
    "subdivision_shape": dict(frame="ABS", points=CAGE, iterations=1),
}
NOTES = {
    "point_cloud": "Paste XYZ rows or load a text file. Coordinates use the selected units. Section width is centered on the offset plane.",
    "implicit_geometry": "The box extends by the given half-width in every direction. Negative field values are inside. Sampling may miss small details.",
    "facet_equation": "Use x, y, z, radius r and named lengths in part units. Negative values are inside. Use ** for powers 1 to 8, sqrt, sin, cos, abs, min or max. Angles use radians. Sampling may miss small details.",
    "lattice": "Straight square struts follow the chosen axes through evenly spaced grid nodes. The final material is clipped to the envelope.",
    "mesh_repair": "Select a mesh or load a single STL object. Weld close vertices, remove duplicate triangles and orient faces. Optional patches close planar loops within the maximum span. Conversion requires one closed shell.",
    "reverse_engineering": "Fit an orthogonal plane or a circular cylinder to a point cloud. Margin extends the finite sheet. Colors show residual distance at each sample.",
    "rapid_surface": "Fit a single height field over the scan in the selected XY plane. Pole counts and smoothing control the shape. Colors show point-to-surface distance.",
    "subdivision_shape": "Edit eight cage points or drag a handle in the view. Catmull–Clark refinement produces a checked faceted solid. Keep the four corners on each ring in order.",
}
