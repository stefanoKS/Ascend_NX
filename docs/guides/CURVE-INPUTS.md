# Defining and editing model curves

Use the **Curve** tab or search for **Line 3D**, **Arc 3D**, **Circle 3D**, **Ellipse 3D** or **Studio Spline**. They operate on the work part in the displayed assembly. Open a feature again from the model tree to change its definition. A preview does not change history. OK commits one revision, including any newly named dimensions. Cancel discards it.

## Try an associative arc

1. Define three point datums in the work part at (10, 0, 0), (0, 10, 0) and (−10, 0, 0) mm.
2. Open Arc 3D and choose **Three points**. Select the first, middle and last datums in that order. Inspect the semicircle of radius 10 mm and accept.
3. Edit the middle point to (0, 20, 0). The arc radius becomes 12.5 mm, and the arc still passes through all three datums. Moving that point onto the chord rejects the edit. Undo returns to the semicircle.
4. To use explicit coordinates instead, select **Coordinates** on any point input or click its **Place** button. Clicking the view records local X and Y at the current local Z. When the next input has no datum, the prompt advances to the next point. You can mix typed dimensions and linked points.

All distances use the part units unless the expression specifies units. Angles default to degrees. Try `Turn = 60 deg` in the view on an angled line, then reuse `Turn` elsewhere. Point fields refer to work-part coordinates in the chosen frame or plane. A point datum contributes its evaluated 3D location directly. Three noncollinear points determine a plane even when it differs from the selected coordinate plane.

## Line 3D

| Definition | Behavior |
| --- | --- |
| Two points | Pick or enter the two endpoints. Reverse swaps the starting end before evaluating limits. |
| Along X, Along Y, Along Z, Along axis | Use a local frame axis or a datum axis with length. Reverse changes the direction. |
| At angle | Rotate the local X axis toward local Y or rotate a selected axis projected into the local XY plane. |
| Normal to plane | Use the oriented normal of an eligible datum plane or planar face. |
| Tangent at endpoint, Normal at endpoint | Continue an open edge from its start or end, or turn its tangent 90° in the selected frame plane. |
| Tangent to circle | Choose a start outside a circular support in its plane. **Other intersection** changes the tangent contact. |
| Common tangent | Connect contact points on two coplanar circles or circular arcs. **Cross between centers** selects an internal tangent and **Other intersection** changes sides. |
| Normal to curve | Drop a perpendicular from the specified start to a line or to the nearest radial point on a circle. |

Start and end limits accept **Original**, **Offset** or **Until plane** independently. A signed allowance moves a limit along the oriented line. Positive start offsets shorten the line and positive end offsets lengthen it. An Until plane limit uses the intersection with the unbounded supporting plane. Parallel planes and crossed limits cannot define a valid segment. The direction methods can center their total length on the start with both limits set to Original.

For example, draw an **At angle** line from the origin on ABS with an angle of 60°. Set the end to **Until plane** on a YZ datum at X = 12 mm and enter a 3 mm end offset. The nominal intersection lies 24 mm along the line and the resulting length is 27 mm.

## Arc 3D and Circle 3D

- **Center** uses a point or coordinates with radius or diameter. **Center and point** takes the radius and zero direction from the second point. Center-based arcs use signed start and end angles. **Set angular limits** trims a center-based circle.
- **Three points** passes through ordered start, middle and end positions. A full circle starts on the first point and follows their order.
- **Chord and radius** uses two endpoints and radius or diameter. Select the opposite center with **Other side of chord** and use **Long arc** for the longer route between endpoints.
- **Tangent at endpoint** continues the tangent of a selected open edge through a specified point. An endpoint on the tangent line would require an infinite radius and is rejected.
- **Two tangents** takes two coplanar straight or circular supports plus a radius or diameter. For straight supports the default center is to the left along the oriented edge as seen from the positive plane normal. For circles the default contact is external. Change either side independently for the opposite line offset or internal circle contact. **Other intersection** selects a second solution when one exists. The contact points define the ends of an arc. Input curves are retained.

For a tangent circle or arc, the supports and solution must be in a common plane parallel to the work plane. Tangency on a bounded edge must lie on that edge. No automatic extension of a short support takes place. For an R2 arc, try two lines from (0, 0) to (10, 0) and from (10, 0) to (10, 12). With both default sides, the arc runs from (8, 0) to (10, 2).

## Ellipse 3D

**Center** accepts the major and minor radii and rotation in the work plane. **Axis points** uses a center, a major endpoint and a width point. The perpendicular distance of the width point from the major axis gives the minor radius. The radius must be positive and no larger than the major radius. Angular limits use the ellipse parameter, with local coordinates `(major cos(t), minor sin(t))` before rotation. Limits in descending order give the opposite travel direction. Disable the limits for a complete ellipse.

## Studio Spline

Starting the command leaves the point list empty. The first pick establishes a point. A second compatible pick can produce an open preview. Right-click a numbered point to inspect its available changes. Choose a support near the intended endpoint and set the condition at Start or End. **None** leaves that end independent. **G0** matches position, **G1** adds direction, **G2** adds curvature and **G3** adds the curvature derivative on supported inputs. Incompatible degrees or endpoints disable acceptance until corrected. See the [U7 examples](../usability/CURVE-INTERACTION.md).

**Specify Points** starts active with **Snap Point → Inferred**. Hover over a visible sketch circle. Click when **Arc Center** appears. Repeat on the circumference for **Point on Curve**, then on a separate line for **Mid Point**. Each press adds one row. At an overlap, choose the circle in QuickPick. To force a snap, use the icons or the three dots beside Specify Points. Return to Inferred for the next kind of point. Keep **Associative** on and the rows linked for parent edits. [See the three picks](../usability/U21-WALK.html#en-07).
1. Choose **Through points**. Use **New path** to clear an existing path when necessary. Select a coordinate frame and a placement plane. **XY**, **YZ** and **ZX** use the frame axes. **View** faces the camera. The offset follows the selected plane normal.
2. Click in the model to add points. Click the active **Specify Points** label to end point placement. Drag a numbered point in the view plane, in a local coordinate plane, or along a local axis using **Drag**. To move along a foreshortened axis, turn the view until the axis is visible.
3. Double-click a cell for an exact local coordinate, including units or an existing length expression. Dragging preserves formulas by rejecting a move that would overwrite them. **Insert** adds a row after the selected row. The arrows reorder points with their weights and links.
4. To follow a datum, select a row, choose a point in **Datum** and click **Link row**. During placement a link appends another row. Squares mark controlled positions. **Release** keeps the datum's current coordinates and removes that row's link. For a matched endpoint, change its condition to **None**.
5. Turn on **Show spline poles** to inspect the resulting control polygon or **Show curvature comb** to inspect bending. The comb samples up to 49 positions and scales the tallest tooth to 15% of curve length for each preview. Its scale changes with the curve. These overlays and placement controls last only for the editing session.

| Definition | Behavior |
| --- | --- |
| Through points | Interpolates the ordered 3D positions. Chord spacing uses successive chord lengths, Centripetal uses their square roots and Uniform gives equal parameter intervals. |
| By poles | Builds a uniform rational B-spline from control points. A larger positive weight draws the curve closer to that pole. Enter a dimensionless weight from 0.0001 to 10000. |
| Degree | New through-point curves start at degree 5. Enter 0 for automatic degree or 1 through 12 for an explicit choice. A compatible open fit can elevate the degree. The three-point example has six poles. By poles requires enough poles for the chosen degree. Check [324 measured cases](../usability/U21-SPLINES.html) for the tested conditions. |
| Single segment | Produces one clamped polynomial or rational span. Use automatic degree or the number of points plus specified derivatives minus one. |
| Closed | Closes the spline across the seam. Use three or more distinct ordered positions and omit a duplicate final pole. Single segment and endpoint conditions require an open curve. |

For a rational quarter-circle of radius 10 mm, choose **By poles** with degree 2. Enter (10, 0, 0), (10, 10, 0) and (0, 10, 0) with weights 1, 0.7071067811865476 and 1. At the parameter midpoint both X and Y are approximately 7.071068 mm. Change the middle weight to 1 and the midpoint moves to (7.5, 7.5, 0).

Open Through points splines accept independent **Start** and **End** conditions. **Direction** follows an axis through the current point. **Tangent** and **Curvature** move that end onto the chosen start or end of an open curve or picked model edge. Release any datum on that row first. **Tangent** follows the connecting direction. **Curvature** also matches the curvature vector. Reverse changes tangent direction. Enter a tangent scale from 0.01 to 20, including a named value such as `Boost = 1.5` in the on-screen control. Degree must exceed the highest derivative order at either end.

**Point Set → Defining points** follows resolved datum links, matched endpoints and pole rows. New spline options are stored in the native feature. Old Studio Spline and Fit Curve definitions remain readable. Custom interpolation and pole definitions accept up to 2048 rows. Closely spaced, singular or inconsistent conditions can require fewer constraints or lower degree. Interior derivative constraints, manual knot editing and proportional multi-point dragging are outside this implementation.

The installed NX 2406 NX Open metadata and [StudioSplineBuilderEx API reference](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.StudioSplineBuilderEx.html) informed through-point and pole choices, periodic and single-segment options, and placement and movement controls. Custom interpolation uses the bundled SciPy spline solver and stores the resulting poles and knots in an Open CASCADE curve during evaluation.

## Bridge Curve

Use **Curve → Bridge Curve** to connect two existing supports. Each end takes a curve, a connected path, one selected model edge or a point datum. The original geometry remains intact. An edited parent updates the connection. A missing edge or a conflicting direction at a chain junction requires reselection.

1. Choose a support for **Start**, then another for **End**. **Pick start edge** and **Pick end edge** let you select edges of solids and sheets. For points, choose **Point** at the applicable end and select a datum. A point also needs a direction axis for G1.
2. **At %** measures arc length from the oriented path start. The default bridge runs from 100% of the first support to 0% of the second. Drag a slider or enter a percentage. **Reverse path** changes the origin and direction of that measurement. **Flip tangent** leaves the attachment location fixed.
3. Select a **Match** for each end. G0 uses position alone. G1 adds tangent direction, G2 matches the curvature vector, and G3 matches its derivative with respect to arc length. Point supports allow G0 and G1. **Same** follows the setting at the first end.
4. Adjust the shape using one of the methods below. During preview drag the teal start handle or orange end handle. Existing formulas stay linked. Use the scale fields to edit a formula or name a new one. An exact straight line has no tangent handles.

| Shape | Control |
| --- | --- |
| Tangent scales | Each active end scale sets derivative magnitude relative to chord length, from 0.01 to 20. Start with 1. |
| Depth and skew | At curve parameter 0.5, skew sets the position along the chord as a percentage strictly between 0 and 100. Depth adds a signed distance along the chosen axis projected normal to the chord. |
| Through point | Constrains curve parameter 0.5 to a third point datum. The selected endpoint matches remain in effect. |
| Conic | A rational quadratic joins two G1 ends. Their forward start and backward end tangent rays must intersect. Rho, from 0.001 through 0.999, measures the fractional position from chord midpoint toward their intersection. |

To try **Conic**, set the start point to (10, 0, 0) mm with direction ABS.Y. Set the end to (0, 10, 0) mm with direction ABS.X and flip the end tangent. With both matches at G1 and rho at 0.4142135623730951 the result is a radius 10 mm quarter-circle. Set rho to 0.5 to move its parameter midpoint to (7.5, 7.5, 0) mm.

Bridge Curve constructs a single Bézier span or an exact line. The preview radius estimate uses 81 samples and can miss a smaller radius between samples. Inspect the result for loops when using large scales or tight constraints. The current controls do not fit template curves, enforce a minimum radius or match the interior of a support face. The installed NX 2406 metadata and public [BridgeCurveBuilderEx API reference](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.BridgeCurveBuilderEx.html) informed the independent connectivity, magnitude, conic and depth controls. Numeric conventions above describe this implementation.

## Divide Curve

Select a curve, connected path or one model edge with **Pick source edge**. **Measure from end** reverses the direction before locating cuts. The numbered preview marks the resulting vertices, including previous edge junctions, for paths of up to 128 edges.

| Divide by | Where to cut |
| --- | --- |
| Equal arc length, Equal parameters | Set the piece count. Equal parameters spaces the cuts in the parameter of one edge and may produce different physical lengths. |
| Length step, Arc length | Repeat a step and keep the remainder, or enter one distance along the path. A 20 mm path with a 7 mm step produces lengths of 7, 7 and 6 mm. |
| Percentages | Enter a comma-separated list or toggle **Add cut in view** and click the path. Each click stores a percentage of arc length. At 25 and 75 percent a 60 mm line yields 15, 30 and 15 mm. |
| Points | Choose point datums on the path. Enable **Project to nearest** for off-path points. A point at the center of a circle has no unique projection. |
| Plane, Object | Use intersections with an unbounded datum plane or the selected geometry. |
| Knot points, Corners | Use interior spline knots or changes in tangent direction. **Use numbered location** restricts the cut to one location, starting at 1. |

The default output is one path with additional edge boundaries. **Separate paths** creates a single feature containing individually split wires. Corners always creates separate paths. Use distinct interior cuts and at most 10,000 pieces. Selecting an edge preserves the owning body. If an edit makes the edge ambiguous, reselect it.

## Composite Curve

Use the small **Curve Rule** control or the three dots on the active curve row. **Single Curve** takes individual picks. **Connected Curves** and **Tangent Curves** expand one seed. **Chain Between** takes two ordered picks. **Feature Curves**, **Curves in Group**, **Face Edges** and **Outer Loop of Face** use the chosen source. Inspect the highlighted path and input count before confirming. Cancel in the options window leaves the previous rule and picks intact. See the [per-command limits](../usability/CURVE-INTERACTION.md#curve-selection-options).

1. Select curves in traversal order. **Pick edges** also accepts individual edges of the same solid or sheet. Use the arrows to reorder the rows.
2. Choose **Reverse row** for each backward segment or enable **Orient in order** to find the unique set of directions for that order. If two arrangements work, set directions manually. **Reverse result** changes the final path direction.
3. To complete a loop, enable **Require closure**. **Bridge gaps** adds straight segments up to **Max gap**, including the closing segment if requested. A 0.05 mm gap can be bridged at 0.1 mm and fails at 0.04 mm.
4. Choose **Keep segments** for the original edge types. **Single spline** joins their NURBS representations. **Cubic** and **Quintic** raise lower degrees when necessary and reject higher degrees. Corners remain in place. The join checks total length and seven sampled positions per input edge.

The source curves remain editable. Edges of a body retain their owning geometry. A gap above the limit, self-intersection, duplicate pick or missing edge must be corrected before acceptance.

## Helix

- **Axis** takes an axis, optional start point and signed start offset. The point relocates the axis origin. Choose **Turns** or **Height** and enter the pitch. **Reverse travel** changes the positive axial direction. **Left hand** changes winding.
- **Spine** uses a smooth curve or a picked edge. **From %** and **To %** bound an open interval measured along the oriented path. Enter a pitch to derive turns, or enter turns to derive a constant pitch over the interval. **Transport** carries the starting radial frame along the spine. **Fixed up** projects the chosen radial axis onto each normal plane and requires a direction that stays clear of the tangent.
- **Radial axis** sets the starting direction by projection. **Start angle** rotates it around the initial travel direction. Set radius or diameter and specify a taper or an end size. Radius varies linearly with distance along the axis or spine.
- **Linear** pitch varies with the fraction of turns completed. After fraction `t` of `N` turns, travel is `N t (p₀ + (p₁ − p₀) t / 2)`. For two turns with pitch increasing from 5 to 10 mm, travel is 6.25 mm after one turn and 15 mm after two.

Constant-pitch axis helices use the kernel helix constructor. Spine and changing-pitch results are fitted B-splines. **Fit limit** checks intermediate samples during refinement, so it does not bound the error everywhere. The fit starts at 12 spans per turn or 32 total, whichever is larger, and uses at most 2,048 spans. Axis helices accept up to 10,000 turns subject to the fitting limit. Check clearances independently, especially around tight bends. The sampled bend-radius check cannot detect all self-intersections.

The installed NX 2406 NX Open metadata and the public [DivideCurveBuilder](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.DivideCurveBuilder.html), [CompositeCurveBuilder](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.CompositeCurveBuilder.html) and [HelixBuilder](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.HelixBuilder.html) references informed these choices. The fitting, orientation and joining rules above describe this application.

## Analytic curve selection and scope

Use the **Pick** button to choose one eligible edge of a part or select a single-edge curve from the list. Picks store support identities or geometric witnesses. A missing or ambiguous witness requires reselection. This implementation has explicit definitions, a fixed choice among supported tangent branches, and analytic geometry. It does not provide arbitrary simultaneous constraint inference, freeform interior tangencies, projection onto nonplanar limit faces or automatic support trimming. Angular spans must be shorter than one revolution and longer than zero.

The NX 2406 installed NX Open documentation was read locally for `AssociativeLineBuilder`, `AssociativeArcBuilder` and `Ellipse`. Public API references describe [line point and direction options](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.AssociativeLineBuilder.html), [arc point, tangent and size options](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.AssociativeArcBuilder.html) and [ellipse radii and angular limits](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Ellipse.html). These references informed the controls. The geometry is constructed locally with Open CASCADE. No NX files or runtime are needed.

## Reproduce

Run `.\run.cmd test tests.curve_inputs.test_division tests.curve_inputs.test_composite tests.curve_inputs.test_helix` for view picks, associative parent edits, reordering, curve length and pitch checks, invalid selections, undo, cancellation and native reopen.

Run `.\run.cmd test tests.curve_inputs.test_bridge tests.curve_inputs.test_bridge_ui` for 16 combinations of endpoint continuity, curve and solid edge picks, a datum-driven conic, sliders and handles, invalid references, undo and native reopen.

Run `.\run.cmd test tests.curve_inputs.test_definitions tests.curve_inputs.test_panels tests.curve_inputs.test_studio tests.curve_inputs.test_studio_ui tests.accept_modeling.test_point_sets`. The checks include analytic positions and tangencies, signed limits, rejected branches, native undo and reopen, formulas, local units, Qt picks and editing after acceptance. Spline tests include orthographic and perspective drags, a weighted circular arc, periodic interpolation and matching two known radii. The probes use synthetic geometry. Live NX command comparison was not run.

## Related work

Use the finished curve as a [sweep guide](SWEEP-OPTIONS.md) or place a [point set](POINT-SETS.md) along it. To include curves in STEP, check the scope against [Indexed Plates](../EXCHANGE.md#mixed-object-copies).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
