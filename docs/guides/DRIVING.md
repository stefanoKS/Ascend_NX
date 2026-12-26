# Edit distances, diameters and angles on a model

The same tools work on a native solid and on the solid read from STEP. Each edit adds a feature to the current Work Part. Keep the original assembly visible. Use **Ctrl+K** to find a tool or open **Direct Edit**.

## Change hole spacing

1. Choose the part that owns the solid. In an assembly, double-click the component in the navigator to make it the Work Part. If other occurrences use this definition, review which ones will change.
2. With the **Face** filter, select the bore you want to move. Choose **Drive distance…** from the context menu or search for **Hole spacing**.
3. Choose **Pick reference face** and click the stationary bore. The arrow points along the measured separation. **Swap faces** exchanges the moving and stationary selections on one body.
4. Type `Pitch = 38 mm` on the dimension or in **Distance**. Review the change on the model before pressing **OK**. Click **Use measured value** to return to the original gap before committing. **Cancel** discards the entire preview, including the proposed expression.
5. To change the pitch later, edit this feature and press **F2** in its linked value field. Or adjust **Pitch** in **Expressions**. Saving as FCStd keeps both the driver and the edit.

![Hole spacing preview from 50 to 38 mm](../evidence/drive-pitch.png)

**Automatic** measures the perpendicular spacing between parallel walls, the centreline to a parallel plane or the shortest spacing between two parallel axes. Select a flat wall first to change the stock boundary and leave the hole in place. Select the cylinder first to move its centre while keeping the wall fixed.

**Along axis** with two bores controls the projected gap on a chosen transverse direction. The perpendicular component stays unchanged. With a wall, choose its normal. Use **Pick additional details** to move other eligible bores or bosses by the same displacement. Exclude the reference from that list.

## Resize holes together

Double-click a cylindrical wall with the **Face** filter or a circular rim with the **Edge** filter. A rim must identify exactly one cylindrical wall. You can also find **Diameter dimension** with **Ctrl+K**. Enter the finished diameter, for example `Clearance = 10.2 mm`. Click **Pick additional details** to give other complete bores that same diameter. Check the detail count, then commit.

![Two bores receiving a 13 mm diameter](../evidence/drive-bores.png)

Switch **Drive by** between **Radius** and **Diameter** to use your preferred measure. Existing linked expressions are scaled to preserve the size. Finish a new named declaration in the field where you created it before switching. A supported outside cylinder can be sized on its own. Multiple sizing is for bores. **Keep input body** preserves the original as a separate result, which can obscure a cut in the new body.

## Turn a wall

For a relative turn choose **Angular Dimension → Rotation**. Select a wall and a rotation axis, then drag the dial or type the signed change. To drive an included angle, search for **Angle from reference**, select a moving wall, a reference plane and an axis parallel to both planes. The value is the signed angle from the reference normal to the moving normal about that axis. A 95° target on a wall currently at 90° turns it by 5°. Reverse the axis to change the sign convention. The target must lie between −180° and 180° and the actual rotation must be smaller than half a turn.

![Set the angle from a reference wall to 95 degrees](../evidence/drive-angle.png)

## What follows an edit

[Seat Components](SEAT-COMPONENTS.md) can relate shafts to the walls of an imported plate. Save a native file to keep the new constraints. [Move Face](FACE-OPTIONS.md) also supports offsets and XYZ handles.

A previous regeneration failure occurred when the user changed a 38 mm spacing to 42 mm after sizing a bore. The downstream feature was still looking for its original wall. The rebuild now follows the original cylinder through each supported direct operation and checks its predicted position, radius and direction. This applies to linear, angular and radial dimensions, Move Face, Resize Hole, Pull Face and Offset Region. Only the resolved selections are saved. No conversion of existing files is required. Undo the edit or reselect the support if the new shape no longer has one unambiguous match.

These commands require planar walls or complete cylindrical faces on supported solids. Interrupted walls, general freeform reshaping, collapsing stock and overlapping holes can require a different construction. The editor reports invalid input before commit.

## Checks and references

Run `.\run.cmd test tests.face_options.test_driving tests.face_options.test_drive_ui` for geometric results and Windows Qt interactions. The checks include projected gaps, two linked spacings, radius and diameter, a rotated detail, cancellation, invalid selections, reopening and STEP. [Six independent transfers](../evidence/nx2406-seat.json) check the spacing, bore size and raised top on an imported assembly.

The workflow uses the [Siemens introduction to synchronous modeling](https://blogs.sw.siemens.com/designcenter/designcenternx-synchronous-modeling/) and the installed NX 2406 public builder documentation for moving faces, reference and measurement objects, direction and radius or diameter. These are independent implementations. No NX APIs run during modeling.

## Related work

To check the effect of a bore edit on actual components, start with [Seat Components](SEAT-COMPONENTS.md) in the STEP Guide. Compare the edited position with the [second set of measured returns](../VALIDATION.md#independent-step-checks).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
