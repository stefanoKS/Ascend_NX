# Composite layups in Modeling

**Laminate** creates an ordered stack on a planar or cylindrical face of a solid or sheet. **Ply Schedule** lets you inspect the expanded stack in the modeling viewport. Each ply is an exact solid with a constant nominal gauge. The material field is a label. These controls do not predict strength, weight, resin flow, cure behavior, fiber shear, wrinkling or manufacturability.

## Build and inspect a sleeve

1. Create a cylinder 16 mm in diameter and 20 mm high. Pick its outside wall and choose **Modeling → Laminate**. The tool is an input to the feature. Choose **Keep tool as output** if it should also remain an output body.
2. The starting stack is four 0.25 mm plies at 0°, +45°, −45° and 90°. Change material labels and gauges as needed. Select a row to expose that layer and inspect its fiber guides. Turn off **Reveal selected ply** to inspect the complete stack and outer guides.
3. Accept this example without changing the gauges. The mandrel radius is 8 mm and the finished outer radius is 9 mm. The four solids occupy 340π mm³ together. Select **Ply Schedule** to inspect the stack in order from tool side to free side.
4. Choose **Edit layup**. Enable **Limit circumferential coverage** and set **Coverage** to 120°. This produces a shell sector with one third of the original volume. Cancel to keep the complete sleeve.
5. To try a symmetric stack, enable **Append reversed stack**. The schedule expands to eight rows and the total gauge becomes 2 mm. Undo restores the earlier stack.

## Boundaries and direction

- On a plane the selected tool face defines the region, including its holes. **Clip to sketch** intersects this face with a closed coplanar profile. Use one outer loop and optional interior holes. A clipped ply must be connected.
- On a cylinder the tool must have constant axial limits and no cutouts. Use the entire span or specify an angular start and sweep relative to the first parameter edge. A full cylinder allows crossing the seam. A partial cylinder constrains the sector to the available range.
- The face normal establishes the layup side. A bore builds inward and an exterior cylinder builds outward. Reverse the side of a sheet when needed. The program rejects layers that intersect a solid tool or reach the cylinder axis.
- A planar rosette projects the reference axis into the tool plane. The automatic choice uses the part's X direction, falling back to Y near an X normal. A cylindrical rosette starts along the tube axis. Rosette spin rotates the angular reference. Positive angles turn toward the cross product of the layup normal and that reference.
- The direction model follows straight lines in developed surface coordinates. The viewer clips guides to planar boundaries. On cylinders the guides are axial lines, circumferential arcs or constant-pitch helices on the exposed ply surface. They are display geometry. The reported tangent is evaluated at mid-sector on cylinders. The schedule reports mid-surface area. Cylindrical width is the arc length at that ply's mean radius.
- **End trim** shortens the ply at both ends along the unspun reference direction. Each subsequent layer needs continuous backing. Trims can increase away from the tool and cannot decrease. Arbitrary ply bridging, scarf joints, doubly curved tools and cloth deformation are outside this model.

## Stack controls

Use **Duplicate**, **Up**, **Down** and **Remove** to edit the base rows. Enter a gauge or a named expression such as `Tape = 0.25 mm` through the panel or viewport callout. **Repeat stack** repeats the base sequence first. **Append reversed stack** appends the reverse of that expanded sequence. A finished stack contains one to 64 plies.

**Require balanced angles** checks total thickness at each matching pair of positive and negative angles by material and end trim. Angles are compared modulo 180° relative to the rosette. Plies at 0° and 90° pair with themselves. **Require symmetric sequence** compares mirrored rows by material, gauge, angle and coverage. **Max gauge** limits the total nominal thickness. Zero disables the limit. The checks describe the specified schedule and geometry only.

**Copy schedule** copies a tab-separated table of expanded rows with material, angle, gauge, cumulative thickness, end trim, area, extents and volume. Editing the source feature regenerates the schedule. An accepted change is undoable. Native reopen retains the layup and expressions. STEP carries separate ply solids and assembly poses. It does not reconstruct material or orientation records.

## Scope and verification

Run `.\run.cmd test tests.composites.test_layup tests.composites.test_ui`. The tests check flat boundaries with holes, trim changes, sector coverage, inward and outward thickness, analytic volumes, fiber tangents, invalid data, re-edit, cancel, undo, native reopen and two installed uses of the same sleeve after STEP readback. Independent NX execution for this example was not run.

The installed NX 2406 Composites command descriptions were inspected read-only for intent. Siemens describes [layup surfaces and boundaries](https://community.sw.siemens.com/s/article/fibersim-101-2-of-14-laminates), [ply information and orientation](https://community.sw.siemens.com/s/article/fibersim-101-4-of-14-plies) and [laminate modeling and draping](https://www.plm.automation.siemens.com/zh_cn/Images/10651_tcm78-4449.pdf). The local implementation uses geometric development of planes and cylinders. No external composites module or simulation solver is required.

## Related work

Use the [surface controls](SURFACE-OPTIONS.md) to inspect the support before building the stack. Keep ply definitions in the native project. The [STEP measurements](../VALIDATION.md#independent-step-checks) do not establish transfer of ply schedules.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
