# Moving, copying, replacing and machining components

## Move a constrained group

Make the common parent the Work Part. Open **Assembly → Move Component** and select a lead component. Additional selected siblings move by the same rigid transform. **Include rigid partners** adds eligible partners and lists their names. Check the preview before applying.

Choose **Dynamic → Rotate about** to select a fixed point in the parent. The three colored arcs center on the selected point. The origin and arrows stay on the component for translation and snapping. Drag an arc or click its grip to type a local angular increment. The panel's angle inputs use the selected coordinate space. With the default component-origin pivot, rotations stay centered on the component.

For example, place the component origin at (12, 4, 0) mm with its local axes parallel to the parent axes. Choose (8, 4, 0) mm as the pivot. A 90° turn around Z moves the origin to (8, 8, 0) mm with either the panel or the Z grip.

**Also moving** counts other siblings displaced by the solved constraints or placement drivers. It names up to six. **Hold other components** rejects a result that would move any of these siblings. Include the partners in the moving group or clear the option to allow their movement. This check compares the solved poses at the current assembly level. It does not create permanent constraints or search for a different mechanism solution. **Follow free directions** projects a requested movement onto the group's available motion.

### Orient or adjust the radius

* **Orient** aligns the selected component coordinate system with a coordinate system on the Work Part or another sibling. The component origin stays at its current position. Choose **CSYS to CSYS** to match the origins too.
* **Radial Distance** takes a measurement point on the component and an axis on the Work Part or another sibling. Select a named axis, or activate the Axis field and pick a cylindrical or conical face, a circular rim or a straight edge. A positive length moves the point outward. A negative value moves inward. The axial position and component orientation remain fixed. A point on the axis has no unique radial direction. An inward move cannot cross the axis.

### Check a move for interference

Use **Check motion** before dragging or entering a value. **Minimum gap** takes a length or an expression. Zero allows touching. Positive overlap always violates the check. The two highlighted colors correspond to the occurrence names in the viewport. The markers identify the measured location. Hidden solids participate in the calculation and keep their hidden state.

| Choice | Preview and acceptance |
| --- | --- |
| Off | The default. Solve the requested placement without clearance checks. |
| Report | Measure the proposed endpoint and allow acceptance. |
| Enforce | Reject an endpoint with interference or a gap below the minimum. |
| Report path | Check intermediate placements. Display the first sampled violation, or the closest measured sample. OK still accepts the requested endpoint. |
| Stop before | On a sampled violation, refine the approach, show the preceding accepted pose and recheck it. **Accept stop** or **Apply stop** commits this shorter movement. The input keeps the original request for review. |

For example, slide a 12 mm shoe from X = 0 to X = 48 mm past another shoe starting at X = 22 mm. Both endpoints have space. With a 1 mm minimum and **Stop before**, the preview stops just short of X = 9 mm. **Report path** identifies the same pair while showing the requested endpoint. **Cancel** discards the motion and markers. Applying the shorter movement adds one undo step. Only the resulting placement is stored in the project.

Panel translation and signed angles are interpolated together. Dynamic grip movements then follow the recorded order, including full turns and fixed pivots. Other modes interpolate the origin along a line and use the shortest orientation change. Each intermediate request goes through the assembly solver. Component copies have no previous pose, so use an endpoint rule when creating copies.

**Limits.** A sampled check cannot establish continuous clearance. Reduce **Path step** for small features and fast-moving followers. The default is 4 mm. It estimates how far points on the solids move between samples. The calculation subdivides entered rotations at 7.5° or less and takes shorter advances on approach. Refinement targets 0.0005 mm of estimated travel. This target is a stopping criterion for the search. The true first contact can fall between samples. Tangential motion, narrow obstacles, changes in the solver branch and nonlinear linkage paths can all hide events.

The check considers solid outputs whose relative placements change, including occurrences in other uses of the same assembly. It excludes construction geometry, standalone sheets and curves. Changing the active membership or rebuilding measured geometry during a move can prevent an inspection. Check the initial position first if a pair already violates the required gap. The preview rejects an incomplete stop calculation. It never creates a physical contact constraint.

Each preview is bounded to 180 solved poses, 2,048 affected pairs and 1,500 exact pair checks. A five-second budget is checked between calculations. An individual kernel operation can take longer. For a move beyond those limits, check shorter movements and review the step size. The check requires the requested endpoint and intermediate poses to solve successfully.

## Carry the displayed subset to a new occurrence

**Copy reference sets** starts enabled for **Copy components** and for new **Mirror Component** operations with Reuse or generated hands. Clear it to display the full copied model. Existing hands retain their own named sets.

* Reused parts keep the same definitions and copy the active assignments, including overrides on nested paths. Different uses of a shared parent retain their respective overrides.
* Generated hands copy the current named sets to local editable sets. Feature groups expand into their body members. Body and component IDs map to their reflected counterparts. Subsequent changes to set membership or assignment on the source do not edit that snapshot.
* A generated hand can reflect solids, sheets and nested components. For a set containing unsupported items, such as a standalone wire, revise the set or clear **Copy reference sets**. The preview identifies the set requiring attention.

These settings affect display and visible-only exchange. Full geometry stays available for analysis and whole-product exchange. Existing occurrences keep their previous assignments when an older project opens.

## Replace a component and review its constraints

1. Select an occurrence in the assembly tree. Open **Assembly → Replace Component** and choose an existing definition or **Browse native part or STEP…**. To pick a replacement already in view, focus the definition field and select that occurrence. A generated pattern member follows its seed. Choose the seed to replace it and its members together.
2. Review the placement count. **Replace every matching sibling** includes other uses of the same definition under this parent. If the parent itself is shared, review its listed occurrences and enable **Apply to all uses of this parent**. Make the parent the Work Part before replacing a branch that contains the current Work Part.
3. Review each constraint, including any suppressed constraints. A unique feature name, role and reference type can transfer automatically. Duplicate or missing matches need a decision. For a compatible face or edge, focus the **Use plane** or **Use axis** field and pick on the replacement. Use the Face or Edge selection filter for a crowded model. A planar face, cylindrical or conical face, circular rim or straight edge can supply a compatible reference. Fit requires an unambiguous mating wall. For an installed variant, choose a named role from the list.
4. Check the solved preview. Teal marks replacements that stay in place. Orange marks changed component placements. The panel lists the shift in millimetres and the angle in degrees. **Keep current positions** blocks changes to the solved positions and orientations of existing active siblings in this parent. This check compares occurrence frames. The geometry inside a replacement may differ.
5. **Cancel** discards the preview. **Apply** or **OK** commits the replacement, reference repairs and approved dependency changes together. Undo restores the previous project.

| Constraint choice | Result |
| --- | --- |
| Keep | Retain the constraint and its current suppression state. Supply every missing role. |
| Suppress | Transfer the constraint with a valid replacement reference and disable it. A saved arrangement can enable it again. |
| Release | Remove this constraint. Its old references no longer need a match. |

Pattern seats and station axes remain required. A change that would leave dangling dependencies is blocked. **Update saved arrangements** removes only the released constraints from the listed snapshots. **Disconnect dependent drives** removes the listed motion rules, including downstream couplings, while retaining their geometric mates. The panel requests fresh approval if the release list or affected dependencies change.

**Display set** keeps existing reference-set names where available. Choose a specific replacement set to use it across the affected active occurrences. A missing set, an incomplete set, or a nested assignment whose path would disappear needs review. **Full model** clears assignments on the replaced branches, including nested assignments. Display sets control visibility. The exact bodies remain in the product.

For example, replace an 8 mm support with a 14 mm support. A follower aligned with its top face rises 6 mm. **Keep current positions** identifies the follower and blocks the change. Suppressing the top-face mate keeps the follower at its original height. Restoring an arrangement with that mate enabled seats it against the new support.

### Replace directly from a file

Choose a Ascend NX native `.FCStd` file, or a `.step` or `.stp` file. The current project stays open. The preview uses an embedded copy of the complete incoming product. Repeated children keep shared definitions, and all matching replacements reuse one imported root. Accepting adds no extra occurrence. After **Apply**, the imported definition appears among the local choices for reuse. Existing native projects need no migration.

* A native replacement retains its editable features, local datums, internal mates and expression links. The assembly and native file need matching units. Review any expression renames in the panel. For example, a second `Span` becomes `Span_2` when that name is free. Standalone views, display overrides and clearance studies stay in the source project. Imported 3D annotations attach to the selected replacement occurrence. Review any old annotations that lose their references.
* For STEP, review the units, structure, any transfer warnings and reported losses before continuing. The imported bodies retain their exact geometry and placements. STEP does not restore the originating feature history or mates. Canceling the report, canceling the file chooser or choosing an unreadable file leaves the previous choice intact.
* When a reference needs repair and the incoming definition owns geometry, **Picking geometry only** displays that geometry at the original pose. Pick the first missing reference or focus another missing field first. The temporary shape supports picking only. The solved preview replaces it when all required references resolve. For a nested assembly, choose references on its root definition. A child face alone cannot define a parent-level mate.
* **Cancel** discards the import and repairs. Undo reverses the accepted transaction, including imported parameters and definitions. The saved project does not depend on the original file. Subsequent file edits do not update the embedded replacement.

## Save and restore constrained positions

Make the parent assembly the Work Part and choose **Assembly → Arrangements**. **Save** records component poses, fixed states, suppression rules and the selected constraint settings. **Update** refreshes the selected arrangement. Each arrangement belongs to the parent definition and affects all its uses. The saved positions are local to the parent. Each occurrence applies its own rigid transform.

| Per-constraint choice | Restore behavior |
| --- | --- |
| Suppression only | Restore the enabled or suppressed state. Use the current dimensions and alignment. This is the default for a new arrangement. |
| Values and suppression | Also restore applicable distances, angles, reversal, rotation lock and direct hinge or slide inputs. |
| Use current state | Leave both suppression and values at their current settings. |

Use **Capture all values** to set the eligible rows together. Bond and Fit support suppression or current state. Check the rows individually before accepting. **Update** presents previously uncaptured constraints as **Use current state**.

Expressions are saved as formulas. A saved `2*Lift` uses the current value of `Lift`. A literal `10 mm` remains 10 mm. Current references, placement rules, drive limits, coupling rules and pattern pitch continue to apply. Restoring a driver's angle uses the current screw pitch or motion table. A repaired mate keeps the replacement face.

**Restore** previews the solved assembly. Orange indicates a difference between a recorded pose and an active component's solved pose. The panel gives the displacement and turn for each difference. Select **Require recorded positions** to reject these differences. This compares recorded components that are active in the proposed assembly. Newly added and suppressed components have no comparison.

For example, save a support at +3 mm with **Values and suppression**, then edit its distance to −7 mm. Restoring the arrangement returns the support to +3 mm. Clear **Restore saved mate values** to keep the live −7 mm setting while restoring suppression. The preview reports a 10 mm difference. This option also helps when a drive has been removed or the constraint type has changed. A conflicting solve leaves the current assembly intact. Cancel discards the preview and undo reverses an accepted change.

Native projects can store an optional `settings` object per saved constraint. Existing rows without it retain suppression-only behavior. Uncaptured constraints have no row. A project with shared parent occurrences has one set of arrangements on that parent. Use **Make Unique** if one occurrence needs independent positioning. STEP exports the solved placements. Save a native copy to retain the arrangements.

## Follow later machining on a promoted body

Choose **Promote Body** for a leaf occurrence. **Follow later source machining** starts enabled. The promoted part follows the current solid produced by a unique chain of operations on each original workpiece. Machining added in the promoted part remains local. **Assembly Cut** uses the same policy for new promotions and keeps each previously promoted target's own setting.

If two branches could provide the body, several captured solids merge, a solid splits or the body disappears, the edit is rejected. Undo or revise the source operation. Clear the option when creating the promotion if the promoted part needs a particular point in the source history. This keeps the original feature as its input and still follows edits to that feature.

The optional native field `promotion.follow_outputs` stores original solid feature IDs. Rebuild resolves their current outputs before running local operations. The promoted IDs remain stable. A project without the field keeps its existing feature-level behavior. To switch an existing occurrence, review its local edits, remove assembly cuts where necessary, restore the component and promote it again.

## Evidence

The offline checks use FreeCAD 26.3.0 build 20261203, OCCT 8.0.2, Python 3.13.18 and PySide6 6.11.3. The installed NX 2406.1700 public managed API reference in `NXBIN/managed/NXOpen.xml` describes `Positioning.Network.SetMovingGroup`, `NonMovingGroupGrounded`, `Features.PromotionBuilder.Associative`, `Body` and `LinkedMirrorPartBuilder.SetRefSetNames`. These describe capabilities. The controls and conservative failure handling above are local implementation choices.

```powershell
.\run.cmd test tests.accept_moves.test_reuse tests.accept_moves.test_assembly tests.accept_moves.test_pivot tests.accept_moves.test_copy_sets tests.accept_moves.test_promoted tests.test_dynamic_csys tests.integration.test_grip_values tests.accept_assembly.test_interactive
.\run.cmd test tests.mirror_options.test_hands tests.mirror_options.test_panel tests.test_assembly_ui tests.integration.test_operations tests.mate_options.test_group tests.assembly_review.test_panel tests.assembly_review.test_review tests.loops.test_loops
.\run.cmd test tests.integration.test_guide tests.integration.test_continuous tests.integration.test_structure tests.display.test_display tests.packaging.test_insert tests.packaging.test_package tests.restructure.test_transfer tests.component_arrays.test_layouts
```

All three targeted runs passed with 30, 37 and 52 tests respectively. The examples exercise a real mouse drag and typed quarter turn, a bonded follower displaced by 4 mm, a shoe with 64 mm³ and 480 mm³ bodies, and a source bore that changes the promoted volume from 480 to 480 − 8π mm³. Reopening and inserting the native project retains the source and local bores separately. The selective cut example also reads STEP back with the pinned translator. A live NX session and external STEP validation were **not run** for these checks.

### Path and radial motion checks

The [Siemens assembly walkthrough](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/) illustrates dragging a component to review its available motion. The installed NX 2406.1700 reference describes `Positioning.Network.DragByTransform` and the `GeometricUtilities.ModlMotion` properties `RadialAxis`, `RadialMeasurePoint` and `RadialDistance`. The sampled inspection, stop policy and limits are specific to this project.

```powershell
.\run.cmd test tests.accept_moves.test_travel tests.accept_moves.test_path_ui tests.accept_moves.test_pivot tests.accept_assembly.test_interactive tests.assembly_review.test_panel tests.assembly_review.test_review tests.mate_options.test_group tests.mate_options.test_step_refs
.\run.cmd test tests.test_dynamic_csys tests.integration.test_grip_values tests.test_assembly_ui tests.integration.test_mates tests.integration.test_continuous tests.loops.test_loops tests.integration.test_guide tests.accept_assembly.test_mates
.\run.cmd test tests.accept_moves.profile_travel
```

The two regression runs passed 34 and 53 tests. The new cases include a 48 mm mouse drag, a three-grip detour, a 0.04 mm hidden obstacle, a blocker beside a second shared occurrence and a bonded arm with coincident start and end positions after a full turn. A locally reimported STEP shaft stopped at X = 26 mm for a 2 mm clearance and its housing's rim drove a radial move.

Both optional timing checks passed. Five-run median elapsed times on this machine were 35.7 ms for the projected slide using three poses and four exact pair checks, and 179.9 ms for the bonded arm using 19 poses and 30 checks. These measurements include the requested endpoint solve and inspection. Viewport rendering and file I/O are excluded. Larger and more complex products can take substantially longer.

### Replacement checks

The installed NX 2406.1700 public managed API reference describes `Assemblies.ReplaceComponentBuilder.MaintainRelationships`, `ReplaceAllOccurrences` and `SetComponentReferenceSetType`. The per-constraint choices, placement guard and approval of dependent changes are local controls. The scope here is matching siblings and their shared parent uses.

```powershell
.\run.cmd test tests.accept_moves.test_replace tests.restructure.test_replace tests.integration.test_mates tests.accept_assembly.test_product tests.mirror_options.test_hands tests.component_arrays.test_reference tests.mate_options.test_step_refs tests.motion.test_motion
.\run.cmd test tests.accept_moves.test_copy_sets tests.accept_moves.test_path_ui tests.accept_moves.test_travel tests.accept_moves.test_pivot tests.mate_options.test_group tests.integration.test_continuous tests.test_assembly_ui tests.accept_assembly.test_interactive
```

The runs passed 51 and 33 tests. Ten replacement cases exercise the 6 mm follower shift, a pure 90° turn, duplicate datum names, pattern seed recovery, retained and released mates, the gear–rack–cable drive chain, nested display assignments and a viewport click on a reimported STEP rim. That last case places the bore at (−38, 2) mm by installing a local (4, 2) mm bore on a component at X = −42 mm. The checks include stale preview rejection, cancellation, undo, redo and native reopen. Live NX and external STEP verification were **not run** for this packet.

### External replacement checks

```powershell
.\run.cmd test tests.accept_moves.test_external tests.accept_moves.test_replace tests.restructure.test_replace tests.integration.test_part_workflow tests.packaging.test_insert tests.parts.test_library tests.component_arrays.test_reference tests.mirror_options.test_hands
.\run.cmd test tests.accept_assembly.test_product tests.accept_moves.test_copy_sets tests.accept_moves.test_promoted tests.integration.test_mates tests.mate_options.test_step_refs tests.integration.test_continuous tests.display.test_display tests.packaging.test_package
```

The runs passed 59 and 37 tests. Five file cases use temporary synthetic files and the actual Qt task panel. The platform file chooser supplies a test path, and the tests accept and cancel the real STEP report. Cases include a malformed native project, an empty project, incompatible native units, a stale preview, a retained Work Part with unsaved changes and a mouse click on a staged STEP cylinder. A second run of the copy-set and both replacement suites at `QT_SCALE_FACTOR=1.5` passed 18 tests.

Two 13 × 6 mm supports share one imported definition with two occurrences of one pin. Changing the native height to 9 mm moves all four pins to Z = 11 mm. STEP readback checks a single shared pin definition, exact material volumes and all four pin locations. The inch STEP variant checks Z = 8 mm after conversion. These are local round trips with the pinned translator. External verification was **not run**.

### Arrangement checks

The installed NX 2406.1700 managed API describes `Positioning.ComponentConstraint.SetSpecificInArrangement` and `SetSuppressedInArrangement`. Formula capture, movement comparison and strict restoration are local options. This workflow shares a parent definition's saved arrangements across its occurrences.

```powershell
.\run.cmd test tests.accept_moves.test_arrangement_values tests.configuration.test_configuration tests.accept_assembly.test_variants tests.accept_moves.test_replace tests.motion.test_motion tests.motion.test_screw tests.motion.test_motion_ui tests.integration.test_mates
.\run.cmd test tests.restructure.test_transfer tests.restructure.test_removal tests.restructure.test_replace tests.component_arrays.test_layouts tests.packaging.test_insert tests.packaging.test_package tests.integration.test_continuous tests.mirror_options.test_panel
```

The runs passed 52 and 38 tests. Eight focused cases cover legacy restoration, selective settings, expression collisions, current reference geometry, direct drivers, stale values, undo, native reopen and Qt interaction. The screw case uses an unwrapped 810° input and a two-start thread. Increasing the pitch from 2 mm to 4 mm changes travel from 9 mm to 18 mm. A 12 mm limit blocks restoration. The shared subassembly case verifies STEP readback at (10, 10, 30) mm and (40, 4, 11) mm, with local Z pointing along world −Y and +Z respectively. A live NX comparison was **not run**.

## Related work

For a constrained move, inspect [remaining degrees of freedom](MATE-OPTIONS.md) before changing the pose. To change the owning parent, follow [assembly restructuring](RESTRUCTURE.md). For geometry inside a part use [Move Object](MOVE-OBJECT.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
