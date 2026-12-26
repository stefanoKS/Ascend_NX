# Edge Blend, Face Blend and Chamfer

These commands edit the active Work Part in the same view as the rest of Modeling. They support imported and native solids. Their history records retain the selections, formulas, dimensions and options. Use **Edit** in the Part Navigator to change them.

## Pick the geometry

1. Select the solid, open **Edge Blend** or **Chamfer**, and choose **Pick edges**. A click near overlapping edges can open Quick pick. Choose the required edge there.
2. Use **Single** for individual edges, **Tangent** for a smooth chain or **Connected** for edges sharing vertices throughout the connected component. **Feature** takes all usable edges of the chosen feature. Changing this rule reevaluates it from the selected edges.
3. To collect the outside perimeter, use **Pick outer loop of a face** and select a face. This adds its individual boundary edges and switches to Single. Inner rings need separate picks.
4. Check the preview and material volume. With an empty edge list, a constant full-length blend or symmetric full-length chamfer retains the existing all-edge behavior. Advanced options require explicit edges.

For **Face Blend**, pick two adjacent support faces with one shared edge. A constant full-length transition checks tangency to the selected faces.

Coordinate rows use Work Part coordinates in document units. Literal picks retain the original point and, when unambiguous, the pair of adjacent planar or cylindrical supports. A resized rectangular block or changed bore diameter can therefore preserve the edge. A missing or split support pair requires reselection. Expression-driven points and edges without a unique supported pair use the exact point-on-edge test.

## Vary a radius or stop before an endpoint

Choose **Variable** for a blend. Set the starting radius and **End radius**. The endpoint with smaller X is the start. Ties use Y, then Z. **Reverse start and end** swaps the direction. Use **Stop short of the ends** for independent, nonnegative setback lengths. The remaining length must be positive.

Each interior row gives the percentage along the remaining edge and the local radius. The following two rows place a 4 mm radius at 35% and a named radius at 70%.

~~~text
35, 4 mm
70, FinishRadius
~~~

Use up to 30 increasing percentages strictly between 0 and 100. **Linear** varies the radius at constant rate within each interval. **Smooth** eases the rate to zero at each specified radius. For normalized station t, its interpolation weight is 3t² − 2t³. The profile is a quarter circle normal to the edge, tangent to both side planes. The longitudinal surface is a rational B-spline. Linear segments may have a slope change at a station. Stops leave planar end faces.

Variable and partial blends require straight convex edges joining perpendicular planes. Limit the selection to disjoint details that fit inside the stock. Whole-edge constant blends continue to use the geometry kernel's fillet builder. A multi-edge corner setback with a curved corner patch is outside this implementation.

## Chamfer a corner or rim

- **Symmetric** applies equal offsets.
- **Two distances** sets independent offsets along the two faces.
- **Distance and angle** measures the angle from the first inset direction to the bevel. At a right-angle corner the other distance equals the first distance multiplied by the tangent of the angle.

On a straight convex edge between planar supports the first inset runs in the direction most closely aligned with X, then Y, then Z. On a complete circular rim perpendicular to a cylinder it runs radially. **Swap the two sides** exchanges the two resulting distances. Straight edge stops leave planar ends. Complete rims accept full-length chamfers. For adjoining straight chamfers the material check counts the common corner wedge once.

## Verification

Run the focused checks from the project root.

~~~powershell
.\run.cmd test tests.edge_details.test_edges tests.edge_details.test_edge_ui
~~~

They measure volumes and section locations, check tangent normals and joined limits, drive Qt pick and edit controls, reject ambiguous or infeasible operations, check undo and cancellation, and reopen native and STEP results. STEP carries the resulting geometry. Keep the native project for subsequent changes to feature parameters.

The option scope follows the public [NX Open EdgeBlendBuilder reference](https://www.ugapi.com/doc/nxopen/a02793.html) and [NX Open ChamferBuilder reference](https://docs.tech-plm.ru/documentation/external/PL20230425447184281/en-US/custom_api/nx_open_c_plus_plus_ref/a55745.html). These references describe authoring choices. The geometry checks above verify this application's section laws and supported cases.

## Related work

After a support changes, recheck both the edge selection and the [wall or shell](WALL-OPTIONS.md) that owns it. The [extracted fillet example](../EXCHANGE.md#extracted-sheets) shows which sheet properties survived a STEP transfer.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
