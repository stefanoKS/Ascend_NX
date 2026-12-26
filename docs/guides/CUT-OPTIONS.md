# Pocket, Slot Cut, Boss and Groove

These Modeling commands edit one solid in the Work Part. Find them by name in search, or select an earlier feature in the Part Navigator and choose **Edit**. The preview reports the net change in volume. The model stores an exact solid and the references and expressions used to rebuild it.

## Locate a pocket, slot or boss · M151

1. Select a planar face or choose the **Target** and **Plane** in the command. The plane's positive normal points out of the material. A datum plane establishes the orientation. The feature starts on the first matching planar support seen from that side. A selected target face must contain the start location.
2. Use **Pick location on a face** to set both coordinates in one click. This replaces the existing location references. During editing the pick controls temporarily show the input body. Press a pick control again to return to the preview.
3. For an associative location, choose a datum or sketch point in **Locate at**. Its projection supplies the origin for the two offsets. **Use body centroid as origin** follows the projected center of mass. Clear it to use the plane origin. A profile pocket uses the profile's center of area by default.
4. **X from** and **Y from** can override either coordinate independently. Select the references from the menus or use **Pick X plane** and **Pick Y plane** on side faces. Each reference must be normal to its corresponding entry-plane axis. Positive offsets follow that axis regardless of the side face's outward normal. With both references set, the location no longer depends on a point or body centroid.
5. **Along** projects an axis onto the entry plane. **Rotation** turns the shape about the outward normal from that direction, or from the plane's X direction. The two positioning offsets stay aligned to the entry plane.

For example, on a 60 × 40 × 15 mm block starting at the origin, use Top for the entry, Right for X and Front for Y. Enter `Inset = 14 mm` in Y and `-Inset` in X. The center is at (46, 14, 15) mm. Increasing block length to 68 mm moves the center to (54, 14, 15) mm. A reference to an earlier side face can also be changed with reference repair.

Type a number, unit or expression in the panel or a visible dimension in the view. Enter accepts an in-view value and returns focus to the view. Escape restores the field. Tab cycles visible dimensions. **OK** accepts the operation and any new parameters in one undo step. **Cancel** discards changes since the last commit. Switching shape hides irrelevant values and keeps them available in the open panel. Only applicable controls contribute to the next committed feature.

## Pocket

- **Rectangular** uses the overall length and width at entry. **Corner radius** rounds the four walls. **Floor radius** rounds the lower rim. Zero leaves that edge sharp.
- **Circular** uses the entry diameter, depth and optional floor radius.
- **Profile** accepts a closed sketch or curve parallel to the entry plane. One region may contain internal openings that leave material islands. Without a location reference, the original profile position is preserved and X and Y shift it. A point relocates the area centroid.
- Positive **Taper** narrows the floor. A negative value widens it. A tapered profile requires one circle or a straight-sided convex polygon with no redundant vertices. Use zero taper with islands.

Keep the entire pocket within the solid. Reduce the radii or angle if an edge collapses, the floor disappears or a blend fails the solid checks. The shape kernel may reject a particular combination of drafted walls and blends.

## Slot Cut

**Length** sets the overall span. **Locate by** places its start, center or end at the specified location. **Through** spans the target along the slot direction. **To plane** runs forward from the location to a plane normal to that direction. **Depth** measures into the entry face in all three cases. The tool may break out at the edges of the part.

| Section | Shape and dimensions |
|---|---|
| Round ends | The original capsule outline with a flat floor. Overall length must exceed width. |
| Rectangular | Straight sides, square ends and a flat floor. |
| Ball end | A semicircular floor below straight walls. Depth must be at least half the ball diameter. |
| U | A flat floor with two tangent corner arcs. The radius must be below both depth and half width. |
| T | A narrow mouth above a wider lower head. Head depth is the height of that lower portion. |
| Dovetail | Two inclined walls widen from the mouth. Side angle is measured from the depth direction on each side. |

For a contained 20 mm long T slot, a 6 mm mouth, 4 mm overall depth, 10 mm head width and 2 mm head depth remove 640 mm³. These shapes use straight paths and constant sections. Only **Round ends** rounds the plan outline.

## Boss

The base diameter is measured on the entry plane. A positive taper narrows the top. The top and root radii control the end rim and junction with the host. Tapered and rounded bosses need a complete supported base. A root blend needs a unique circular junction. Enter a positive **Bore Ø** for a concentric opening from the top. A zero bore depth reaches the base. A larger depth can enter the host if material is available.

## Groove · M068

1. Choose **Pick shaft or bore wall**, or select an axis and the **External** or **Internal** wall. External grooves run inward from a cylindrical shaft. Internal grooves run outward from a cylindrical bore.
2. **Station plane** establishes the origin along the axis. The plane must be perpendicular to the shaft. Without a plane the axis origin applies. Use **Reverse axis** to measure from the opposite end. **Offset** locates the start edge, center or end edge, as set by **Locate by**.
3. Set the axial width. Specify radial depth or the finished root diameter. A 2 mm deep external groove on a 24 mm shaft gives a 20 mm root. The same depth on a 12 mm bore gives a 16 mm root.
4. Choose **Rectangular**, **Ball end** or **U**. The last two follow the section rules above with width measured along the shaft. Keep both edges strictly inside a complete coaxial cylindrical wall.

**Stay on picked wall** guards against moving the groove onto a different step. A single selected wall follows a driven shaft axis and diameter. On a stepped shaft the selected cylindrical support must remain identifiable by its geometry. Reselect it if the radius, position or topology changes. For repeated indistinguishable bands, choose the axis, side and an unambiguous station explicitly. A groove through a wall, a missing reference or a result split into several solids is rejected.

## Checks and references

Earlier projects retain the round-ended slot, rectangular external groove, straight boss and rectangular or profile pocket behavior. Their existing placement remains intact. Keep the native project for further edits. STEP carries the resulting geometry.

Run the focused tests from the project root.

~~~powershell
.\run.cmd test tests.detail_inputs.test_options tests.detail_inputs.test_window tests.detailing.test_kernel tests.detailing.test_panels tests.detailing.test_imprint tests.accept_detail.test_solids
~~~

The tests integrate slot sections and radial moments independently, check taper and blend geometry, exercise real mouse picks and expression changes, reject invalid edits, repair references, undo and redo, reopen native copies and read back a STEP solid. These are local checks on synthetic parts. No external NX round-trip is asserted.

The Siemens-hosted *NX 12 for Engineering Design* shows [a pocket located from an entry face and side reference](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=76) and [straight slot families and the two groove directions](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=77). The public managed references in NX 2406, `NXBIN/managed/NXOpen.xml` and `NXOpen.UF.xml`, were reviewed for relevant feature and UF APIs. The UF modeling signatures cover the boss, cylindrical and rectangular pockets, five slot sections and three groove sections. An [earlier published UFModl reference](https://nxopencsdocumentation.thescriptingengineer.com/NX2022_1/NXOpen.UF.UFModl.html) also lists the creation arguments. The controls and conventions described here are the supported local implementation. NX is unnecessary for building, testing and using these commands.

## Related work

Choose a [dimensioned sketch](SKETCH.md) and [Extrude](EXTENTS.md) for a custom profile. For a counterbore, drill tip or thread, start with the [hole controls](HOLE-OPTIONS.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
