# PCB Layout · X020

Open **Modeling → PCB Layout**, or find **circuit board**, **PCB** or **IDF** in command search. A board is a single feature in the Work Part. The substrate and each component envelope are separate exact solids. A shared part edit updates its installed occurrences. Check the listed occurrences before committing.

## Create a board

1. Select a closed sketch first, or start with the default 80 × 50 × 1.6 mm rectangle. **Board plane** accepts a datum. **Pick support face** accepts an unambiguous earlier planar face. A sketch must lie on that plane and define one exterior and optional internal loops of lines, arcs or circles. Editing that sketch rebuilds the substrate.
2. Set **Origin X**, **Origin Y**, **Plane offset** and **Rotation** for the board's installed pose. The board grows in the positive normal direction. Holes, components and keep-outs use the board's own coordinates. The lower left is the origin of a rectangular board. A sketch keeps its coordinates on the support.
3. In **Holes**, choose **Add**, then set diameter, position, plating, reference, use and owner. Each hole is a cylindrical through-cut. Holes must lie inside the board and clear all cutouts, edges and other holes. The reference is BOARD, NOREFDES or an existing electrical designator. Drilling coordinates stay fixed to the board when you move a component. A pin reference records the association. Plating is metadata.
4. In **Components**, choose **Add**, then set a unique **Ref**, package name, part number, size and height. A package and part number pair describes one envelope and property list. Use a different pair for a second size. Set **Side**, **Turn** and **Stand-off** to place the envelope. Rectangles are centered on the placement point. Imported packages retain their own local origins. Bottom placements flip around the local Y axis before rotation in component coordinates.
5. **Place in view** sets the selected entry's X and Y by intersecting the view ray with the board surface. Picking a component tag selects its row. The view shows tags for the facing side and the selected component, subject to space. With more than 80 components only the active component is labeled. Use the list to reach every entry.
6. Enter a dimension or formula in the panel or a callout. For example, set **Board X** to `Span = 90 mm` and a component's **X** to `SensorX = Span / 2`. In a callout, **Esc** restores the field, **Tab** visits the next field and **Enter** accepts a valid edit. **Enter** in the view accepts the feature. **Apply** commits one change and leaves the board open. **Cancel** discards edits since the last commit.

## Check placements

**Keep-outs** defines a placement restriction on the top, bottom or both surfaces. Dashed boundaries show the region and any nonzero height limit during editing. A zero limit excludes every positive-height package. For example, a 3 mm part on a 0.5 mm stand-off exceeds a 3.2 mm limit if its footprint overlaps the region on the same side.

**Part clearance** sets the minimum three-dimensional gap between component envelopes. The checks include actual overlap, board overhang, intrusion into outline cutouts and excessive height in a keep-out. Drilled holes can be under components. No clearance from drilled holes is inferred. **Block placement violations** is on by default. Clear it to inspect or keep a placement with reported violations, for example a connector extending beyond the board edge. Invalid drilling, ambiguous package definitions and invalid outlines still block the preview.

## Exchange and review

Siemens describes mechanical board outlines, cutouts, package envelopes and updates in its [PCB.xchange overview](https://www.plm.automation.siemens.com/en_us/Images/Siemens-PLM-NX-PCBxchange-ECAD-MCAD-Design-Interface-fs_tcm1023-4296.pdf). The local exchange uses a subset of the [IDF 3.0 specification](https://www.simplifiedsolutionsinc.com/images/idf_v30_spec.pdf), sections 3 and 4.

- **Import IDF** in a new board loads an `.emn` file and the matching `.emp` library from the same folder. Placements require the corresponding library entries. The imported geometry is stored in the native feature, so reopening it needs neither exchange file. The chosen board plane and installation offsets remain local.
- **Compare** reads another pair and lists differences from the current preview. Select any permitted changes, then choose **Preview checked changes**. The boundary, thickness, drilling list and keep-out list are separate choices. Components are matched individually by reference designator. Moving a component preserves unrelated dimension formulas. Accepting a new boundary replaces the sketch association with the incoming outline. Accepting a drilling or keep-out list replaces that entire list. Native changes take effect on **OK** or **Apply**.
- A local MCAD owner protects that scope in the incoming checklist. One MCAD hole or keep-out protects its whole list. Imported ECAD-owned entries are read-only in the task. Use a new incoming comparison to update them. Review related changes together, for example deleting a component and removing its pin holes.
- **Export IDF** writes the current valid preview in mm or thou, with board-local coordinates. A thou equals 0.0254 mm. The task reads back a staged pair and checks the evaluated data before replacing confirmed destinations. Exported files persist even if you later cancel the panel. File replacement includes error recovery but a two-file write cannot guarantee recovery after a system interruption.
- Use **STEP** for the installed solid geometry. Keep the native project for editing. Display guides and placement metadata stay out of the STEP solids.

The reader accepts UTF-8 IDF 3.0 board and library files with MM or THOU units. It handles BOARD_OUTLINE, DRILLED_HOLES, PLACE_KEEPOUT, final PLACEMENT and ELECTRICAL definitions with optional PROP fields. Profiles preserve straight edges, signed included angles and full circles. Comparison rounds coordinates and angles to six decimal places in mm and degrees. Changed list order can appear as a change.

Limits are 500 holes, 300 placements, 64 keep-outs, 256 board loops, 2048 records per loop and 8 MiB per input file. Each package and keep-out uses one simple loop. Unsupported sections, unplaced parts, missing packages and malformed files are rejected. Exchange emits the packages used by the board. It does not preserve unused library entries, original comments or revision headers.

This is mechanical envelope modeling. It excludes electrical connectivity, copper routing, detailed component libraries, panelization, flexible boards, automatic enclosure checks and the [IDX collaboration workflow](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-pcb-exchange/).

## Verification

~~~powershell
.\run.cmd test tests.pcb.test_board tests.pcb.test_idf tests.pcb.test_window
~~~

The synthetic fixtures cover geometric checks, face selection, component tags, formula entry, ownership, selective import, rejected edits, cancel, undo, reopening without the source files, paired-file failure recovery and STEP solid count and volume. Independent NX and ECAD application imports remain unverified.

## Related work

Use [Project Revisions](REVISIONS.md) to compare board changes before exchange. The [mechanical STEP trials](../VALIDATION.md#independent-step-checks) do not establish transfer of PCB layout semantics.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
