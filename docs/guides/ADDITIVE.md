# Additive build preparation

Use **Modeling → Print CSYS**, **Build Tray** and **Build Supports** while the current assembly remains displayed. These commands prepare and inspect 3D geometry. They do not slice a job, communicate with a printer, generate machine instructions or certify printability.

## Try a supported plate

1. Create a 30 × 20 × 5 mm block. Start **Print CSYS** and choose **Bed face**. Pick the bottom planar face. The positive Z arrow points up from the bed. Accept the feature.
2. Open **Build Tray**. Choose the print frame, use a 50 × 40 × 20 mm tray and a 0.2 mm layer height. Enter `Raise = 4 mm` in the Lift dimension. The placed height is 9 mm, or 45 layers. Accept.
3. Open **Build Supports**. Check the Bottom region in the list or select it in the view. Choose Round, 2 mm diameter, 10 mm pitch and 0.5 mm contact gap. Six posts fill 21π mm³. Click a support in the view to remove its entire region from the selection.
4. Choose **Block** to see a continuous support under the same trimmed face. **Cancel** discards the pending change. **Apply** keeps the command open for further changes. **OK** commits and closes.
5. Reopen either tray command to edit the saved settings. **Clear supports** keeps the tray. **Remove saved tray and all its supports** removes the entire setup on acceptance. Both actions support undo.

## Orientation

| Print CSYS method | Behavior |
| --- | --- |
| User defined | Start with an existing frame. Reverse Z or spin about local Z. |
| Bed face | Select an outward planar contact. The source must fit entirely above that plane before reversal. |
| Minimum height | Rank the six principal directions and distinct inward planar normals by bounding height. Break ties by projected overhang. |
| Minimum overhang | Rank the same candidates by projected overhang. Break ties by height. |

The search allows up to 64 distinct directions. Its score sums projected areas of planar faces whose outward normals are within the entered angle of straight down. Faces lying on the bed are excluded. Projections can overlap, and curved faces are outside the score. The score is a geometric estimate over a finite candidate set. It does not estimate process stability or required support volume.

Body-derived frames use the center of the oriented bounding box footprint at its lowest Z. The frame and its origin, axes and planes are reusable in later modeling operations. Edit the frame in the Part Navigator. A new tray prefers the latest local Print CSYS. The tray takes its **orientation** from that frame, then centers the bounding footprint on the bed, applies X and Y offsets, and lifts the lowest point by the requested distance. Positive tray rotation turns the group about positive build Z.

## Tray scope and checks

- There is one optional saved setup per work definition. It may contain one solid output or the work part and its active children. A group retains solved relative placements, including nested and repeated occurrences. Hidden solid outputs participate, construction geometry and suppressed occurrences are excluded. Display proxies and exploded offsets do not affect calculations.
- A blue outline shows the build envelope in work coordinates. Orange supports and selected solids are exact OCCT geometry. The setup preview leaves design poses intact. Outside the command the usual display returns. Ordinary STEP exchange uses the original product hierarchy and excludes the tray and supports. Native save retains the editable recipe.
- The panel checks tray height, boundary margins, positive layer thickness, solid overlap, post size, spacing, contact gap and intersections with geometry or other supports. Layer count rounds the placed height up to whole layers.
- Select candidates fills the checklist once. Its entries are occurrence path, source feature and geometric face support. The support geometry regenerates from these marked faces. A missing source, a face turned away from the bed or a collision makes the saved setup stale. Model Check reports the issue. No obsolete supports are applied. Reopen the tray, clear or reselect the affected faces and accept a valid placement.
- Supports extend vertically from the bed toward uniquely identified trimmed planar faces. Gap is measured vertically. Solid blocks preserve openings. The centered square grid keeps only complete round or square footprints inside the projection. Narrow regions may require smaller posts. Clearance must be smaller than the minimum selected face height. Excluded curved and ambiguous faces are reported.
- A tray is limited to 128 solid outputs, 256 solids, 64 selected faces, 256 grid sites per face and 512 generated support solids. There is no automatic nesting, support routing around obstacles, process simulation or general curved-face analysis.

## Evidence and reference scope

Run `.\run.cmd test tests.additive.test_build tests.additive.test_ui`. The cases exercise directional scoring, typed dimensions, support mass properties, tilted and perforated contacts, selection and removal, stale references, rigid assembly placement, invalid inputs, cancellation, undo, native reopen and STEP readback. Oblique trimmed volumes are compared to analytic expectations within one part per million. Independent NX execution for these examples was not run.

The installed NX 2406 Modeling metadata was inspected read-only to confirm the Print CSYS command and orientation choices. Siemens describes [placing parts using saved print orientations](https://blogs.sw.siemens.com/nx-manufacturing/whats-new-in-nx-for-manufacturing-software-june-2019/), [keeping assembly members together during tray movement](https://blogs.sw.siemens.com/nx-manufacturing/whats-new-in-nx-for-manufacturing-june-2023/) and [build preparation and support generation](https://www.siemens.com/en-us/products/nx-manufacturing/additive-manufacturing/am-build-preparation/). The geometric calculations and controls here are local implementations of the subset above.

## Related work

Define the build direction with [a coordinate system](DATUM-SETTINGS.md) before arranging the tray. Keep the source design in FCStd and review the [exchange options](../EXCHANGE.md) before handing off a mesh.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
