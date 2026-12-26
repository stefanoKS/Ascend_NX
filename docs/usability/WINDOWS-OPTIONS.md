# B0 option evidence for Through Curves, Through Curve Mesh and Sketch

**Earlier review.** The counts and examples here refer to the original usability pass. Use the [command comparison](COMMAND-REVIEW.html) and [U8 windows](U8.html) for later changes and remaining limits.

26 December 2026 · Windows x64 · FreeCAD 26.3 · Qt offscreen · synthetic geometry in millimetres

## Reference boundary

I started at the [Siemens new-user guide](https://www.siemens.com/en-us/products/designcenter/cad-software/new-user/). The two supplied NX 2406 Modeling topics are [Through Curves](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653801/fff_curve_options.html) and [Through Curve Mesh](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid868388/id651691/id653816/fff_mesh_options.html). The static HTML pages provided the option lists for this comparison. I checked the installed public NX 2406 managed API descriptions in `NXBIN/managed/NXOpen.xml` for the following types.

- `NXOpen.Features.ThroughCurvesBuilder` and `ThroughCurveMeshBuilder`
- `NXOpen.GeometricUtilities.AlignmentMethodBuilder`, `Continuity`, `FlowDirection` and `Rebuild`

The tables describe this implementation. They do not establish exact NX layout, defaults, licensing, algorithms or availability in every role. Siemens describes [later boundary splitting changes](https://blogs.sw.siemens.com/designcenter/whats-new-nx-advanced-capabilities/). The local Multiple option below splits the local loft by interpolated station and does not claim that later NX behavior.

## Reproduction

Run in the project root with the pinned launcher. No vendor models or running NX session are required.

```powershell
.\run.cmd test tests.sketch_workflow.test_canvas_entry tests.sweep_options.test_through_geometry tests.sweep_options.test_through_ui tests.sketch_workflow.test_quick
```

For the second pass, prepend `$env:QT_SCALE_FACTOR="1.5"` in an isolated shell. The new tests write unique native copies in the launcher's isolated profile, read them with `Document.open`, measure geometry and remove the copies. They do not exercise atomic file replacement.

For the curved-support pass, run the following command at normal scale and with the scale override above.

```powershell
.\run.cmd test tests.sweep_options.test_through_geometry tests.sweep_options.test_through_ui tests.sweep_options.test_through_contact
```

On the pinned Windows runtime (FreeCAD 26.3.0 build 20261203, Python 3.13.18, Qt 6.11.3), these 34 tests passed in 19.171 s at normal scale and 19.582 s at 150%. Both runs used isolated offscreen profiles. The lead then fixed the shared initializer so a preselected curved face supplies contact and the sketch uses a separate plane. The [preselection test](../../tests/integration/test_curved_preselection.py) passed in 2.190 seconds and again in the combined 219-test run.

The tables use short test names. G refers to [test_through_geometry.py](../../tests/sweep_options/test_through_geometry.py), W to [test_through_ui.py](../../tests/sweep_options/test_through_ui.py) and C to [test_through_contact.py](../../tests/sweep_options/test_through_contact.py). The prefix `test_` is omitted.

## Through Curves

| Option | Observed behavior and limits | Check |
| --- | --- | --- |
| Ordered sections, individual edges, reversal | Select curves, sketches or distinct edge witnesses on one body. The source body stays visible for edge picks. The measured sheet followed a block height change from 5 to 8. | W two_edges_of_one_body_as_sections |
| Start point, end point | Place a datum or isolated sketch point outside the section list. The tip of a radius 10 cone moved from Z 30 to Z 15 and halved the volume. Uses automatic open lofting. Rejects identical tips, missing references and closed V. | W loft_point_pick_cancel_commit_undo, G point_end_associative_cone |
| Sheet, solid and ruled | Closed profiles can enclose a solid. Open profiles create sheets. Ruled sections interpolate linearly and exclude smooth end conditions. | G point_end_associative_cone, constrained_flow_and_patch_count |
| Automatic, segments, arc length, seam | Existing builder remains the default. Segment matching pairs ordered segments. Arc length adds equal length bands. A closed seam is a percentage below 100. | G closed_v_segmented_corner_and_spline_points, earlier test_alignment.test_circular_seams_exact_volume_native_and_step |
| Origin curve | Select a curve on a closed composite section to set the seam. Supports segments, arc length and point matching. | W select_closed_section_origin_curve_and_restore |
| Parameter | Align equal native parameter steps of a single edge. A composite uses an interval per edge. | G projection_parameter_spine_angle_and_developability, closed_v_segmented_corner_and_spline_points |
| By points | Enter 1–32 increasing interior percentages per selected row. All rows require equal counts. Per-row values survive editing and folding. This is numeric station input. | W loft_alignment_points_follow_rows_and_folds, G aligned_loft_and_rebuild |
| Distance, angle | Project onto an axis or measure angles around it. The inverse station search rejects a nonmonotone sampled projection. One open edge per section. | G aligned_loft_and_rebuild, projection_parameter_spine_angle_and_developability |
| Spine curve | A plane normal to the spine at each interior station cuts every section. Requires consistent orientation and a unique internal cut. | G projection_parameter_spine_angle_and_developability |
| Spline points alignment | Pairs distinct knot intervals of single B-spline edges with matching counts. | G closed_v_segmented_corner_and_spline_points |
| Developable | Tests the normals along each ruling of a two-row ruled surface. Rejects twists. Does not search for alternative rulings or generate filler surfaces. | G projection_parameter_spine_angle_and_developability |
| First and last continuity | G0 follows the boundary. Select a plane or one identifiable face per end for G1, G2 or G3. Smooth, open lofting is required. Derivatives on a curved face blend locally into the next section. A circular rim exercises varying support normals across four rational patches. | G constrained_flow_and_patch_count, C rational_rings_varying_normals_and_last_end, cubic_support_nonzero_third_derivative |
| Flow | Default projects chords into the local tangent plane. Isoparametric uses a transverse support direction. Perpendicular uses the in-plane normal to the boundary tangent. A vector must be tangent throughout. Adjacent edges needs unique sides at each endpoint. On a curved face use a single complete open boundary with two distinct side edges. | G flow_uses_adjacent_support_edges, one_end_vector_keep_inputs_and_template_parent, C cubic_support_nonzero_third_derivative, rational_rings_varying_normals_and_last_end |
| Normal ends | Uses an end plane normal or the transverse direction toward the neighboring section for a line. Nonplanar profiles use a sampled least-squares normal, without a separate acceptance case for that approximation. | G single_v_span_normals_and_degree_tolerance, earlier test_alignment.test_smooth_normal_to_both_end_sections |
| Closed V | Returns to the first row. At least three distinct profiles. Smooth aligned closure matches the seam derivative. Ruled closure adds the last interval. End constraints are incompatible. | G closed_v_segmented_corner_and_spline_points |
| Patch type | Single creates one V span of degree N−1 for up to 25 unconstrained sections. Multiple trims at each loft station. Match string pairs segment junctions. | G single_v_span_normals_and_degree_tolerance, constrained_flow_and_patch_count, closed_v_segmented_corner_and_spline_points |
| Preserve shape | Parameter and By points keep sharp composite corners by default. Clearing the switch rounds polyline junctions with tangent arcs. Trim per side is limited to the position tolerance or 40% of the shorter adjacent edge, whichever is smaller. A 0.2 mm trim at 90 degrees leaves a 0.082843 mm corner gap. Single edges stay unchanged. Composite nonlinear profiles require exact corners. The switch is unavailable with rebuild. | G closed_v_segmented_corner_and_spline_points, C preserve_and_round_by_points, preserve_switch_and_legacy_default |
| Construction | Normal uses the section builder. Spline points fits open smooth section samples and tangents. Simple produces a planar region or a coaxial cylindrical or conical surface. With templates it uses the selected spline basis. | G analytic_and_spline_loft, one_end_vector_keep_inputs_and_template_parent |

## Through Curve Mesh

| Option | Observed behavior and limits | Check |
| --- | --- | --- |
| Primary and cross, direction, crossing order | Existing edge and ordered-curve collectors remain in place. Manual reverse and automatic repair are mutually exclusive. The wrapped method also checks winding around the rings. | G mesh_named_degree_and_reverse_ring_direction, solid_wrapped_mesh_and_point |
| Sheet, solid, wrap | Wrapped sheets join the outer rails. Solid also caps the end rings. Single-edge circles or ellipses in one family, open single-edge rails in the other. Add rails when a gap exceeds 180°. A radius 10, height 20 cylinder measured 2000π mm³. | G solid_wrapped_mesh_and_point, W mesh_switch_body_reedit_and_cancel |
| Point ends | Each rail must pass through the same point at the end of the primary family. The triangular sample measured 200 mm². | G solid_wrapped_mesh_and_point |
| Normal, spline points, simple | Normal preserves the three existing network methods. Spline points interpolates positions and tangents per span with a sampled deviation check. Simple merges planar boundaries or uses template fitting. | G mesh_simple_rebuild_and_template, W mesh_continuity_and_restore_settings |
| Boundary patches, through crossings, fitted network | Older behavior is preserved. Boundary patches follow full edges. Through crossings follows the intersection grid only. Fitted network incorporates both path families. | Earlier test_alignment.test_mesh_orient_and_crossings_only and test_network |
| Emphasis, gap, fit, degree and spacing | Existing fitted controls choose primary, cross or split gap correction, crossing and fit limits, cubic or quintic degree, and arc length, centripetal or uniform spacing. | G mesh_spine_changes_station_placement, mesh_plane_curvature_and_quintic_g3, earlier test_network.test_emphasis_gap_limits_parameters_and_thickness |
| Spine | Replaces cross-family station fractions with normalized distance along a spine through at least three primary rows. Checks normality at the end sections. The sample midpoint moved from Y 5 to 10. An invalid spine edit was rolled back. | G mesh_spine_changes_station_placement |
| Origin rail | In a wrapped sheet or solid, choose the open rail that starts the first patch. The default follows the first rail. A chosen rail follows its owner and edge witness after a cyclic reorder, including when the two families are swapped. A missing rail blocks preview. This is a seam on single-edge rings. Arbitrary multi-curve closed strings remain unsupported. | C origin_in_swapped_network_and_stale_rail, origin_combo_and_missing_reference |
| Four boundary constraints | Each primary or cross end accepts a plane or a uniquely identifiable support face in Fitted network. Direct plane selection retains G1. Curved supports require compatible crossing tangents. The new method corrects end derivatives with local knot insertion. Use quintic for G3 on curved faces. Incompatible corner constraints can fail the final checks. | G mesh_plane_curvature_and_quintic_g3, W mesh_continuity_and_restore_settings, C owner_edit_undo_trim_and_reopen, curved_guides_correct_g1_and_g2_both_ends |

## Both windows

| Option | Observed behavior and limits | Check |
| --- | --- | --- |
| Independent U and V rebuild | U follows sections or primary curves. V follows the loft or cross curves. None leaves the basis untouched. Rebuild applies to rectangular nonperiodic sheet patches, up to 64 faces. | G aligned_loft_and_rebuild, mesh_simple_rebuild_and_template |
| Manual | Choose degree 1–9 and 1–48 spans. Fits homogeneous spline coefficients with fixed outer rows. A named degree change from 3 to 5 updated the surface. | G mesh_named_degree_and_reverse_ring_direction |
| Apply to all | Changing an order updates both loft ends or all four mesh boundaries. Each support is chosen separately. G0 clears the references. | W apply_all_orders_preserves_each_support_and_clear |
| Degree and Tolerance | Holds the chosen degree while testing increasing span counts to fit within position, tangent and curvature limits. The local ceiling is 48 spans. | G single_v_span_normals_and_degree_tolerance |
| Auto Fit | Searches bounded degrees and span counts up to the requested maxima. Rejects candidates outside the accuracy limits. No global optimum is claimed. | G aligned_loft_and_rebuild |
| Keep parameterization | Exact degree elevation, rejecting lower degree requests. | G aligned_loft_and_rebuild |
| Template | Uses a single open template curve's degree and knot sequence. A parent edit changed the result from five to four U poles. | G one_end_vector_keep_inputs_and_template_parent, mesh_simple_rebuild_and_template |
| Position, tangent and curvature | Rebuild compares equal UV samples in mm, tangent angle and curvature vectors in 1/mm against the pre-rebuild surface. These are sampled checks. Spline construction checks position on interpolated input spans. | G tolerance_limits_change_acceptance |
| Keep input curves | Controls consumption of source geometry while retaining associative references. Picked solid edges keep their owner available. | G one_end_vector_keep_inputs_and_template_parent, W two_edges_of_one_body_as_sections |
| Sketch, offset, thickness and Boolean | Reuses the original nested sketch and downstream sheet-thickening and Boolean steps. Use a sheet before adding thickness. | Earlier test_sweep_ui.test_ordered_nested_section_for_loft_and_swept and test_network_ui.test_pick_distinct_edges_inside_one_receiver_and_reedit |
| Re-edit, invalid input, cancel and undo | Actual modeless panels, collapsible controls, and document transactions. A rejected edit leaves the prior state and history depth unchanged. | W panel tests, G reject checks |

### Integration notes

The two NX 2406 topics describe face constraints through G2. The installed managed XML lists `GeometricUtilities.Continuity.ConstraintFaces`, `ContinuityType` and the general `ContinuityTypes.G3` enum. G3 here is a local extension. No NX session or Siemens model was used.

| Curved support check | Evidence and limits | Check |
| --- | --- | --- |
| Selection and edit | Select G1 or higher, press Select face, then pick on the displayed body. QTest clicks a projected point on a cylinder in both commands. Zero position tolerance invalidates the preview. Re-entering 0.02 mm restores it. Committing, reopening the panel, clearing to G0 and cancelling preserves the support. Undo removes one transaction. | C viewport_support_numerics_edit_cancel_and_undo |
| Parent regeneration | The face reference uses the existing owner plus a geometry witness in `start_plane`, `end_plane`, `x_plane` or `y_plane`. Moving the cylinder center by -5 mm while increasing radius 10 to 15 mm keeps the shared generator. Normal curvature changes from -0.1 to -0.066667 per mm in both features. Native reopen checks both. Shortening the trim or moving the generator off the support fails without committing. | C owner_edit_undo_trim_and_reopen, wrong_face_ambiguous_token_and_incompatible_rails |
| G1 and G2 | Check distance to the trimmed face, normal angle and transverse normal curvature. On a fitted circular grid the initial normal has a Y component above 0.00001. After G1 the absolute radial alignment is 1 to nine decimal places. G2 matches 1/R at the opposite boundary. Mesh pole shifts due to contact are bounded by position tolerance, separately from the initial network fit. | C curved_guides_correct_g1_and_g2_both_ends |
| Higher derivatives | An extruded cubic spline with x = 10 + 1.2(y/6)² + 0.8(y/6)³ has transverse second and third derivatives of 2.4/36 and 4.8/216 at y = 0. Both builders reproduce these measured values to seven decimal places on native reopen. The remote span retains x = 10. | C cubic_support_nonzero_third_derivative |
| Multiple and rebuild | For a loft split at the middle section, degree elevation preserves G2 on the outer span. The interior section remains on the input line without inheriting the outer face constraint. An inadequate linear refit fails. | C multiple_spans_only_constrain_outer_boundary |
| Wrapped cap | A 180-degree patch can fail the kernel's cap validation. The retry splits the exact wall and uses matching cap segments. Removing a rail, clearing the stale origin and rebuilding a 10 mm radius, 20 mm high cylinder gives 6283.1853 mm³. | C origin_combo_and_missing_reference |
| Verification limits | Checks sample 33 evenly spaced stations plus knots and midpoints. Tangency uses degrees, curvature uses absolute inverse mm and G3 compares the normal third derivative divided by speed cubed against 0.00001 per square mm. No global continuity proof is claimed. One face per boundary, up to 512 boundary poles, with regular parametrization. Ambiguous witnesses, singular directions and incompatible rails are rejected. | C wrong_face_ambiguous_token_and_incompatible_rails, rational_rings_varying_normals_and_last_end |

The stored reference keys are `start_ref`, `end_ref`, `path`, `axis`, `axis2`, `source` and `other`. This allows existing history signatures to notice parent changes. The mesh dialog stores the body type in `output`. The shared builder maps it to `mesh_body` and defaults historical definitions to Sheet. New construction modes fail on unsupported geometry instead of substituting another mode.

The sketch tests in [test_canvas_entry.py](../../tests/sketch_workflow/test_canvas_entry.py) exercise keyboard focus, placement with incomplete inputs, direct dimension edits, standalone point selection, cancellation, native parameter regeneration, both sides of a floating window, and the nested Extrude caller.

## Sketch commands

The [Siemens sketch creation example](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-creating-sketch/) and [Sketch Navigator overview](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/) are references for the larger sketch workflow. The installed NX 2406 public API describes boundary selection and boundary extension under `SketchQuickTrimBuilder` and `SketchQuickExtendBuilder`. The latter's `FindBoundary` also describes picking near the end to extend. The keys and controls below belong to this implementation. All cases below are in [test_quick.py](../../tests/sketch_workflow/test_quick.py).

| Action | Behavior | Test |
| --- | --- | --- |
| Profile | Start with a line. Enter dimensions using Tab and Enter. Each following segment starts at the solved endpoint and carries a coincident relation. A switches to a tangent arc. Picking the previous endpoint does the same. | profile_keyboard_tangent_and_closed_native_undo |
| End or close Profile | Esc, End chain or middle click ends the chain. Close loop or snap to the first point for a closed section. A collinear arc attempt leaves the previous geometry intact. The Extrude case yields 1,400 mm³ and one undo removes the combined operation. | profile_endpoint_toggle_invalid_arc_and_escape, profile_inside_extrude_one_transaction |
| Quick Trim | Hover highlights the removable interval in red. Click to remove the part between cuts or shorten one end. An interior cut keeps both outside pieces. A trimmed circle becomes an arc. | trim_middle_highlight_back_escape_and_cancel, circle_to_arc_and_clockwise_extension, arc_trim_preserves_clockwise_direction |
| Straight-sided loops | Removing a rectangle side leaves a native open polyline. Undo trim restores the rectangle. Independent polygon and polyline sides use the same path logic. | exact_point_boundary_and_open_rectangle_side |
| Quick Extend | Pick near the desired end. The added span appears in teal. Stops at the closest eligible intersection beyond the chosen end. The opposite end is unchanged. | extend_nearest_limit_and_wrong_end, circle_to_arc_and_clockwise_extension |
| Boundaries | Use all available boundaries, or toggle individual boundary curves or points and press middle click. Extend boundaries uses the underlying line or circle beyond its visible ends. Clear returns to automatic boundary choice. | select_farther_boundary_then_extend_its_support, exact_point_boundary_and_open_rectangle_side |
| Protection and cancellation | Ambiguous picks, linked targets, named expressions, incompatible dimensions and dependent patterns or corners are rejected. Undo operates on the last quick edit in this tool session. Cancel discards the pending sketch. | ambiguous_crossing_and_driven_line_are_preserved, trim_middle_highlight_back_escape_and_cancel |

The quick tools edit independent analytic sketch geometry. The preview uses sampled display strokes for hit location and exact part-plane geometry for intersection. There is no drag-to-cut gesture, freeform spline target editing, automatic release of driving dimensions, or permanent associative trim feature. An uncut standalone line requires Delete. Profile starts with a straight segment and toggles into an arc with an explicit action. Sketch-first and feature-first entry share the same task and transaction rules.

### Comparison limits

Current support faces are planar. Template selection uses one open curve per direction. Spline point construction samples positions and tangents rather than recovering the defining-point history of an imported curve. Relative curvature settings are represented here by an absolute curvature-vector error. Rebuild failure blocks the commit. The implementation retains profile corners by splitting at junctions and does not add a smoothing radius when Preserve Shape is cleared. The wrapped network derives its origin from ordered rails rather than a separate origin pick. The legacy options remain available for older definitions.

## Results from this checkout

The lead separately reported 75 sketch and loft regressions passing with ordinary host permissions. The blocked counts below apply to this restricted environment.

| Run | Passed | Blocked | Time |
| --- | ---: | ---: | ---: |
| Focused sketch and Through tests | 37 | 0 | 20.119 s |
| Same tests at 150% scale | 37 | 0 | 21.207 s |
| Existing sketch tests | 45 | 12 | 45.195 s |
| Existing sweep tests | 12 | 20 | 30.069 s |

All 32 blocked cases raised Windows error 5 while accessing subdirectories made by Python temporary-directory handling in this environment. There were no assertion failures in those regression runs. The later portions of the interrupted tests, including some STEP checks, remain unverified. The new native copy checks do not close that gap.

```powershell
.\run.cmd test tests.sketch_workflow.test_live tests.sketch_workflow.test_profiles tests.sketch_workflow.test_names tests.test_sketch_ui
.\run.cmd test tests.sweep_options.test_alignment_ui tests.sweep_options.test_network_ui tests.sweep_options.test_sweep_ui tests.sweep_options.test_alignment tests.sweep_options.test_network tests.sweep_options.test_sweeps
```

A 344-pixel floating host had no horizontal scroll range with the directional rebuild groups expanded in either window. This was an offscreen Qt measurement. Desktop evaluation, full-suite integration, and NX interoperability were outside the specialist's packet.

The lead's [combined checks](evidence/U4.json) completed on the Windows host. All 2,030 discovered cases passed, including the regression modules listed above. [Search test names](CHECKS.html?find=through) to review the individual cases. The [independent NX exchange](BASE-OPTIONS.md#independent-surface-exchange) includes one Through Curves solid and one Through Curve Mesh sheet. It does not test every continuity setting.
