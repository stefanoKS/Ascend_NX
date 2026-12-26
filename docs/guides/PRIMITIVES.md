# Create and edit primitive solids

Choose **Modeling** or use **Ctrl+K** to search for the command. You can pick a support in the current work part and keep the surrounding assembly visible. For a quick example, choose **Cone**, set **Method** to **Base Ø, height, half angle**, and enter `40 mm`, `20 mm` and `Taper = 25 deg` in the three callouts. You should see a truncated cone with a smaller upper rim. Press OK. Double-click the cone in the Part Navigator and press **F2** in the angle field to edit Taper.

![Editing the half angle, height and diameter in the view](../evidence/cone-setting.png)

## Construction methods

| Command | Method | Controls |
| --- | --- | --- |
| Block | Origin and lengths | Pick a corner or enter coordinates in the support frame. Enter positive length, width and height. Reverse direction changes the extrusion side. |
| Block | Two points and height | Pick the opposite corners of the rectangle and supply the height. The second pick follows the first. |
| Block | Diagonal points | Use two opposite spatial corners. Their coordinates determine all three spans along the support axes. |
| Cylinder | Axis, diameter and height | Use a center, direction and two sizes. Reverse direction moves the top to the opposite side of the base. |
| Cylinder | Arc and height | Pick an arc or a circular edge. Its center, diameter and plane define the base. Enter the height. |
| Cone | Diameters and height | Enter both end sizes and the separation. Set one diameter to zero for an apex. Use Cylinder for equal diameters. |
| Cone | Two Ø and half angle | Use a positive angle to the axis. The diameter difference determines the height. |
| Cone | Base Ø, height, half angle | The other end is calculated. A positive half angle narrows the cone toward the top. |
| Cone | Top Ø, height, half angle | Start from the upper size and determine the base. A negative angle widens the cone toward the top. |
| Cone | Two coaxial arcs | Pick two distinct circular references. Their centers must lie on the same axis. Use arcs with different diameters at distinct stations. |
| Sphere | Center and diameter | Pick or specify the center and enter the diameter. |
| Sphere | Arc | Use the center and diameter of an arc or a circular edge. |

For a standalone solid leave **New** selected. **Unite**, **Subtract** and **Intersect** apply the result to a target body. Review the body count and volume before accepting. A failed operation leaves the project unchanged.

## Associativity

**Associative inputs** keeps links to datums and geometry. A unique end rim of a cylinder or cone can follow a change of diameter or end position. Ambiguous matches after a topology change must be reselected. Turn off associativity to capture the placement and reference-derived dimensions. Edit the definition and enable it again to choose new supports. The model saves the construction method and exact geometry inputs in a native project. A STEP file carries the resulting geometry.

The methods follow the installed NX 2406 public NX Open builder types for Block, Cylinder, Cone and Sphere. See also [Siemens' modeling examples](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=100), the [Block methods](https://www.ugapi.com/doc/NXOpen/a02710.html) and [Cone methods](https://www.ugapi.com/doc/nxopen/a02745.html). Method coverage does not establish that every NX preference or selection inference is reproduced.

Run `.\run.cmd test tests.accept_modeling.test_primitives` to exercise the [geometry, editing and reopening checks](../../tests/accept_modeling/test_primitives.py).

## Related work

For a reproducible starting shape, create a 30 × 20 × 10 mm block and follow the [four-sided extraction example](EXTRACTION.md#make-a-four-sided-sheet). Its side area should increase from 1,000 to 1,120 mm² after the length changes to 36 mm.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
