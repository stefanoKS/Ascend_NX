# B0 · M012 Hole and Threaded Hole

Reviewed the [NX 2406 Hole dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651611/id652741/adv_hole_feat_op.html) first, then the installed public managed descriptions in `NX2406/NXBIN/managed/NXOpen.xml` under `NXOpen.Features.HolePackageBuilder`. The guide describes the workflow. The XML identifies API properties and enumerations. Neither establishes the exact solver, default customer tables, placement by role or the result of an NX session. This implementation uses original code and the project's own geometric presets. NX is never loaded.

The [earlier hole guide](../guides/HOLE-OPTIONS.md) describes the established controls. This packet retains the two existing command IDs, the Work Part, analytic B-rep and native history. **Hole** and **Threaded Hole** share one modeless form. Body stacks are selected under **Boolean and bodies**. The size menu is a UI choice derived from the original drill and fastener keys. A missing new option preserves the earlier behavior.

## Operator check

1. Make a 60 × 40 × 16 mm block. Start Hole. Select Custom and enter 6 mm. Pick the top near (15,20). Apply. Pick the top again near (45,20) and press OK. One solid should remain. The removed volume should be 904.779 mm³. Undo twice.
2. Choose Threaded Hole, Symbolic, M6 and Custom radial engagement. Enter 5.2 mm for the tap. Expand Relief and chamfers, enable relief and use 8 mm diameter, 2 mm depth and 45° transition. Enable its rim chamfer at 1 mm and 45°. Clear Through and drive depth from the 6 mm thread with two extra pitches. The wall starts 3.4 mm below the surface. The cut removes 332.657 mm³. Change a dimension in the preview and cancel to preserve the committed plate.
3. Start Hole on a Ø40 × 30 mm cylinder **with the body selected**. Pick the curved side, set Ø6, clear Through and enter 10 mm depth. Adjust Face U and V to 25 and 50 percent. After changing the cylinder to Ø44 × 36 the entry should be (0,22,18) mm for the standard Z cylinder. Reopen and verify the same axis.

## Options and evidence

Test names below omit the `test_` prefix. **G** refers to [geometry](../../tests/hole_options/test_nx_profiles.py), **W** to [window interaction](../../tests/hole_options/test_nx_window.py), **K** to [prior profiles](../../tests/hole_options/test_kernel.py), **H** to [prior holes](../../tests/holes/test_holes.py) and **P** to [prior panel tests](../../tests/hole_options/test_window.py). Prior tests requiring temporary directories are listed separately from completed checks.

| Guide option / managed API | Behavior and measurement | Scope or difference |
|---|---|---|
| Type, HoleType, HoleForms | Simple, counterbored, countersunk and tapered cutters. Stepped adds a second shoulder. W center_pick_and_separate_angles, G recess_and_flat_bottom, K nominal_drill_conversions_and_reverse. | Threaded Hole is a separate entry. Series is an ordered body mode. No conversion of an existing history item between command IDs. |
| Hole Size, DrillSize, ScrewSize, ScrewFitOption | Custom, Drill size and Screw clearance switch the effective bore. W form_sizes_and_fit_remember_custom_dimensions checks Ø5, 1/4 inch and an M8 Fine clearance of 8.4 mm. H metric_thread_pilot_full_wall_and_symbolic_limits checks all three M6 fits. | Session remembers the last choices. The first menu switch uses 6 mm or M6. Only the active size is saved. |
| Standard, Screw Type, drill fit | Selected metric and inch drills, M3–M16 coarse sizes and clearance presets in [hole_options.py](../../src/machining/hole_options.py). | No fastener head catalog, certified fits, independent drill tolerance table, customer XML editor or NX Customer Defaults. Seat dimensions are explicit. |
| Counterbore diameter, Value / Until Selected / Distance from Selected | Diameter and shoulder depth or a parallel plane with signed offset. Positive extends into stock. P drill_taper_hidden_fields_and_plane_stations exercised the seat and signed offset before its save step. | Planar references. The pilot continues below the seat. |
| Countersink diameter, included angle, custom and clearance relief | A straight recess above the cone adds the specified depth. G recess_and_flat_bottom measures Ø12 to Ø6 at 90° with 2 mm recess, 10 mm total blind depth and 565.487 mm³ removed. | Recess and angle are explicit. The guide does not define all geometric conventions. |
| Taper angle, diameter | Entry diameter and signed taper per side. The tip uses the actual shoulder radius. P drill_taper_hidden_fields_and_plane_stations exercised editing and a 1/4 inch drill. | Taper is limited to unthreaded holes with no chamfers and one target. |
| Thread size, RadialEngageOption, TapDrillDiameter | Standard uses the existing drill. Percentage settings use the engineering approximation D − (3√3 / 4) × pitch × fraction. Custom retains metric pitch and allows direct tap entry. Radial clearance changes the pilot while preserving nominal major diameter. G metric_tap_engagement_relief_and_pitch_link checks 50, 60, 65, 70, 75 and 80 percent. | Presets estimate geometry only. No fit, strength, class or manufacturing certification. |
| Thread depth type, thread depth, Handedness | Explicit length, full wall, turns or 1–3 major diameters in half steps. Left and right, 1–4 starts and runout. G modeled_tap_retains_major_radius_after_customization checks a left-hand groove, two gauge crossings at 2.8 mm and none at 3.01 mm. K multistart_modeled_section_count_and_analytic_volume checks 2–4 starts. | No per-standard thread length table. Symbolic helices are display geometry. Modeled threads cut a truncated V. |
| Relate depth, PitchMultiplier, ThreadAtBothEnds | G metric_tap_engagement_relief_and_pitch_link includes seat, start, span and extra pitches. P thread_controls_depth_and_full_wall_switch exercised switching. K linked_depth_symbolic_lead_twin_ends_and_recovery covers twin ends in the existing suite. | Twin ends require separated finite spans on one continuous through wall. Multi-wall threads remain unsupported. |
| ThreadedReliefDiameter, Depth, Angle, ReliefChamferEnabled, rim offset and angle | Straight relief, conical transition and optional rim chamfer. W custom_tap_relief_expression_and_apply checks a named depth, Apply, invalid diameter, Cancel, undo, edit and reopen. | Use a simple threaded entrance. Relief replaces the entry chamfer. Relief diameter exceeds thread major diameter. Relief and rim angles are measured from the axis. |
| Start, neck and end chamfer offsets and angles | Independent angles or the historic shared angle. Zero offset omits a treatment. G independent_rim_angles integrates three frusta at 30°, 45° and 60°. W center_pick_and_separate_angles verifies edits and invalid input recovery. | Neck requires a shoulder. Exit requires continuous through stock. No automatic table locking. |
| Specify Point, HolePosition | Coordinates, existing points, ordered rows, sketch points, full circles and point sets. H project_datums_point_set_and_sketch_centres. W multiple_centers_reject_other_solid_and_empty_space and P side_reference_offset_pick_and_relocate_consumed_input. | Existing sketches work. No nested Create Sketch route from Hole. Coordinate rows for multi-pick use one entry plane. |
| Point on face, normal direction | Pick center on a face automatically switches to Face point for a curved support. Percent U/V locates a point on the exact trimmed face. W curved_face_pick_uv_follows_radius_and_height checks resize and native reopen. G radial_round_stock checks both sides of a blind floor and through exit. The lead's preselection hook also accepts a cylindrical or spherical face before command launch. | One face point per feature. A nonunique face token or missing trimmed point stops rebuild. See the radial thread measurements below. |
| ProjectionDirection, ProjectPointOntoTargetEnabled, Tolerance | Placement normal preserves historic projected XY. Along vector uses an existing axis with Reverse. Normal to face projects along the placement normal and then uses the local inward normal. With projection off, a 3D point must resolve within tolerance. G face_tolerance_ambiguity_and_rebuild tracks a point from top to side and rejects a corner. W point_body_and_axis_steps_and_projected_edit exercises picks and recovery. | No inferred vector constructor. Ambiguity stops the operation. Select single-body mode for directed holes. |
| StartExtensionEnabled | For oblique entry, extend the cutter above the rim or begin at its center plane. G along_vector_projection_extension_and_reverse projects from (17,12,20) along (3,0,−4), measures 565.487 mm³ through the plate and 551.987 mm³ with extension off. | Skew and curved crossings use simple unchamfered pilots across one wall. Trimmed intersections check topology and volume balance to 0.1% of clipped removal. Other analytic cutters retain the original volume checks. |
| Depth Value, Until Selected, Until Next, Through Body, tip and cylinder depth | Through toggle and advanced limits. Parallel end plane with offset, first exit, last exit and additional symmetric / leave-stock modes. H start_until_offset_next_and_symmetric_material and drill_point_depth_options_and_reverse. W depth_grip_toggle_drag_and_cancel checks a real drag, invalid input and Cancel. | Select Flat for zero tip angle. Conical requires a positive angle below 180°. Directed placement starts at entry and excludes symmetric limits. |
| Series Start / Middle / End, match dimensions | First and intermediate pilots can follow a shared metric clearance fit. The last retains its own fit or tap. G matching_series changes M6 to M8 across 8, 6 and 12 mm plates. The M6 Fine case leaves 61,714.002 mm³. | One Work Part, separate ordered solids. No cross-component cuts, independent intermediate tables or separate NX-style series tabs. |
| Boolean None | Creates standalone solid tools from value depth, with no target. G positive_standalone_tools checks two Ø6 tools with Ø12 seats totaling 791.681 mm³. W positive_without_target_and_switch_back exercises an empty part. | Hole only. No threaded positive tools or target-derived limits. |
| Boolean Subtract and Select Body | Pick or clear the target. W apply_then_pick_second_bore_continues_on_same_solid verifies two successive cuts, one solid and two undos. | Solid targets only. Neither sheet cutting nor NX group scope is implemented. A new stack after Apply needs separate bodies. |
| Dialog and editing | The shared floating or docked host groups form, relief, position, direction, limits, bodies and thread controls. Focused depth, seat, step, relief and length callouts can drive the translation grip. W tests exercise both hosts. | Exact NX appearance and role layout require separate operator comparison. New fields are editable in the Hole dialog. The shared multi-feature dimension list is unchanged. |

## Radial threads on curved faces

Preselect the cylindrical side of a Ø40 × 30 mm shaft, then choose Threaded Hole. Keep Simple, Ø8 mm pilot, 0.55 mm radial thread depth, 1.5 mm pitch, zero start and 6 mm length. Clear Through and enter 10 mm depth. The same inputs work in Symbolic and Modeled. The axis stays at the surface, midway along the shaft at the default U/V values. No offset datum or extra start value is required.

**How depth is measured.** The pilot starts at the selected point. The thread needs solid material around its full major diameter. For a normal circular section with stock radius R and thread major radius r, the first complete wall starts at R − √(R² − r²). The implementation adds 0.0001 mm inside that boundary to avoid a tangential contact. This is a local geometric convention. The Siemens guide and the managed API describe direction, thread length, paired ends and linked depth without specifying this allowance.

For the example, thread travel runs from 0.524538 to 6.524538 mm. Full wall ends at the 10 mm blind shoulder. A length of 9.5 mm will exceed the 9.475462 mm available. A through cut reserves the corresponding clearance at the exit. A paired thread measures the same start from each usable end. A pitch-linked blind shoulder includes the entry allowance.

| Dedicated [radial tests](../../tests/hole_options/test_nx_curved_threads.py) | Evidence |
|---|---|
| Preselected shaft | The [shared integration test](../../tests/integration/test_curved_preselection.py) exercises both commands with a second body present. The command test checks the length callout, edit, disabled Apply and OK for an invalid span, corrected preview and lossless Cancel. |
| Symbolic spans | Helix endpoints and arc length for the default. Full blind and through limits, finite paired ends, spherical entry and M6 linked-depth recalculation on a larger shaft. |
| Modeled spans | Section rings inside the groove cross two flanks. Rings immediately outside the span cross none. The tests check the pilot floor, undo, native copy and reopen, the default full wall and a longer M6 groove. |
| Rejection | Missing material at the root even when the pilot fits, overly long or overlapping spans, an oversized major diameter, angled threads, seats, relief, chamfers and a shaft with an axial opening. |

**Limits.** Use one uninterrupted wall and a simple, unchamfered entry. Threaded oblique crossings and multi-wall radial taps are rejected. The pilot and the full annular thread envelope are checked separately. Modeled cuts must also pass volume, validity and topology checks. For radial sweeps over seven revolutions, the builder splits the exact B-spline spine at its knots for more tractable topology checks. A spine needing over 128 such segments requires a shorter modeled thread or Symbolic. These checks do not establish a manufacturing standard or an NX round trip.

## Dependencies and verification

No package, catalog, dispatcher or history changes in this packet. The part task supplies the lead's curved preselection hook, the dimension grip interface and the `direction` reference. Face locations use the existing face tokens and surface parameter utilities.

Windows offscreen launcher with FreeCAD 26.3, Python 3.13.18, Qt / PySide6 6.11.3 and Open CASCADE 8.0.2. Models are synthetic. Native checks call the host's `saveCopy`, then `Document.open`, compare history and remeasure the regenerated model. Atomic save, independent STEP reading, NX interoperability and the full suite remain with the lead.

The focused run passed 31 tests in 62.876 s. The second run passed all nine window tests at 150% scale in 16.032 s. Both used the same private, writable scratch directory under `.runtime/ux-20261225` for TEMP, TMP and TMPDIR. Reproduce in a fresh PowerShell session from the repository root.

~~~powershell
$scratch = Join-Path '.runtime/ux-20261225' ('hole-check-' + [guid]::NewGuid().ToString('N'))
$env:TEMP=$env:TMP=(New-Item -ItemType Directory -Path $scratch).FullName
$env:TMPDIR=$env:TEMP
.\run.cmd test tests.hole_options.test_nx_profiles `
    tests.hole_options.test_nx_window `
    tests.holes.test_hole_ui `
    tests.hole_options.test_window.Panel.test_side_reference_offset_pick_and_relocate_consumed_input `
    tests.integration.test_part_workflow.PartWorkflows.test_point_driven_hole_and_view_position `
    tests.integration.test_references.Geometry.test_direct_callout_live_update_invalid_undo_and_thread_symbols `
    tests.hole_options.test_kernel.Profiles.test_nominal_drill_conversions_and_reverse `
    tests.hole_options.test_kernel.Profiles.test_multistart_modeled_section_count_and_analytic_volume `
    tests.holes.test_holes.Holes.test_project_datums_point_set_and_sketch_centres `
    tests.holes.test_holes.Holes.test_start_until_offset_next_and_symmetric_material `
    tests.holes.test_holes.Holes.test_drill_point_depth_options_and_reverse `
    tests.holes.test_holes.Holes.test_metric_thread_pilot_full_wall_and_symbolic_limits `
    tests.holes.test_holes.Holes.test_modeled_metric_bore_retains_unthreaded_run_past
$env:QT_SCALE_FACTOR="1.5"
.\run.cmd test tests.hole_options.test_nx_window
~~~

An earlier `.\run.cmd test tests.hole_options.test_nx_profiles tests.holes.test_hole_ui tests.hole_options.test_window` ran 16 tests in 18.715 s. Twelve passed. The P tests for drill and taper, picked stack, stepped chamfers and thread controls reached the native round trip and stopped on `PermissionError [WinError 5]` while creating the atomic save staging directory under a temporary directory. Those four results remain **blocked** in the managed environment. The newly added native-copy tests do not cover atomic replacement. No permission expansion was requested.

### Curved preselection follow-up

The unchanged integration test first reproduced the threaded failure in 1.877 s. After the change, the combined run of that test, the eight new radial tests and the 31 focused cases above passed **40 tests in 89.902 s**. Six additional machining regressions passed in **7.250 s**. Both preselection window tests passed again at 150% in **9.267 s**. These runs used the same pinned launcher and private TEMP setup. The lead is handling the historical atomic-save checks separately.

~~~powershell
$env:QT_SCALE_FACTOR="1"
.\run.cmd test tests.integration.test_curved_preselection.CurvedPreselection.test_hole_on_preselected_curved_face `
    tests.hole_options.test_nx_curved_threads `
    tests.hole_options.test_nx_profiles `
    tests.hole_options.test_nx_window `
    tests.holes.test_hole_ui `
    tests.hole_options.test_window.Panel.test_side_reference_offset_pick_and_relocate_consumed_input `
    tests.integration.test_part_workflow.PartWorkflows.test_point_driven_hole_and_view_position `
    tests.integration.test_references.Geometry.test_direct_callout_live_update_invalid_undo_and_thread_symbols `
    tests.hole_options.test_kernel.Profiles.test_nominal_drill_conversions_and_reverse `
    tests.hole_options.test_kernel.Profiles.test_multistart_modeled_section_count_and_analytic_volume `
    tests.holes.test_holes.Holes.test_project_datums_point_set_and_sketch_centres `
    tests.holes.test_holes.Holes.test_start_until_offset_next_and_symmetric_material `
    tests.holes.test_holes.Holes.test_drill_point_depth_options_and_reverse `
    tests.holes.test_holes.Holes.test_metric_thread_pilot_full_wall_and_symbolic_limits `
    tests.holes.test_holes.Holes.test_modeled_metric_bore_retains_unthreaded_run_past
.\run.cmd test tests.machining.test_machining.Threads.test_shaft_quarter_pitch_stations_on_both_hands `
    tests.machining.test_machining.Threads.test_shaft_full_height_with_coincident_end_caps `
    tests.machining.test_machining.Threads.test_existing_bore_retains_lead_in_and_run_past `
    tests.machining.test_machining.Threads.test_threaded_hole_blind_floor_and_tapered_runout `
    tests.machining.test_machining.Threads.test_symbolic_pilot_clearance_and_reverse_direction `
    tests.machining.test_machining.Threads.test_invalid_limits_seeds_and_wall_breakthrough
$env:QT_SCALE_FACTOR="1.5"
.\run.cmd test tests.integration.test_curved_preselection.CurvedPreselection.test_hole_on_preselected_curved_face `
    tests.hole_options.test_nx_curved_threads.CurvedPanel
~~~

## Integrated rerun

26 December 2026 UTC. All 61 Hole, Mirror and integration checks passed in 71.001 s. This includes the four atomic-save cases, the recovery case and cylindrical face preselection for Hole, Threaded Hole and Mirror Geometry. The lead used the ordinary isolated Windows launcher. The earlier access errors refer only to the specialist run.

```powershell
.\run.cmd test tests.integration.test_curved_preselection tests.hole_options.test_nx_profiles tests.holes.test_hole_ui tests.hole_options.test_window tests.patterns.test_part_mirror tests.patterns.test_part_mirror_ui tests.patterns.test_nx_mirror tests.patterns.test_nx_mirror_ui tests.hole_options.test_nx_window
```
