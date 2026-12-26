# Sweep controls and verification

**Current section selection.** In Swept, Through Curves and Through Curve Mesh, open the active section or guide row and use the ellipsis. Choose **Single Curve** or **Feature Curves**. One pick supplies one station. Use Composite Curve first for a path made of several connected pieces. See [curve rules](../usability/CURVE-INTERACTION.md#curve-selection-options), the [surface audit](../usability/NX-SURFACE-AUDIT.md) and [five earlier NX returns](../usability/BASE-COMMANDS.html#five).

These controls extend Sweep Along Guide, Swept, Tube, Through Curves, Through Curve Mesh and Variational Sweep in the current part. They cover M149–150, S011–013, S031, S032 and S034. Styled Sweep, Section Surface and Swept Volume keep their existing builders and their own tests.

The [NX Open C++ SweptBuilder reference](https://www.ugapi.com/doc/nxopen/a03410.html) describes the lists of sections and guides, location, orientation, alignment, scaling, interpolation and spine options. The [SC2306 SweptBuilder API](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.SweptBuilder.html) provides another public reference for those controls. This implementation uses Open CASCADE and has its own interpolation rules and limits.

## Make a twisted bar

1. Draw a line from (0, 0, 0) to (0, 0, 80) mm. Open **Sweep Along Guide** and choose the line as the guide.
2. Use **Sketch Section** on ABS.XY. Draw a rectangle 10 × 4 mm and finish the sketch. You can also pick an existing planar profile.
3. Select **On guide**, leave both scales at 1 and set **Total twist** to `Turn = 90 deg`. Check the preview, then accept. The end section has turned a quarter revolution. The expected volume is 3,200 mm³.
4. Edit the named angle or the guide to regenerate. The new sketch, named value and sweep share one undo step. Cancelling the entire command discards all three.

Tube and Variational Sweep use **Sketch Guide**. Swept, Through Curves and Through Curve Mesh append **Sketch Section** to the ordered section list. One new sketch can be nested in each feature. Use existing sections for the other positions.

Select a profile before starting **Sweep Along Guide** or start the command and use **Pick section**. Use **Pick guide** to identify the path. For a command with ordered lists, **Pick sections** or **Pick guides** sets which list receives the next selection. You can browse Curve, Surface, Assembly and Modeling while a collector or preview is active.

## Choose how sections travel

| Control | Geometry and limits |
| --- | --- |
| In place | Keep the supplied sections at their modeled locations. With one guide, multiple sections must meet that path once each in order. Multiple crossing guides use the existing sheet network solver. |
| On guide | Place the selected attachment on the path. The sketch horizontal axis defines local X. The guide tangent defines the station normal unless Parallel is active. Use one connected planar wire per section. |
| Start and End (%) | Trim by true centerline arc length after reversing the guide if requested. The selected interval must have positive length. |
| Transport and Frenet | Use the corresponding OCCT pipe frame between sections. Explicit law stations start from the transported frame. |
| Parallel | Hold the section planes parallel to the initial plane. Avoid guides that turn back through these planes. |
| Fixed up | Project the chosen axis across the guide tangent for local X. Choose an axis that stays clear of tangencies. |
| Spine | With **On guide**, select an orientation rail. In Swept the second guide serves this role. At equal fractional distances along the two curves the projected vector between them sets local X. **Scale by guide separation** multiplies scale by the ratio to the initial projected spacing. |
| Profile offset | Offset a single closed section by a signed distance before scaling. |
| Sheet thickness | Use a signed offset or symmetric thickness to make a solid from a valid sheet. A zero value leaves the sheet open. |
| Boolean | Combine a solid result with an existing solid using Unite, Subtract or Intersect. New leaves input bodies intact. |

With **On guide**, choose **Center** for the length-weighted center, **Start** for the first vertex, or **At percent** for an arc-length location on the ordered outline. **Sketch origin** uses each sketch's local origin. **Datum** projects a selected point onto each section plane. **Local X** and **Local Y** shift the scaled profile in the rotated station frame. The shifts use part length units and accept named expressions. Changing the selected point or sketch placement regenerates the attachment.

For a tube, select an outside diameter and either a bore or a wall thickness. A zero bore makes a rod. Wall thickness must be strictly less than the outside radius. Sheet output starts at the outside diameter. Tube preview shows centerline length, diameter, bore for solids, and sampled clearance to a bend center on curved paths. Clearance uses 25 curvature samples per edge. The finished shape receives an OCCT validity and interference check. This sample does not certify a global minimum on freeform paths.

Use **Pick edge** in the single-guide commands to collect one edge or a tangent chain from a body. Picks use interior coordinates and, when unique, adjacent support names. Rebuilding a renamed or split support can require reselection. The guide owner remains visible unless it is also consumed by the Boolean. Disconnected guides, kinks and ambiguous edge points are rejected.

## Drive section laws

For multiple sections, use **Stations (%)** such as `0, 25, 100` or leave the field empty for equal spacing. Start and end scales are positive multipliers. Total twist adds to the starting angle. Each interior law row contains percentage, scale and absolute angle. For example, `25, 2, 0` doubles the profile at one quarter of the selected path. With multiple sections each law row must coincide with a section station. A maximum of 30 interior law rows and 48 supplied sections applies. Keep twist changes within 45° between distinct sections.

With a single profile, the builder inserts stations at intervals of at most 15° of twist, with at least eight intervals per law span when a spine drives orientation. The upper bound is 48 generated intervals. Changing sections need an open path. **Smooth** builds an interpolating pipe through the station wires and can overshoot between them. **Intervals** builds a separate pipe between each pair of stations, then joins the results. Use Intervals to form consecutive straight conical segments. Closed profiles are required for solids.

The persisted shape is a CAD boundary representation. Interpolation is numerical. Nine outline samples per station must reach the resulting boundary within 0.0001 mm. This does not promise an analytic helicoid, continuous exact law agreement, or rail contact between stations. Multiple crossing rails stay available in the in-place sheet workflow. On-guide placement accepts a centerline and one optional orientation rail.

## Align Through Curves sections

- **Automatic** uses OCCT's loft alignment. With at least three sections, **Close in loft direction** joins the last section back to the first.
- **Segments** pairs corresponding segments of profiles with equal edge counts. Each edge occupies an equal share of the normalized perimeter.
- **Arc length** divides each perimeter into equal length bands and adds boundaries for every edge junction across the profiles. Different segment counts are allowed. Choose 1–64 bands. Within each band the surface follows the converted curve parameters.

For either explicit matching method, select a row and use **Reverse row** or enter a **Seam %**. A seam moves the start of a closed section in the chosen perimeter measure after any reversal. Use a value from zero to less than 100 or an existing scalar expression. Direction and seam follow the original feature when you reorder the list.

**Ruled** makes a separate linear transition between successive profiles. Smooth interpolation uses equally spaced section parameters in a common rational B-spline basis. **Normal to ends** constrains the smooth loft direction to each end plane normal. This requires planar ends and neighbors separated in the normal direction. The explicit methods accept up to 48 distinct sections and 128 resulting bands, with positive rational weights and compatible boundary weights. Use all open or all closed sections. For solid output use closed profiles and planar end caps. A rejected twist, gap or singular station calls for revisiting the order, seam, reversal or section shape.

For a measurable example, create two radius 10 mm circles at Z = 0 and 20 mm. Choose **Arc length**, **Ruled** and **Solid**. The volume starts at 2000π mm³. Move the second seam to 25%. The midsection now passes through (5, 5, 10) mm and the volume is 4000π/3 mm³. Undo returns to the cylinder.

## Through Curve Mesh and crossing guides

Choose two or more primary sections and two or more cross guides. Each primary and cross pair needs one unambiguous crossing. Select a row in either list to reverse it. **Orient by crossings** automatically reverses rows with descending intersections and retains the list order. It rejects missing, repeated or out-of-order crossings. This option is also available in **Swept** with multiple in-place guides.

In **Through Curve Mesh**, **Pick primary edges** adds individual edges to the sections and **Pick cross edges** adds them to the guides. You can use multiple edges of the same body in both lists. A saved geometric reference follows a supported change to its owner. A missing or ambiguous edge requires reselection. The body remains active unless explicitly selected as the Boolean target of a thickened mesh.

**Boundary patches** preserves all four sides of every cell between crossings. It uses single open edge paths. Split conic spans longer than a half-turn with an additional crossing. **Through crossings** interpolates the grid of intersections as one smooth sheet. This can accept multi-edge paths. Between intersections the sheet can depart from the original curves. Each interpolated crossing is checked within 0.00001 mm. Automatic orientation and crossing interpolation accept at most 1,600 crossings. A signed thickness can turn a suitable mesh sheet into a solid.

### Fit one sheet to both curve families

Choose **Fitted network** to follow the curves between crossings in a single B-spline face. This uses a Gordon surface, combining a loft through each curve family and subtracting their shared contribution at the crossing grid. The input curves are unchanged. Only the intervals between the outer crossings are used.

| Control | Effect |
| --- | --- |
| Intersection tolerance | Accept a unique closest pair within this gap if the curves miss each other. Overlapping paths, tangent contacts and ambiguous crossings are rejected. |
| Emphasis | **Primary** places each crossing on its section. **Cross** places it on the guide. **Both** uses the midpoint between the two. Corrections are blended along the neighboring curves. |
| Degree | **Cubic** or **Quintic** controls both directions of the final sheet. |
| Station spacing | **Arc length** averages the relative lengths of intervals across a family. **Centripetal** uses square roots of lengths. **Uniform** gives every interval equal parameter width. |
| Fit tolerance | Refine the interpolants until their distances to the input curves at intermediate samples meet this value, before gap correction. The unthickened preview reports the largest crossing gap and measured primary and cross deviations after correction. |
| First or Last primary G1 | Choose a plane or planar face containing that section. All crossing guides must already be tangent to the plane at their respective stations. **Free boundary** removes this condition. |
| First or Last cross G1 | Use the same rule with the two families exchanged. You may specify the four boundary planes independently. |

For a quick comparison, create two horizontal sections from X = 0 to 25 mm at Y = 0 and 20 mm, Z = 0. Cross them with two guides at X = 0 and 25 mm running from Y = 0 to 20 mm at Z = 0.04 mm. The default intersection tolerance rejects the gap. Enter `FittingGap = 0.05 mm` in the intersection callout. The 500 mm² sheet lies at Z = 0.02 mm for Both, Z = 0 for Primary, and Z = 0.04 mm for Cross. Choosing the same plane for all four G1 fields is valid when the entire network lies in that plane.

Use 2–40 open, tangent-connected paths in each family. Each fit direction allows at most 161 interpolation stations, including its ends. The fit checks two interior points per refined interval. The separate preview measurement checks eight subdivisions of each crossing interval. Both are sampled values and can miss larger deviations. Gap correction may increase deviation beyond the fit tolerance. For planar G1 the first two pole rows along the boundary must lie in its supporting plane within 0.000001 mm. Freeform support tangency, curvature matching and a certified global error bound are outside this method.

The installed NX 2406 metadata and public API references for [Through Curves](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.ThroughCurvesBuilder.html) and [Through Curve Mesh](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Features.ThroughCurveMeshBuilder.html) informed the alignment, end, closure and interpolation controls.

## Integrated T17 replay

Run `.\run.cmd test tests.sweep_options.test_t17` for ten offscreen Qt cases. The tests create an explicit guide CSYS in each case. The selection checks switch tabs using Qt mouse events and compare the active collector, inputs, selection, filter, work target, camera, preview object, native state and undo depth.

| Check | Independent measurement or failure |
| --- | --- |
| Rectangle and open strip | Sweep 80 mm with a preselected and a postselected section. Check 3,200 mm³ and 800 mm². |
| Straight and bent hollow tube | Check 1,600π mm³ on the straight path, material inside the bend wall and an empty bore. A too-small bend names segment 2. |
| Asymmetric quarter turn | Check both ends, notch and inside/outside samples for both guide directions and alignment modes, with volume 405π mm³. |
| Two-guide sweep | Inspect the arched and straight boundaries. Shortening the second guide reports section 2 and guide 2. |
| Through Curve Mesh | Inspect four patches against all six splines. Reject and repair reversed guide ordering. |
| Project, bridge and sew | Move the parent by (42, −6, 10) mm and rotate 90°. Check projected and sewn centers, area, tangents and two curvature centers before and after reopening. |
| Broken and crossing chain | Identify a gap on segment 2 and a crossing of 3 with 1. Cancel or repair without changing the previous model on failure. |
| Variational Sweep | Measure eight points on each of the three radii 4, 6 and 3 mm. The quadratic radius law gives 820π mm³. |
| Styled Sweep | Check boundary positions and normals, render reflection stripes on the result and verify their movement on a stripe-angle edit. |
| Swept Volume | The diagonal displacement (2, 3, 4) mm of a 20 × 15 × 10 mm block gives a 5,100 mm³ envelope. |

## Reproduce

Run `.\run.cmd test tests.sweep_options.test_network tests.sweep_options.test_network_ui` for a fitted quarter cylinder and STEP readback, both families' curved interiors, distance and plane checks, repeated owner picks, thickness and Boolean changes, cancel, undo and native reopen. Live NX command comparison was not run.

```powershell
.\run.cmd test tests.sweep_options.test_sweeps tests.sweep_options.test_sweep_ui tests.sweep_options.test_alignment tests.sweep_options.test_alignment_ui tests.sweep_options.test_t17 tests.modeling.test_surfaces tests.modeling.test_advanced tests.integration.test_part_workflow tests.integration.test_continuous
```

The pinned runtime uses FreeCAD 26.3, Python 3.13.18 and OCCT 8.0.2. Checks include the turned bar and quarter-turn loft through native reopen and STEP readback, station radii, volume checks, edge support edits, failed builds, offscreen Qt input, nested sketch undo, and the existing continuous workflow. STEP checks reopen the exported shape using the project adapter. A separate licensed NX round trip of these sweep fixtures was not run.

## Related work

Create or edit the guide in [Curve](CURVE-INPUTS.md), then check the resulting section alignment. For work on adjoining sheets continue with [surface controls](SURFACE-OPTIONS.md) in the same model.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
