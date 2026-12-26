# Move, copy and separate geometry

Use **Modeling → Reuse → Move Object** or **Ctrl+K** and type `copy object`. This command changes selected geometry in the Work Part. To position a component while solving assembly constraints, use [Move Component](ASSEMBLY-EDITS.md). To change a hole or an individual wall, use [Move Face](FACE-OPTIONS.md).

Use this command for geometry within one Work Part. For a component occurrence, see [Move Component](ASSEMBLY-EDITS.md). The [Indexed Plates launcher](../../examples/Open%20Index%20Set.cmd) belongs to the workspace. It is absent from the earlier offline ZIP.

## Try the indexed plates

[Open the editable example](../../examples/Open%20Index%20Set.cmd) or select **File → Indexed Plates**. The first station contains a 72 × 32 × 8 mm drilled plate, a 64 × 18 mm sheet and a quarter circle of radius 16 mm. All three share the same motion.

1. Double-click **Index set** in the Part Navigator. The original plate stays at X = 0. The copies are 90 and 180 mm along X with rotations of 35° and 70°. Use **Show center trace** to see the placement sequence.
2. Change the in-view **Count** from 2 to 3. You should see an extra plate, sheet and arc. Enable **Divide span** in **Spacing** to place the last copy at the specified distance and angle. **Repeat** uses that full step between stations.
3. Cancel to recover the two original copies. In **Expressions**, change **Station** to `100 mm` and **Twist** to `30 deg`. The last plate moves to X = 200 mm and rotates 60°. Undo returns to the original positions.
4. Save as FCStd for future edits. To send all nine objects to another CAD system, use **File → Export STEP** and select **Include model curves and sketch outlines**. Clearing it keeps the three solids and three sheets. The [AP242 example](../../examples/IndexSet.step) includes the arcs.

![Editing the distance, angle and number of stations on the model](../evidence/index-edit.png)

## Start with your own objects

Ctrl-select geometry or a feature group in the navigator, then start **Move Object**. A group expands to its current output geometry. **More objects** enables the additional selection list. Review the count before accepting. The app applies one rigid transformation per station to the selection, keeping the spacing between the objects. **Copy objects** leaves the originals visible.

Choose **Dynamic** and set **Pivot** to the selection bounding-box center, a frame origin or a datum point. Drag the center in the current view, a colored arrow along a local axis, or a rotation grip about its axis. Shift rounds drags to whole length units or 5° steps. When point snapping is enabled, Ctrl temporarily bypasses it. Click a grip to enter an exact increment. Tab moves between center fields. Return finishes the increment. **Back** removes the last motion.

Try a 90° turn around Z followed by `Travel = 1 in` on the X arrow. In a frame initially aligned to the absolute axes this moves 25.4 mm along absolute Y. An ordered move keeps its local axes after each turn. Edit the named increment with **F2** in a linked dimension field or use **Expressions**.

![Local placement of a selection in Move Object](../evidence/move-group.png)

## Motion methods

| Motion | What it does |
| --- | --- |
| Dynamic | Use XYZ and rotation fields, then add local handle movements in order. |
| Delta XYZ | Enter displacements along the axes of a selected CSYS. |
| Distance | Translate along the selected axis. |
| Angle | Turn about an axis. Positive angles follow the right-hand rule. |
| Distance and angle | Combine translation and rotation about the same axis. |
| Point to point | Apply the displacement from one selected point to another. |
| Between points | Measure the spacing of two points, add a signed allowance and travel along the selected axis. |
| Rotate by three points | Select the center and points on the starting and ending rays. The three points must be noncollinear. |
| Align axes | Match axis origins and align the directions by the shortest rotation. Use Reverse to flip the target direction. For an ambiguous half turn choose two complete coordinate systems. |
| CSYS to CSYS | Map one frame to another, then apply the destination-local offsets and rotations. |
| Radial distance | Move away from an axis along the radius through the chosen pivot. Choose a pivot off the axis. |
| Along curve | Enter two distinct arc-length fractions from 0 to 1 on a separate connected guide. Choose **Follow tangent** to apply the shortest rotation from the start tangent to each station tangent. Use **Roll** for rotation about the arrival tangent. Multiple copies divide the span. |

**Keep placement references** lets an edit to a plane, axis or expression update the placement. Clear it to capture the evaluated transforms at commit. The saved method reads **Fixed**. Geometry still follows changes to the source shapes. Choose another method to replace the captured placement.

Copies share a single feature result. Limits are 1,000 selected objects, 1,000 copies and 5,000 placed objects. The center trace is a preview aid. These controls currently omit moving feature parents, creating permanent trace geometry and assigning a new layer during the move. Along-curve orientation uses the two tangents and the roll value, with no intermediate frame integration. A disconnected guide or ambiguous rotation stops the preview.

## Edit one member of a multi-body result

Select the compound and use **Ctrl+K → Separate Bodies**. Check the object list and optional group name before accepting. The command takes independent geometry snapshots. Clearing **Keep original** removes the source output from the displayed results while retaining its history. Later upstream edits do not change the separated copies. A connected shell or wire stays together.

In the group, select one body, press **F2** to rename it and use **Move Face** to edit just that body. Undo the face edit, rename and separation to recover the original result. This also works on supported multi-solid STEP imports. For a STEP assembly with separate component occurrences, keep the product tree and change the Work Part instead.

![Splitting a compound into editable results](../evidence/separate.png)

## Evidence and references

Run `.\run.cmd test tests.detailing.test_move_object tests.detailing.test_move_ui tests.detailing.test_separate tests.accept_exchange.test_machine` for the local geometry, input, save and STEP checks. The [six measured NX trials](../evidence/nx2406-moves.json) include both curve settings. See [the independent procedure](../EXCHANGE.md#mixed-object-copies).

The motion and result choices draw on the public [NX MoveObjectBuilder reference](https://www.ugapi.com/doc/nxopen/a02943.html), the installed NX 2406 public NXOpen documentation for ModlMotion and MoveObjectBuilder, and [Siemens' engineering design guide](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=83). Ascend NX evaluates placements locally using its own frames and Open CASCADE shapes.
