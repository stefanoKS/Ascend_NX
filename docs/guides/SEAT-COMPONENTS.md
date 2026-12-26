# Give a STEP assembly editable pin constraints

[Open STEP Guide](../../examples/Open%20STEP%20Guide.cmd) loads an assembly with two pins, a plate and a pair of stops. The STEP file provides solid shapes, product structure and positions. The following steps create new assembly constraints from the geometry. Keep the top assembly as the Work Part during seating.

## Constrain both pins

1. Single-click **Plate-1** in the assembly tree. Choose **Assembly → Seat Components** or press **Ctrl+K** and type **Seat pins**. Verify **Part with bores**. If you are using a housing modeled directly in the Work Part, choose **Work Part** there.
2. Select **Fix the reference at its current position** for this example. Keep **Find shoulder contacts** and **Follow direct edits to the faces** enabled. Leave **Lock rotation** clear so each pin can still spin.
3. Choose **Select unique matches**. Review each entry in the list, its axis error, diameter gap and seating contact. Both pins should be selected. **Clear** resets the checks. If several matches are possible, inspect and choose the intended pair yourself.
4. Check for four new constraints and click **Add constraints**. Each pin gets a Coaxial constraint and a Touch constraint for its shoulder. **Cancel** leaves the assembly unchanged. **Undo** after acceptance removes the whole seating transaction, including the optional fixation.
5. Select a pin and inspect **Related Constraints** or **Degrees of Freedom**. With rotation unlocked a seated pin has one degree of freedom. Enabling the lock also removes that spin.

![Review both unique shaft and bore pairs in the STEP Guide](../evidence/seat-components.png)

## Move the plate features and check the result

Double-click **Plate-1** in the assembly navigator. Keep the other components displayed. For the next steps use the cylindrical faces of the plate, not the pin shafts. Where a shaft covers the bore, use the feature panel's selection list. Check the moving and fixed details before applying a dimension.

| Step | Action | Expected result in mm |
| --- | --- | --- |
| 1 | Use [Hole spacing](DRIVING.md) with the left bore moving and right bore fixed. Enter `Pitch = 75 mm`. | Pin centres move from X = −35 and 35 to −40 and 35. |
| 2 | Choose **Diameter dimension** and **Pick additional details**. Give both bores `Clearance = 10.2 mm`. | Both pins keep their centres. The diameter gap becomes 0.2. |
| 3 | Use **Move Face** on the top of the plate. Enter an outward offset of 2 mm. | The shoulder seats rise from Z = 10 to 12. |
| 4 | Return to the assembly Work Part. Use **Move Component** to raise the independent stop subassembly by 2 mm in absolute Z. | Both stops move together. These stops have no inferred mates. |
| 5 | Save an FCStd project, reopen it and return to **Plate-1**. Set **Pitch** to 78 mm in **Expressions**. | The left pin now sits at X = −43. The right pin stays at 35. Both remain at Z = 12. |

Try a pitch of 4 mm. The two bores would intersect. Discard the invalid edit and keep the previous result. Export STEP to exchange the revised geometry. Reopen the FCStd project to retain the edit history, expressions and new mates.

## What the search accepts

The search operates on one assembly level at a time. It matches complete cylindrical outside walls on movable direct children with complete bores in the selected part. Enter a subassembly as Work Part to search within it. A good candidate already engages the bore. Use [Move Component](MATE-OPTIONS.md#move-and-copy) to bring distant shafts into position first.

- The defaults allow 0.1 mm position error, 1° tilt and 0.2 mm maximum **diametral** gap. A shaft larger than the bore is excluded. The axis is checked at both ends of the engaged span.
- The shoulder must meet an opposing plane and leave positive engagement. Without a suitable seat the result can be coaxial only. Clear **Find shoulder contacts** to deliberately leave axial travel available.
- Selecting a shaft twice or assigning two shafts to the same bore is invalid. The preview checks contact area and solid overlap on the proposed pairs and between selected shafts. Run an assembly interference check to assess other components and later changes.
- **Follow direct edits to the faces** applies only to the new constraints. It follows an unambiguous chain of supported [direct edits](DRIVING.md#what-follows-an-edit) to a unique resulting face or axis. Keep this option off to retain the original feature reference. Old projects require no new fields. If a branch, a split or a missing face makes the choice unclear, review the affected reference before continuing.

## Evidence

Run `.\run.cmd test tests.mate_options.test_seating tests.mate_options.test_seat_evidence` for the Windows panel, contact geometry, ambiguous choices, engagement, freedom, undo, save and reopen, direct edits and consistency of the published external evidence.

The [two-stage transfer results](../evidence/nx2406-seat.json) start from six files exported by NX 2406. Each source hash matches its [first measured return](../evidence/nx2406-output.json). The original shoulder contact area was 39π mm² per pin. After the edits, the plate volume was 84,438.8922 mm³. Each edited assembly was imported into NX and exported again. The [exchange procedure](../EXCHANGE.md#edit-and-return-an-imported-assembly) explains how to reproduce the external check.

## Related work

Use the [workspace launcher](../../examples/Open%20STEP%20Guide.cmd) for this example. The earlier offline ZIP lacks that launcher. Compare [direct dimension edits](DRIVING.md) against the [recorded transfers](../VALIDATION.md#independent-step-checks). Save the newly created mate definitions in FCStd.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
