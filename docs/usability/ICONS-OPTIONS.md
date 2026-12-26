# B0 · Thicken and command discovery

**Earlier review.** The counts and examples here refer to the original usability pass. Use the [method and command artwork](COMMAND-REVIEW.html) and [U8 windows](U8.html) for later changes and remaining limits.

## Reference scope

Start with [Siemens’ new-user guide](https://www.siemens.com/en-us/products/designcenter/cad-software/new-user/), [Discover NX](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.exnx/exnx_ovr), [Part modeling](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.exnx/tnx_modeling1) and the [NX 2406 Thicken topic](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.modeling/create_freeform_fff_thick_sheet_op). The Siemens [first-part walkthrough](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-modeling-a-part-for-the-first-time/) and the local [reference notes](NX-REFERENCE.md) inform the Home and Sketch checks. Layout varies with role, release and width.

The [public NX 2406 Thicken dialog article](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/id653776/fff_thick_sheet_op.html) confirms the shared signed direction of both limits and the separate reversal control for a variable region. The original viewer link and Discover NX lessons did not return usable topic text. Exact defaults and the Editing features sequence remain unverified. No NX session, vendor screenshots or vendor geometry were used.

## Thicken

Open **Surface → Base → Thicken**. Select a sheet or faces, enter two signed distances from the original support, then choose a Boolean operation. To make a local change, expand **Piercing and variable offsets**, select a face or closed boundary and choose **Pierce**, **New set** or an existing set. Choose **Main offsets** to remove an override. Expand **Settings** for tolerance and gap repair.

The [kernel](../../src/modeling/surface/thicken.py), [panel](../../src/ui/commands/surfaces/thicken_tasks.py) and [focused tests](../../tests/surface_options/test_thicken_options.py) use the existing shared preview, history and file format. All fixtures are synthetic. Dimensions below use mm and volumes use mm³.

| Option | Measured behavior | Test in test_thicken_options.py |
| --- | --- | --- |
| Sheet and face collectors | Viewport clicks select an individual solid face and a detached sheet. The preview rises from 200 to 400. | Panel.test_viewport_face_and_sheet_picks |
| Connected and disconnected inputs | Two adjoining 10 × 10 sheets and a third detached sheet form two solids. One shared set drives two sheets. | Walls.test_connected_and_separate_sheets_shared_sets_reopen |
| Offset 1 and Offset 2 | Limits 4 and 1 give a wall from 1 to 4. Limits 1 and −2 give −2 to 1. Both limits can be negative. Equal limits fail. | Walls.test_signed_same_side_straddling_reverse_and_legacy |
| Reverse normal | Reversing 4 and 1 gives −4 to −1. On an R5 cylinder with limits 2 and −1 the radii change from 4–7 to 3–6. Reaching the axis fails. | Walls.test_cylinder_two_radii_and_fold |
| Reverse a variable set | A local 4 mm wall flips below the support while the 2 mm default stays above it. Reopening the editor retains the switch. | Panel.test_reverse_one_set_independently_and_reopen_editor |
| Show failure data | On an R5 barrel with a −6 offset, the diagnostic isolates Face1 and identifies axis collapse. Correcting the input removes the button. | Panel.test_show_failure_data_identifies_axis_collapse |
| Symmetric total | A 4 mm total spans −2 to 2. Existing single-sheet distance and symmetric definitions use the original offset builder. | Walls.test_signed_same_side_straddling_reverse_and_legacy |
| Pierce faces | An offset of 1 around a closed 10 mm cube gives 728. Removing one cap gives 584 and two opposite caps give 440. Removing every face fails. | Walls.test_closed_shell_and_piercing |
| Pierce a closed curve | A radius-2 opening removes 8π from a 200 wall. Re-editing it as a 3 mm local region adds 4π to the original wall. | Panel.test_pick_loop_pierce_reedit_as_variable_set |
| Variable regions | Independent circular regions use both signed limits. Changing the source radius regenerates the result. Open, off-face, crossing and multiply assigned boundaries fail. | Walls.test_closed_curve_pierce_and_two_variable_boundary_sets |
| Variable corner joins | A 2 mm top and 4 mm side meet in a single 680 wall. A third side gives 1,016. A collapsed corner fails. | Walls.test_variable_miter_two_faces_and_three_way_corner |
| New, Unite, Subtract, Intersect | A 300 wall overlaps 100 of an independent 1,000 block. The three Boolean results are 1,200, 900 and 100. Missing or unsuitable targets fail. | Walls.test_boolean_independent_target_and_failed_edits |
| Tolerance and Heal gaps | A 0.005 gap stays open with healing off, closes within 0.01 and stays separate at 0.001. Volume changes from 400 to 400.1. The source boundary stays fixed. | Walls.test_gap_budget_changes_geometry_without_mutating_sources |
| Reorder, edit, cancel and undo | Moving a source keeps its assigned limits. Invalid input clears the preview and disables OK. Cancel preserves the committed wall and undo restores the pre-command state. | Panel.test_region_pick_reorder_edit_and_cancel |
| Work part and filters | Selecting two perpendicular faces gives 440 outward or 360 inward. Subtract leaves 640. Cancel restores the original filter. | Panel.test_face_picks_reverse_symmetric_and_target_filter_restore |
| Associations and native reopen | An FCStd file reopens at 1,000. Changing the named wall parameter gives 1,200. Undo and resizing one sheet give 1,080. A separate solid-face case follows a block height edit. | Walls.test_connected_and_separate_sheets_shared_sets_reopen and Walls.test_face_owner_follows_resize_miter_and_boolean |

## Verification runs

The pinned environment reported FreeCAD 26.3.0, Open CASCADE 8.0.2, Python 3.13.18 and PySide6 6.11.3. Qt used the offscreen platform. The complete focused selection is reproducible with the following command on a host with working temporary directories.

```powershell
.\run.cmd test tests.surface_options.test_thicken_options tests.modeling.test_surfaces.SurfaceChecks.test_bounded_plane_offsets_thickness_and_normal_reversal tests.accept_surfaces.test_s_topology.Offset
```

- The standard launcher passed 13 checks in 9.098 s. That subset included the four panel tests, the eight wall tests without file I/O and the existing bounded-plane test.
- The standard launcher could not write inside Python's private temporary directories here. Windows returned error 5 during save staging and cleanup. Changing the temp root alone did not resolve it.
- The complete selection passed 17 checks in 10.457 s in an isolated profile. For that process only, `tempfile.mkdtemp` created unique UUID directories with `Path.mkdir()` under the test profile or the supplied parent. Native save, verification, open, undo and model logic ran unchanged. The two counts overlap.
- The lead owns the full regression and integrated B0 decision.

After the independent reverse and failure-data controls were added, all six Thicken panel cases passed in the 28-check launcher run. The [combined 67-check run](PATTERN-OPTIONS.md#verification) passed all 15 Thicken tests and all four earlier offset checks, including source visibility through the lead's history hook. The earlier 13 and 17 counts describe the original packet before these additions.

## S017 · Face rules, boundaries and repair

The follow-up comparison started with the [NX 2406 Thicken dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651701/id653776/fff_thick_sheet_op.html). The local public API reference was `C:\Program Files\Siemens\NX2406\NXBIN\managed\NXOpen.xml`. The relevant members of `NXOpen.Features.ThickenBuilder` are `FaceCollector`, `FirstOffset`, `SecondOffset`, `ReverseDirection`, `RegionToPierce`, `RegionSectionList`, `BooleanOperation`, `RemoveGashes` and `Tolerance`. The selection reference includes `NXOpen.ScRuleFactory.CreateRuleFaceTangent` and `CreateRuleFaceAdjacent`. The connected rule here follows the shared topology of one source. This comparison does not establish identical Siemens rule menus or defaults. The XML also names `ApproximateOffset`. The linked dialog does not document a corresponding control and this implementation offers no approximation switch.

### Try the options

1. Select a face and start Thicken, or use **Pick face** in the command. Select a source row to change its rule. **Review faces** isolates picked faces in orange and related patches in blue. Click **Return to wall** to resume the solid preview. A whole sheet retains all faces until replaced with a seed.
2. Expand **Piercing and variable offsets**. Use **Pick boundary** for one closed curve. For a string of members, click **Add chain**, choose a picking method and collect the pieces in the view. You can change methods during a pick. **Finish chain** previews an opening. Choose **New set** for a local thickness or assign an existing set. The list shows limits and reversal. **Remove region** clears that assignment. **Delete set** clears all its members.
3. When the alert identifies possible gaps, use **Inspect gashes** to see the original edges. Prefer repairing the source first. **Settings** allows healing within the entered tolerance. The separate **Allow up to 10 x tolerance** option permits a bounded change to eligible planar seams. Check the preview and number of solids before accepting.

### Measured option evidence

The [geometry tests](../../tests/surface_options/test_thicken_intent.py) use class `Geometry`. The [offscreen editor tests](../../tests/surface_options/test_thicken_live.py) use class `Live`. Measurements below use mm and mm³. Synthetic imported fixtures are exact BReps generated in the tests.

| Option | Result | Test |
| --- | --- | --- |
| Single, adjacent, tangent, connected | A 1 mm wall on three sewn faces gives 50 from one seed, 100 with the neighbor or tangent rule, and 140 across the right-angle return. Invalid rules and an angle of 95° fail. | Geometry.test_tangent_connected_and_individual_override |
| Tangent angle and named input | On a 15° fold, 14° selects one face and 16° selects two. Undo restores 50. A separate 0.25° named cutoff reopens at 100. Negative angle disables OK. Review shows both highlighted groups. | Geometry.test_angle_cutoff_on_a_fifteen_degree_fold and Live.test_grow_seed_in_view_reopen_and_change_rule |
| Pick a seed or a grown member | A viewport pick on a 10 mm cube grows to six faces and 728. Piercing one side gives 584. Changing the length to 12 in the separate regeneration case gives 816 before and 648 after cap removal. | Live.test_face_pick_connected_miter_and_pierce_member and Geometry.test_connected_faces_regrow_on_block_edit |
| Narrow a rule | A seed replaces the original folded sheet. An override outside the new rule prevents acceptance until cleared or the earlier rule is restored. Clearing it returns 100. | Live.test_replace_whole_sheet_and_recover_excluded_member |
| Single Edge, Edge Loop, Curve Feature and Face Edges | A solid edge belonging to two loops requires disambiguation. A sheet edge loop, a face boundary and a mixed edge and three curves each give a 168 wall from 200. | Live.test_edge_loop_ambiguity_face_edges_and_mixed_chain |
| Outer Face Loop | An actual viewport pick collects four edges. Undo pick removes all four. A fresh pick and commit give 168. Changing the donor width to 5 gives 160. The donor stays visible. | Live.test_pick_face_perimeter_in_view_and_resize and Geometry.test_edge_loop_on_external_body_tracks_resize |
| Open, duplicate, stale or displaced members | An incomplete chain disables OK and stays open for correction. Cancelling restores the previous filter and 200. Duplicate members, invalid slots and a displaced endpoint fail atomically. An off-face loop shows a numbered error and an edge highlight. | Live.test_open_chain_retry_cancel_and_variable_set, Geometry.test_four_curve_pierce_and_variable_set_reopen and Live.test_off_face_boundary_marked_and_removed |
| Pierce, signed variable limits and reverse | Four separate lines cut a 4 × 4 opening in a 10 × 10 × 2 plate, leaving 168. A reversed pair of 4 and −1 gives 248. Native reopen and a change from 4 to 5 give 264. Undo returns 248. | Geometry.test_four_curve_pierce_and_variable_set_reopen |
| List, shared set and Remove region | New set inherits the named offset. A formula shared by two regions gives 216. Removing one member leaves 208. A replacement piercing gives 200, then 300 after updating the named input. | Live.test_shared_region_set_inherits_expression_remove_one_and_replace |
| Detect and inspect gashes | A single imported compound with a 0.005 seam produces two orange non-pickable edges. Edit exposes the hidden source for inspection. Cancel restores the committed result. | Live.test_one_imported_sheet_detects_both_free_edges_on_edit |
| Explicit bounded repair | At 0.001 tolerance ordinary healing leaves two solids totaling 400. Extended repair gives one valid solid of 400.1. The source gap remains 0.005. Native replay retains the repaired volume and the second source edge at 10.005. Disabling healing, cancelling the edit and undoing the feature restore the expected states. | Geometry.test_budget_and_source_immutability and Live.test_free_edges_highlight_budget_and_restore |
| Repair cutoff and ambiguity | A 0.005 seam closes at 0.0005 × 10 and stays separate at 0.00049 × 10. A third candidate, unequal edge lengths and a 0.002 step fail. Complete circular rims separated by 0.004 are detected and refused for extended repair. | Geometry.test_tenfold_threshold_and_ambiguous_partner, Geometry.test_shorter_seam_is_never_stretched_by_extended_repair, Geometry.test_unsafe_pair_rejected_and_diagnosed and Geometry.test_matching_circular_rims_detected_without_widening_curves |
| Failure localization | A −6 offset on an R5 barrel marks only its failed face and leaves the sound island visible. Show failure data repeats the diagnosis. Changing to 1 clears the overlay. A stepped seam identifies both faces of the failing group. | Live.test_automatic_failed_face_excludes_other_island_and_recovers, Geometry.test_failure_localization_excludes_sound_island and Geometry.test_unsafe_pair_rejected_and_diagnosed |
| Signed offset handles | The shared grip changes the second offset independently. Reversing limits 4 and 1 on the fixture places the endpoints at Z = 6 and 9. Equal offsets disable OK and remove the handle. | [Handles.test_offsets_and_reverse_preview_independent_cancel](../../tests/surface_options/test_surface_handles.py) |

### Follow-up verification

The two commands below passed 30 checks in 24.221 s and 8 in 4.572 s respectively, with no overlap. The first includes 22 new checks, the six original panel cases, the shared grip case and the bounded-plane regression. The second covers the other eight selected original wall cases. Both used the pinned launcher and its isolated profile with offscreen Qt. No launcher, dependency or temporary-directory settings changed.

```powershell
.\run.cmd test tests.surface_options.test_thicken_intent tests.surface_options.test_thicken_live tests.surface_options.test_thicken_options.Panel tests.surface_options.test_surface_handles.Handles.test_offsets_and_reverse_preview_independent_cancel tests.modeling.test_surfaces.SurfaceChecks.test_bounded_plane_offsets_thickness_and_normal_reversal
.\run.cmd test tests.surface_options.test_thicken_options.Walls.test_signed_same_side_straddling_reverse_and_legacy tests.surface_options.test_thicken_options.Walls.test_cylinder_two_radii_and_fold tests.surface_options.test_thicken_options.Walls.test_face_owner_follows_resize_miter_and_boolean tests.surface_options.test_thicken_options.Walls.test_closed_shell_and_piercing tests.surface_options.test_thicken_options.Walls.test_variable_miter_two_faces_and_three_way_corner tests.surface_options.test_thicken_options.Walls.test_closed_curve_pierce_and_two_variable_boundary_sets tests.surface_options.test_thicken_options.Walls.test_boolean_independent_target_and_failed_edits tests.surface_options.test_thicken_options.Walls.test_gap_budget_changes_geometry_without_mutating_sources
```

The new reopen cases write a native FCStd copy using the host's `saveCopy` in the isolated profile and reload with `Document.open`. They exercise geometry, stored references and parameter regeneration. The two earlier tests that stage saves in a private temporary directory were excluded here in light of the earlier Windows access failure. Full application save staging, the full project suite, STEP exchange and NX execution were outside this follow-up.

## Integration and limits

- [Selection and boundary resolution](../../src/modeling/surface/thicken_selection.py) uses the existing `target` and `tools` for ordered sources. Optional `face_rules` accompanies `face_keys`, with one shared tangent `angle`. Growth follows shared edges in one current shape. Separate sheets can be selected independently. Whole sheets, legacy single-face selections and the original symmetric path remain available.
- A face uses its existing support token when possible. Coplanar patches without a unique support use a checked surface type, area and centroid. A changed or ambiguous witness can require reselection. The [boundary collector](../../src/ui/commands/surfaces/thicken_chains.py) stores explicit selected edge tokens or whole curves. It resolves each member on rebuild. A donor gaining additional edges can require a new pick.
- `targets` holds unique boundary owner IDs. Optional `boundary_chains` lists owner slots paired with edge tokens or an empty string for a whole curve. Original one-curve boundaries still work. The Boolean receiver remains `tool`. The existing history hook calls `modeling.thicken.consumed(args)` to hide whole inputs and the receiver while retaining face donors. No new shared dependency keys or dispatcher changes were needed.
- Each boundary must be one closed unbranched wire inside one selected face. A chain allows up to 256 members and 512 edges, with up to 128 stored chains. Use separate chains for disjoint regions. Projection, loops crossing face seams, nested region behavior and automatic self-intersection repair are outside these checks. A variable region uses constant limits and reverses relative to the main direction. Set fields accept lengths and references to existing expressions.
- The [inspection overlay](../../src/ui/commands/surfaces/thicken_feedback.py) looks for paired full straight edges or complete coaxial circular rims on different selected faces within the larger of 0.01 mm and ten times the entered tolerance. It can also flag intentional splits and unsewn coincident edges. Partial seams, general freeform boundaries, same-face gaps and edges at most twice the gap length are outside this scan. A clean scan does not certify a sheet.
- Ordinary healing retains the original sheet sewing path. [Extended repair](../../src/modeling/surface/thicken_gashes.py) is opt-in through `extend_repair`. It moves matching free endpoints on copies to their common midpoint within the stated budget. Siemens describes raising edge tolerances. This implementation keeps the offset and Boolean tolerances fixed. Eligible seams need unique aligned straight sides, compatible normals, simple coplanar polygons, free corners, equal offset pairs and a gap smaller than the wall. Larger gaps can leave separate solids. Inspect the final joins.
- The explicit variable corner solver covers straight-sided single-loop planar patches. Other surfaces depend on valid kernel offsets and Boolean joins. Failure data can identify an individual patch, a boundary or the affected connected group. Interactions between islands and a failing Boolean can remain unlocalized.
- The lead's [shared surface handles](../../src/ui/commands/surfaces/surface_handles.py) supply the signed main offsets and drag editing. Variable set offsets are edited numerically. No separate per-region grips or NX visual equivalence were verified.

## Discovery checks

A real offscreen Window was exercised at 1,920 and 900 logical pixels. Home, Modeling, Curve, Surface and contextual Sketch retained all registered actions through tiles, folded menus and overflow at 900. No missing icon was found. The folded Trim Curve and Trim Sheet actions and the five Surface task buttons opened their matching editors.

1. Curve shows **Line**, **Arc** and **Circle** twice. Base starts a 3D curve. Sketch Curves and an exact Finder query start Sketch. Qualify the two button sets and keep Finder labels consistent.
2. The Home and Modeling tile **Draft** opens Draft Body, but entering **Draft** in Finder did not start it. Add the exact alias and retain the separate Draft Faces command.
3. **Profile**, **Quick Trim** and **Edit Parameters** had no exact Finder route during the check. Sketch offered Polyline and Trim line. Confirm functional equivalence before assigning aliases to narrower operations.
