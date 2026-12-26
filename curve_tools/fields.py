"""Native values for the curve commands. All lengths are in part units unless qualified."""
CONTACT={"surface_fillet_curve","virtual_curve","isocline_curve"}
SURFACE={"curve_on_surface","offset_in_face","wrap_curve"}|CONTACT
NOTES={
    "surface_fillet_curve":"Choose two straight segments on a planar or developed cylindrical face. The longer side of each segment is kept by default. Reverse to keep the other side.",
    "virtual_curve":"Choose an axial face or circular blend. Virtual intersection locates the sharp edge between the two supporting planes of a cylindrical blend.",
    "isocline_curve":"Choose a curved face and a direction. Zero means the direction is tangent to the face. The slope sign follows the oriented normal. Freeform contours and error checks are sampled.",
    "revolve_outline":"Choose a solid, rotation axis and a plane parallel to the axis. The plane normal sets the side. Automatic meridians on coaxial shapes, sampled axial sections otherwise.",
    "shape_template":"Fit the second curve to the endpoints of the first. Twist rotates about the chord. Influence ranges from 0 to 1. Check the sampled deviation before accepting.",
    "optimize_curve":"Reduce the control points of an open chain. Distance and tangent limits are checked at sampled stations. The original may already be optimal.",
}
DEFAULTS={
    "surface_fillet_curve":dict(target="",face="",source="",second="",radius=2,reverse=False,reverse_second=False,trim_curve=True,keep_original=True),
    "isocline_curve":dict(target="",face="",axis="ABS.X",angle=0,range_angles=False,end_angle=30,interval=10,intervals=40,angle_tolerance="0.1 deg",keep_original=True),
    "virtual_curve":dict(target="",face="",virtual_type="Rotation axis",keep_original=True),
    "revolve_outline":dict(target="",axis="ABS.Z",plane="ABS.ZX",reverse=False,tolerance="0.02 mm",intervals=20,keep_original=True),
    "shape_template":dict(source="",second="",reverse_second=False,twist=0,influence=1,max_deviation=10,intervals=40,keep_inputs=False),
    "optimize_curve":dict(source="",degree=3,pole_limit=16,tolerance="0.1 mm",angle_tolerance="1 deg",preserve_tangents=True,keep_inputs=False),
    "curve_on_surface":dict(target="",face="",curve_type="Geodesic",u_start=10,v_start=20,u_end=40,v_end=80,
        waypoints=[[16,55],[33,45]],radius=2,start_angle=0,end_angle=90,short_seam=True,keep_original=True),
    "offset_in_face":dict(target="",face="",source="",distance=1,reverse=False,keep_original=True),
    "wrap_curve":dict(target="",face="",source="",wrap_action="Wrap",plane="ABS.XY",seam=0,station=0,reverse=False,keep_original=True),
    "law_curve":dict(frame="ABS",x_law="20*t",y_law="5*sin(360*t)",z_law="0",t_min=0,t_max=1,intervals=32,tolerance="0.002 mm"),
    "text_curve":dict(text="Part 1",plane="ABS.XY",path="",height=5,spacing=0,baseline=0,lift=0,reverse=False,keep_inputs=True),
    "shadow_curve":dict(target="",plane="ABS.XY",projection_detail="Outline",keep_original=True),
    "combined_projection":dict(source="",axis="ABS.Z",second="",axis2="ABS.Y",keep_inputs=True),
    "spine_curve":dict(sections=[],center_method="Area centroid",keep_inputs=True),
}
CHOICES={"curve_type":("Geodesic","Projection","Spline","Circle","Arc"),"wrap_action":("Wrap","Unwrap"),"projection_detail":("Outline","Visible edges"),"center_method":("Area centroid","Curve centroid","Box center")}
CHOICES["virtual_type"]=("Rotation axis","Blend centerline","Virtual intersection")
