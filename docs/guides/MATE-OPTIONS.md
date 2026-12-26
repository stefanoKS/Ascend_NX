# Placing and adjusting components

These workflows cover A010, A011, A014, A015, A018, A021, A023, A025, A026, A100 and A102. They extend the existing Assembly commands. The [Siemens overview of assembly constraints](https://blogs.sw.siemens.com/designcenter/designcenter-nx-tips-tricks-assembly-constraints/) describes reviewing related components, diagnosing conflicts and orienting planar or cylindrical references. Here the user picks each reference and confirms a solved preview.

## Use the compact selection rows

**Align** opens two rows for a moving reference and a stationary reference. The yellow row is active. The check and count identify a completed pick. Use the three dots for type, subtype, scope, priority and candidate search. Use the target to return to the graphics area. **Prefer Center/Axis Over Object** selects eligible centers or axes. Check **Reverse Direction** before accepting. Expand the panel for applicable advanced controls. Some edits reopen in the general constraint form.

Select two planes to align them, two axes for coaxial alignment, or two points for coincidence. **Align/Lock** excludes point pairs. **Auto Align** accepts a drag between compatible references or two separate picks. Inspect the inferred relation before applying. **Cylindrical Joint** takes two vectors and two on-axis centers and supports separate limits and drives for distance and angle. See [the window examples](../usability/U8.html), [joint procedure](../usability/CYLINDRICAL-JOINT.md) and [comparison limits](../usability/ASSEMBLY-OPTIONS.md).

To find a saved constraint, select an occurrence in **Assembly Navigator** and use **Show Constraints of Component**. Selecting a relation in **Constraint Navigator** marks its participants. **Show All Constraints** returns to the Work Part list. The Work Part also has a **Constraints** folder. This is separate from sketch relations.

## Constrain imported and native parts

For one or more pins already in their bores, select the plate and choose [Seat Components](SEAT-COMPONENTS.md). You can review coaxial and shoulder constraints together and choose whether they follow subsequent plate edits. Try the [STEP assembly](../../examples/Open%20STEP%20Guide.cmd).

Make the parent assembly the Work Part. Pick the moving occurrence and a sibling or the Work Part as the reference. For a nested component, make its immediate parent the Work Part. The display stays on the assembly.

* Use **Parallel**, **Perpendicular** or **Angle** on plane normals, cylinder or cone axes, straight edges or circular rims. **Reverse reference direction** changes the orientation of the reference. Parallel leaves position free.
* **Coaxial** can use a circular rim to find the unique adjacent wall axis. **Concentric** uses the center at the selected rim. **Fit Constraint** requires matching cylindrical or conical wall geometry. A rim can identify the wall. Radius and angle tolerances still apply. **Match installed diameter** needs a compatible deformable definition.
* For **Distance**, **Touch**, planar **Align** and **Planar**, pick two planar references. **Use current offset and direction** reads the committed pose, chooses the closer normal direction and measures the signed projected separation. Nonparallel planes will rotate to satisfy the constraint. Check the result before confirming.
* **Angle** defaults to the included angle from 0° to 180°. For a turn through 180°, enable **Signed angle about an axis** and choose **Reference axis** on the reference component or Work Part. The two directions are projected perpendicular to that axis. Positive rotation follows the right-hand rule. A projection of zero length is invalid. This mode cannot also lock rotation. **Use current angle** takes the current included angle or the principal signed angle. A signed input can include further turns, which resolve to the same final orientation.

**Find Assembly Relations** keeps the existing Fit, Coaxial, Touch and Align defaults. Enable Parallel, Perpendicular or Distance as needed. These additional suggestions use actual finite face separation and orientation error against **Linear limit** and **Angle limit**. Distance is restricted to planes and retains the signed projected offset. Check the reported gap, orientation error and part references before choosing a pair. **Settings only** saves the options for this Work Part. Adding a pair rechecks it and rejects a stale or duplicate choice.

## Find a constraint and its drivers

Open **Assembly → Related Constraints** with a selected component. From **Degrees of Freedom**, select a row and choose **Review constraints**. For a nested occurrence, **Make parent Work Part and review** keeps the assembly on display and changes the edit target to that specific parent. Read the shared occurrences listed at the top before editing. Reopen a report after the model changes.

Choose **For** to change components. Select a row to highlight its moving and reference geometry. Use the **Relations** filter to trace a placement.

| Filter | Included relations |
| --- | --- |
| Direct | Every constraint touching this component, including suppressed and inactive ones. |
| Drivers | Active constraints that position the component, followed upstream through references, drives, patterns and associative mirrors. |
| Dependents | Active constraints downstream of the chosen component, including motion couplings. |
| Connected | Both directions through active dependencies. Independent components attached only to the same Work Part stay separate. |

**Status** filters the committed relationships. **Suppressed** marks a switched-off mate. **Inactive** identifies an unavailable component. **Redundant** marks a relation that added no independent condition at the solved pose in the current solver order. **Driven** includes input joints and followers. Use **Changed** to find pending edits within the current selection. Row labels follow the preview. Duplicate display names can identify distinct constraints. Check the paired references and hover over a row to see the two component names.

For a coupled joint, read its solved value and limits, then choose **Show drive input** to go to the controlling joint. Type a new **Drive input**. A hinge's axial offset and a slide's clocking angle remain independent of that input. The preview solves linked gears, racks, cables or screw drives together.

## Edit and diagnose

In **Related Constraints**, enter a signed **Offset** or **Angle**, including an expression with units. Set **State** to **Active**, **Suppressed** or **Delete**. Continue through other rows before confirming. A dot marks each pending change. Conflicting rows are highlighted when the solver identifies them. The last committed placement remains visible while the preview is invalid. For example, if two distance constraints both specify 3 mm, changing one to 7 mm can fail. Change the second to 7 mm in the same preview, then apply both in one undo step.

**Revert row** and **Revert all changes** discard pending edits. Removing a saved relation requires approval to update affected arrangements. Removing or suppressing a source can require explicit permission to disconnect named followers. Check both lists before confirming. **Apply** commits the entire batch and keeps the panel open. **OK** accepts and closes. **Cancel** discards the uncommitted batch.

With no pending edits, select the displayed offset or angle in the view or choose **Edit** to open the complete task. **Reuse** can duplicate the placement on another occurrence of the same part and assign a different reference axis for a signed angle.

With **Edit values in view** enabled, type a value with units or a parameter expression. Drag a linear or rotary handle for numeric values. If both values are available, **Drag** selects the handle. A linked expression has no drag handle. Typing a new value or explicitly measuring the current placement replaces the expression in the preview. Cancel discards the preview.

The solver names redundant relations and reports conflicting relations while retaining the committed pose. For an ordinary local group of up to eight relations, it tries individual omissions to narrow the conflict. Larger sets and closed loops can report a broader group. This is a diagnostic aid, with no guarantee of a unique or minimum conflict set. Where available, **Resolve** offers an explicit choice of one existing conflicting relation on the moving component to suppress. Changing the selected references clears the choice. Confirm only after the solution and affected relation have been checked. A single Undo reverses the new or edited constraint and suppression together.

## Read the remaining motion

**Show motion directions** draws blue double arrows for slides and magenta arcs for rotations. A blue ring and dot indicate a slide almost parallel to the viewing direction. Read the Work Part direction vectors and turn centers in the panel. An axial advance, when present, is measured in mm per radian. A support path connects the selected component to fixed geometry through active constraints and placement rules. A pin can have a support path and still slide and turn.

These directions describe instantaneous motion at the solved pose. For a directed placement, upstream frames stay at their current solutions. A closed group uses the projection of the joint solution's tangent onto the selected body. Near a singularity the numerical rank can change. A displayed direction alone cannot establish available travel, contact or collision clearance. Use the [Move Component travel checks](ASSEMBLY-EDITS.md) for sampled movement.

## Move and copy

See [Moving, copying and machining components](ASSEMBLY-EDITS.md) for rotation grips around a selected point, the **Hold other components** check and copying reference sets.

Use **Move Component** and select any additional siblings. **Include rigid partners** expands both ways through active Bond, Rigid and rotation-locked Hinge or Concentric constraints. The task names the added partners. **Follow free directions** projects a drag or numeric goal onto the group's remaining motion and reports limiting constraints. A fully blocked move is rejected. Fixed or driven placements may require editing their driver. The existing contact checks evaluate the resulting position.

**Copy components** creates independently placed occurrences of the same definitions. External mates and fixed placements stay on the originals. Choose a mode under **Copies**.

| Mode | Result |
| --- | --- |
| Free | One freely placeable occurrence per selected member. |
| Internal mates | New relation IDs connect only the copied members. A copied pattern seed includes its pattern and exclusions. Include the carrier for a reference pattern, and include internal driving joints together. Parent-owned curve guides and custom pattern axes can prevent this copy. |
| Bond as group | Each additional copy maintains its relative transform to the copied lead. Select at least two components. |

The solver checks the active copies against the requested transform before commit. Copying produces rigid occurrences. Verify clearances separately.

## Persistence and checks

The native mate record can store an optional `about` reference for a signed angle. Existing angles retain included-angle semantics. A directly picked edge can carry a local `Line direction` or `Rim axis` geometry key under its feature. The resolver compares line endpoints or circle center, axis and radius, and requires one matching edge. Split, duplicated or changed edges can require a fresh selection. Prefer a datum or named wall for geometry that will change size. STEP carries the solved exact geometry and shared products. Keep the native file for constraints and expressions.

Use the [pinned runtime](../../runtime/README.md) with FreeCAD 26.3.0 build 20261203, Python 3.13.18, OCCT 8.0.2 and PySide6 6.11.3.

```powershell
.\run.cmd test tests.mate_options.test_values tests.mate_options.test_step_refs tests.mate_options.test_group tests.deformable.test_fit tests.deformable.test_panel tests.integration.test_mates tests.test_assembly_ui tests.assembly_review.test_panel
.\run.cmd test tests.integration.test_guide tests.loops.test_loops tests.loops.test_example tests.restructure.test_removal tests.restructure.test_transfer tests.restructure.test_replace tests.configuration.test_configuration tests.component_arrays.test_reference
```

Both runs passed, with 37 and 55 checks respectively, including 16 focused checks. The imported STEP fixture retained a 2 mm gap after measuring the opposing faces. A 0.05 mm gap produced suggestions at a 0.1 mm limit and none at 0.02 mm. Signed-angle checks crossed 179° to 181°, reopened a 470° expression and edited it to −112°. The bonded pair kept a 15 mm separation during constrained movement. After native reopen and STEP reimport, four occurrences shared one solid definition. A live NX session and an independent external STEP reader were **not run** for this packet.

### Related Constraints verification

The installed NX 2406.1700 public NXOpen XML reference describes `Component.GetConstraints`, `Component.GetDegreesOfFreedom`, `DegreesOfFreedom.BasePoint1`, `RotationDirection1`, `TranslationDirection1`, `ComponentConstraint.GetDirectionToFixed` and `Constraint.GetConstraintStatus`. These informed the local review workflow. Its direction basis, path traversal and solver labels are specific to Ascend NX. No NX binaries or solver output are required.

The review uses NumPy 2.5.3 from the pinned runtime. The solution caches axis information and redundant relation IDs in memory. Existing native constraints retain their format. Reopen a native project to recompute the directions. STEP preserves the placed geometry.

```powershell
.\run.cmd test tests.mate_options.test_review tests.mate_options.test_review_ui tests.mate_options.test_values tests.mate_options.test_group tests.mate_options.test_step_refs tests.accept_assembly.test_interactive tests.integration.test_mates tests.test_assembly_ui
.\run.cmd test tests.loops.test_loops tests.loops.test_example tests.accept_moves.test_arrangement_values tests.accept_moves.test_replace tests.motion.test_motion tests.motion.test_screw tests.integration.test_continuous tests.accept_assembly.test_mates
```

The two runs passed 42 and 49 checks. Additional Qt checks at 150% scale passed all eight cases in `tests.mate_options.test_review_ui` and `tests.accept_assembly.test_interactive`. An imported pin's turn axis passed through the bore at X = 4 mm and Y = 2 mm. Rendered arrows were checked from end-on and oblique views. The four-bar coupler's free direction matched the analytical tangent at 40°. The shared parent test moved two pins to Z = 5 mm and Z = 25 mm in preview, checked the colors of the selected parent, pin and adjacent components, then canceled without changing either placement. A separate driver test changed three dimensions on two joints, checked the driven return travel, undid and redid the batch and reopened its native copy. Live NX comparison was **not run**.

## Related work

On the imported [STEP Guide](SEAT-COMPONENTS.md), verify the two new constraints per pin and check the remaining spin. Use the [linear stage](LINEAR-STAGE.md) for a driven travel limit and rollback example.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
