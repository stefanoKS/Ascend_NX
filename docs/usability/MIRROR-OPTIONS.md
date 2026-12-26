# B0 M023 · Mirror in a work part

**U17 example.** The [mirrored pins](U17.html) use Reuse with remapped Coaxial and Touch references. Changing the Work Part leaves both pins visible. [Native results](evidence/U17-pins.json) show their placements and remaining freedoms after reopen.

The three entries share one task panel. Search for **Mirror Geometry** to select objects, **Mirror Body** to copy entire source features, or **Mirror Feature** for material changes. **Extract Geometry → Type → Mirror Body** opens the same body panel and retains the selected work-part source. The existing [part mirror guide](../guides/PART-MIRROR.md) describes the original solid, sheet and history workflows.

## Reference basis

I reviewed the Siemens NX 2406 public [Mirror Feature dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id652976/id1627755.html), [Mirror Geometry dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/xid603607/xid603623.html) and [Mirror Body procedure](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid867532/id651511/id652536/create_features_mirror_body_ht.html) first. I then checked the installed NX 2406 managed NXOpen.xml descriptions. The relevant public types are in `NXOpen.Features`.

| Public API | Reference questions |
| --- | --- |
| `MirrorBuilder` | FeatureList, ReferencePoint, UseInferredReferencePoint, SetReferencesToReuse, CsysMirrorOption, MaintainThreadHandedness and MaintainHelixHandedness |
| `MirrorFeatureBuilder` | FeatureSet, Plane, PlaneOption and PlaneConstructor |
| `MirrorBodyBuilder` | MirrorBodyCollector, Plane, FeatureOption, Associative, CopyGroups, CopyThreads, InheritDisplayProperties, InheritMaterial, ReverseDirection and ParentPartType |

These names identify the comparison points. The XML does not establish the screen layout or numerical behavior of a particular NX role. The checks below use the Ascend NX work part. No live NX session, NX file or Siemens artwork was used.

## Operation and evidence

Test names below omit the `test_` prefix. **Model** refers to [test_nx_mirror.py](../../tests/patterns/test_nx_mirror.py) and **Window** to [test_nx_mirror_ui.py](../../tests/patterns/test_nx_mirror_ui.py).

| Option or action | Working behavior and observed evidence |
| --- | --- |
| Command entry and middle button | Window `finder_geometry_and_body` and `extract_body_dispatch` each preview 96 mm³. `middle_click_and_plane_pick` calls the Window selection-advance route after picking a body. The next pick of ABS.XY puts the low side at Z = −3 mm. Physical mouse hardware was not tested. |
| Source features and groups | Pick a seed, then add individuals or groups. The panel expands a group to current IDs. History order governs replay. Window `group_picks_and_independent_planner` confirms the selected pair and the separate copies. One hundred distinct sources or geometry objects are allowed. Later changes to group membership do not rewrite stored selections. |
| Input and receiving solids | Select a before solid explicitly to compare a range of changes, or use the direct parent. Pick a receiving body independently. Window `receiver_survives_reselecting_source_body` changes the source and measures 180 then 156 mm³ with the same receiver. Cancel during re-edit retains 156 mm³. The original [regression cases](../../tests/patterns/test_part_mirror.py) cover nonconsecutive features and consumed receivers. |
| Material replay | A single valid receiving solid is required. Added and removed material are replayed separately. Allow partial changes permits overlapping non-hole details. Direct holes require full transfer. Window `old_pair_edit_offset_and_receiver` reads a legacy before/after pair, checks 20,000 − 80π mm³ and moves the reflected hole axis to X = 14 mm on edit. |
| Source reference point | The default uses the first material change's bounding-box center. A chosen point overrides it. The reflection publishes a usable `Point1` support. Model `thread_symbol_and_reference_point` changes the source point and checks the reflected location moves from (18, 0, 5) to (19, 4, 5) mm. This point provides downstream placement without moving a pure plane reflection. |
| Reuse parent reference | For one source with an explicit placement plane, reuse translates the reflected detail along the original support normal back onto that support. Parallel original and reflected supports are required. Window `independent_receiver_parent_reuse_and_source_point` turns a disconnected result into a 20,000 + 16π mm³ solid and rejects an oblique reuse. Other parent references cannot be individually remapped. |
| Maintain thread handedness | Direct thread cuts are regenerated with the opposite hand before reflection. Model `modeled_thread_helix_sense_and_full_volume` measures axial and circumferential tangents on both sides, verifies the opposite-hand setting and compares the full transferred volume within 0.002 mm³. Small integration residuals on helical BREP faces trigger a second Boolean check for missing material. A symbolic decoration alone has no material to replay. |
| Copy symbolic threads | With a symbolic threaded hole, Model `thread_symbol_and_reference_point` measures the helix direction and two displayed curves, then one with copying off. Independent BREP copies exclude display curves. |
| Maintain helix handedness | Select a complete native helix in Geometry. Model `helix_hand_and_pitch` measures the signed tangent before and after changing the switch. Changing pitch to 4 mm on a two-turn helix yields 8 mm height. A selected edge of the helix follows an ordinary geometric reflection. |
| Solid, sheet and curve geometry | Select entire work-part shapes or collect individual details. Model `mixed_curve_and_sheet_detach` checks 20 mm² of sheet and 19 mm total edge length. Moving the source moves the live copy to X = −7 mm while the detached copy stays at −4 mm. |
| Individual faces, edges and vertices | Model `planar_face_stable_edge_and_vertex` measures a face changing from 18 to 30 mm², checks a copied edge's length and a vertex coordinate, and rejects a moved vertex or duplicate selection. Face and edge identity uses the existing support tokens. A vertex must resolve to exactly one original coordinate. For a moving point, select a datum. |
| Curved face and Apply | Window `cylindrical_face_pick_and_independent_apply` picks a cylindrical wall in the open Geometry panel. Its 112π mm² area remains fixed after Apply, Cancel, undo, redo, a source height change and native reopen. |
| Datums and CSYS | Select points, axes, planes and one CSYS per result in Geometry. Model `coordinate_system_methods_and_point_axis_plane` checks all XY, YZ and ZX axis pairs, determinant +1, support position, edited parent and native reopen. Window `csys_and_helix_controls_follow_selection` checks conditional controls. The mirrored datum is exposed through a named local frame with an exact origin vertex and display guides. It is not a standalone navigator datum node. Collections with datum references stay associative. |
| Existing plane, offset, reverse | Pick a datum plane or an unambiguous planar face. Signed offset is in part units. Reverse negates the offset direction. Window `face_and_edge_in_view_expression_edit_cancel_reopen` enters `MirrorX = 2 mm` in the view, checks X = −4 mm, cancels a zero-normal edit and reopens a reversed result at −6 mm. |
| New plane | Choose Point and normal, Three points, or Midplane. Specify a coordinate or point, an axis or unitless normal components, three non-collinear points or parallel faces. Model `offset_reversed_midplane_and_points` measures the oblique result center at (−0.5, −6) mm and a second mirror driven by the generated `MirrorPlane`. It rejects a dimensioned normal, zero direction, collinear points and coincident or nonparallel supports. Window `midplane_face_and_three_point_collectors` exercises in-view selection. |
| Body join | None retains originals. Unite requires connected solids and a material increase. Sew joins sheets within a positive tolerance. Existing Window `test_pick_planar_face_and_optional_unite` covers 768 mm³ united volume and invalid offset. The earlier [sheet tests](../../tests/patterns/test_part_mirror_ui.py) cover Sew. |
| Associativity and output grouping | Creation of unjoined copies supports linked or independent output. Detached Geometry creates an imported BREP per selected object. Body output can be one combined result or separate results by source feature. Group results creates one new navigator group. The preview and all results share one undo transaction. Window `group_picks_and_independent_planner` checks group identities, undo and source independence. |
| Inherit color and material | Available when the selected body records have color or density and the result has a single source. Model `separate_group_color_density_and_independent` verifies the copied RGB channels, density 7.85 and source motion. The record's material name is copied when present. These are creation-time values. View overrides and changes to later source appearance are outside this option. |

## Limitations and integration

- Commands here operate on the work part. Cross-part links, assembly placement, timestamps, automatic replacement, copied source-group hierarchy and arbitrary expression-level feature replay are outside this implementation.
- Separate body results follow source history items. A compound source remains one result. Creation-time grouping and detached BREP output cannot be switched during an edit. A detached result has no mirror inputs to edit.
- The shared part task calls `part_mirror.plan(panel, parameters)` before final planning and `part_mirror.advance_selection(panel)` on middle-click. No new model signature or history hook is required. Existing target, targets, base, source, plane, end_plane, start_plane, origin, direction, start_ref, end_ref, position and point_refs carry dependencies. A parallel geometry collection stores the typed source and the support token. Older records without a method retain their existing evaluator until edited.
- Mirror Geometry uses a preselected cylindrical face as its source. The [shared test](../../tests/integration/test_curved_preselection.py) checks its reflected bounds, area and undo.

## Reproduce

Use the isolated Windows launcher in the repository root.

```powershell
.\run.cmd test tests.patterns.test_nx_mirror tests.patterns.test_nx_mirror_ui tests.patterns.test_part_mirror_ui.MirrorUI.test_pick_planar_face_and_optional_unite
```

The focused run passed all 20 tests in 19.879 seconds. Pinned runtime measured as Python 3.13.18, FreeCAD 26.3.0, OCCT 8.0.2 and PySide6 6.11.3. The new tests use synthetic work parts. Native checks write a unique FCStd copy with the host writer inside the isolated test profile and read it back with `Document.open`. They compare complete document state and remeasure geometry or supports. The files are removed after reading.

The older `test_end_to_end_postselection_apply_and_receiver` reached the recovery-save stage but the host temporary folder denied access with Windows error 5. The original launcher regression modules and STEP exchange need a host pass by the lead. No elevated retry or full-suite run was performed.

## Integrated rerun

26 December 2026 UTC. All 61 Hole, Mirror and integration checks passed in 71.001 s. This includes the four atomic-save cases, the recovery case and cylindrical face preselection for Hole, Threaded Hole and Mirror Geometry. The lead used the ordinary isolated Windows launcher. The earlier access errors refer only to the specialist run.

```powershell
.\run.cmd test tests.integration.test_curved_preselection tests.hole_options.test_nx_profiles tests.holes.test_hole_ui tests.hole_options.test_window tests.patterns.test_part_mirror tests.patterns.test_part_mirror_ui tests.patterns.test_nx_mirror tests.patterns.test_nx_mirror_ui tests.hole_options.test_nx_window
```
