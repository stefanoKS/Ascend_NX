# B0 · Pattern Feature, Pattern Geometry and Pattern Body

## Reference and scope

The comparison uses the NX 2406 [Pattern Feature dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id1348177/id1348179.html), [spacing matrix](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id1348177/id1358932.html) and [common definitions](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id1348177/id1356756.html). The installed public NXOpen.xml describes GeometricUtilities.PatternDefinition, PatternSpacing, AngularPatternSpacing, AlongPathPattern, PolygonPattern, SpiralPattern, HelixPattern, PatternFill, PatternOrientation and PatternClockingBuilder. These sources guided the controls and comparison cases. No NX runtime, proprietary artwork, user model or external library is required.

The tests measure Ascend NX behavior. They do not certify an identical NX result. The spacing matrix is especially useful for telling which input combinations belong to each layout. The policy for a span that contains a fractional number of pitches is a local implementation decision.

## Operating the controls

- For **Pattern Feature**, select a feature on the current body. The previous solid identifies the material added or removed. Earlier changes on the same chain can be included. Whole body repeats a standalone solid, including a block with no input solid.
- For **Pattern Body**, select a solid and optionally add further solids. For **Pattern Geometry**, collect shapes such as curves and bodies in the seed list.
- Choose a layout and the two driving values. The seed counts as 1. With Pitch and Span the preview reports the derived count in the first direction before exclusions. Changing the method hides unused inputs and leaves those inputs out of the saved definition.
- Under **Reference point and orientation**, keep the automatic center, choose a datum point or enter work-part coordinates. General uses ordered target points or coordinate systems. Reference reuses a previous pattern's rigid placements.
- Expand **Boundary** for inclusion, exclusion, margins, automatic fill and projection. Each test uses the transformed reference point. Geometry may extend past the boundary.
- Under **Instance points**, choose a number. Use Suppress or Restore, Delete or Undelete, or enter X/Y/Z shifts and an angle before clicking Clock. Unclock removes that adjustment. The older Adjust button and editable rows remain available. Remove edits before excluding a station.
- Choose a quantity under **Vary**. An increment applies per station after the seed. An individual value entered with **Set variance** replaces the calculated value. A blank value clears that override. A scale of 1.5 multiplies each length by 1.5. Hole diameters and depths use part lengths.

## Measured options

The [geometry tests](../../tests/pattern_options/test_pattern_nx.py) use synthetic BREP shapes. The [panel tests](../../tests/pattern_options/test_pattern_nx_ui.py) run the real Window with Qt offscreen at 1,000 × 740 logical pixels. Distances use mm and volumes use mm³.

| Option | Geometry or interaction verified | Test |
| --- | --- | --- |
| Linear in two directions | Count 4 with pitch 8 and count 4 with span 24 agree. Pitch 8 within span 26 leaves the 2 mm remainder unused. Reversing both directions moves the final center to (−14, −10, 0). | test_three_spacing_pairs_in_two_directions |
| Circular | Four 90° pitches, a 270° span with endpoints and a full turn give the same four centers. A closed turn omits the duplicated seam. Three radii and a half-step stagger are measured. | test_circular_seam_sector_and_rings |
| Lists and points | Six stations repeat the increments 10, 5. An angular list repeats 90°, 30°. Editing a datum moves its station. Linear points are projected along the selected axis. | test_pitch_lists_points_and_active_references |
| Along Curve | Length percentages 20 and 80 on a 60 mm path give five first-direction stations. A second path translates the next row. Normal to Path, a picked station, reversed travel and percentage span are exercised. | test_along_percent_point_second_path_and_normal |
| Polygon | Four sides at radius 10 with a pitch of 6 yield 12 stations. Count per side also supports concentric rings. | test_polygon_side_and_rings |
| Spiral | A 10 mm radial change over one turn with pitch 15 yields seven stations. Independent arc-length measurements check each station. Total angle and turns agree. | test_all_helix_dimensions_and_arc_length_spiral |
| Helix | Count with angle and axial step, count or angle with pitch and either turns or span, and the existing angular method all place the fifth pad 8 mm above the first after one turn. | test_all_helix_dimensions_and_arc_length_spiral |
| General and Reference | Editing the destination CSYS updates a rotated pad and a dependent geometry pattern. Switching to fixed orientation changes the dependent center. | test_general_and_reference_propagate_csys_edit |
| Explicit seed and CSYS orientation | Moving the pivot to X=8 differentiates fixed and coordinate-system rotation. A copy's adjustment adds translation and rotation about the copy point. | test_seed_coordinates_orientation_and_offset |
| Face, curve, exclusion and margin | An offset support projects copies onto Z=4. Margin and an internal circle remove further stations. Moving the seed reference changes which copies fit. | test_clipping_projection_margin_and_reference_point |
| Linear fill | A square region yields 9 square, 7 triangular and 5 diamond sites. A 45° rotation matches the diamond count. A 4 × 3 perimeter has 10 sites. | test_fill_and_perimeter_stagger |
| Radial fill | A radius-22 boundary includes circular rings at 10, 15 and 20. Reducing the boundary to 17 removes a polygon ring. Spiral points stay inside the reduced limit. | test_outward_fill_stops_at_boundary_and_rebuilds |
| Feature variance | Rebuild a blind hole at diameters 4, 5 and 8 or depths 5, 4 and 2. Verify removed volume, reject invalid values and undo. | test_feature_increment_diameter_depth_and_rollback |
| Suppress, delete and scale | Stations 2 and 4 are independently omitted. Restoring them changes the solid count from 3 to 5. A zero or negative factor is rejected. | test_delete_restore_scale_and_undo |
| Native history | FCStd reopen retains all three commands. Changing a named pitch from 10 to 12 moves the last referenced copy to (34, 0, 5). Undo restores the original centers. | test_native_reopen_and_parameter_rebuild |
| Body controls | Clock a copy by 3, scale by 1.5, delete another, commit, reopen the editor, undo the clocking and deletion, invalidate the span, cancel and undo. Check for horizontal scrolling. | test_body_clock_variance_delete_edit_and_undo |
| Feature controls | Enter and clear an instance diameter override. Cancel preserves the committed cut volume. A separate whole-body fixture follows an upstream size edit. | test_feature_pitch_and_span_diameter_override, test_standalone_feature_whole_body_and_scale_reedit |
| Geometry controls | Enter angular and radial pitch/span pairs in the actual panel. A reference pattern receives all 12 placements. | test_geometry_circular_rings_and_reference |
| Boundary and point collectors | Select a support face, project copies and edit the margin. Choose a datum point, then switch to helix sizing and check visible fields. | test_boundary_face_pick_and_cancel, test_point_selection_and_layout_specific_controls |

## Verification

The pinned build reported FreeCAD 26.3.0, Open CASCADE 8.0.2, Python 3.13.18 and PySide6 6.11.3. The launcher ran the 13 new geometry tests without native file I/O, the six new panel tests, three earlier pattern panel tests and six Thicken panel tests. **28 passed in 21.972 s**. This subset can be selected from the project root with PowerShell.

```powershell
$tests = Get-Content tests/pattern_options/test_pattern_nx.py |
    Select-String '^    def (test_.*)\(self\)' |
    ForEach-Object { $_.Matches[0].Groups[1].Value } |
    Where-Object { $_ -notmatch 'native' } |
    ForEach-Object { "tests.pattern_options.test_pattern_nx.Patterns.$_" }
.\run.cmd test @tests tests.pattern_options.test_pattern_nx_ui tests.patterns.test_pattern_ui tests.surface_options.test_thicken_options.Panel
```

The broader selection below passed **67 checks in 40.664 s** in a separate pinned Python process. This includes the same 28 checks, native reopen, assembly arrays and prior offset cases. The standard launcher had previously encountered WinError 5 inside Python private temporary directories. This isolated process replaced only `tempfile.mkdtemp` with UUID directories created via `Path.mkdir()` under the isolated test profile or caller-specified parent. No changes were made to the launcher, tests' assertions, native save or open code. On a host with normal temporary directory access, the equivalent full focused selection is

```powershell
.\run.cmd test tests.pattern_options.test_pattern_nx tests.pattern_options.test_pattern_nx_ui tests.patterns.test_patterns tests.patterns.test_pattern_ui tests.component_arrays.test_layouts tests.component_arrays.test_reference tests.component_arrays.test_panel tests.surface_options.test_thicken_options tests.modeling.test_surfaces.SurfaceChecks.test_bounded_plane_offsets_thickness_and_normal_reversal tests.accept_surfaces.test_s_topology.Offset
```

## Persistence and boundaries of support

- Existing Pitch, Span, Fill, Axial, symmetric, skip and adjustment records keep their original field names. The assembly defaults remain separate. All three commands use a single native history item and the existing preview lifecycle.
- Additional dependencies reuse existing history keys. `source` identifies the referenced pattern, `point_refs` the destination frames, `other` the support or second path and `tool` the exclusion loop. `frame`, `destination`, `direction` and `position` refer to datum frames. Face selections use a support token, never a saved face ordinal.
- The implementation keeps whole pitches inside a signed span. It rejects incompatible signs, zero steps, duplicate transforms and layouts exceeding 1,000 stations. Along points must lie on a unique path station. Second-path placement translates rows. Offset-path construction and unrestricted twisting along arbitrary 3D paths remain outside the verified cases.
- Simplified linear fill uses a planar support. Concentric and spiral fill proceed outward from the seed radius on a planar support normal to the rotation axis. Explicit patterns can clip to one supported face or one closed planar curve with an optional exclusion loop. Follow Face projects locations and aligns the local Z direction. It does not redistribute stations by measured surface geodesic distance.
- A referenced pattern must be an earlier original pattern. Reference copies inherit placements, not source-specific scale or cutting dimensions. Adjustment numbers identify the current ordered sequence. Changing the layout, boundary or reference population can renumber displayed copies.
- Variance covers direct single-hole diameter, blind-hole depth and uniform scaling of whole bodies or geometry. Other patterned features repeat their material changes. There is no unrestricted feature expression replay, reusable-reference remapping, independent copied feature groups, spreadsheet editor or navigator instance menu. Rigid copies of separate solids remain a compound.
- Suppression and deletion use separate reversible station lists. Both omit the BREP copy. The UI provides numeric station selection and editable rows. In-viewport station markers and per-instance context menus are absent.
