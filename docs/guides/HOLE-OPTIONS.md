# Hole and Threaded Hole · M012 and M147

Select a planar face in the Work Part and start **Hole** or **Threaded Hole**. Both controls use the same window, placement references and preview. The feature records the dimensions and selected upstream geometry. **Apply** or **OK** accepts the entire group in one undo step. **Cancel** discards pending changes and any uncommitted named expressions.

## Positions and direction

The plane's positive normal points out of the entry face. **Reverse** enters from the opposite side. A datum plane can establish direction without lying on the face. Every center must project inside one unambiguous planar support normal to the hole axis.

- **Single** accepts X and Y, a projected datum or sketch point, or **Pick center on a face**. Picking again replaces the references with coordinates on the newly picked face. The input solid appears temporarily when editing a feature that consumed it.
- **X from** and **Y from** independently measure offsets from datum planes or planar side faces. A reference must be perpendicular to that entry-plane coordinate axis. Positive X and Y follow the entry plane regardless of which way the side face points. For example, with Top as entry and Right as the X reference, `Margin = -12 mm` locates a bore 12 mm to the left of the right side. The center follows that side when the stock length changes.
- **Locations** accepts one X, Y pair per row plus an ordered list of datum or sketch points. Use **Pick multiple centres** to add locations on a common placement plane. Complete picking with the same control. Coordinate rows precede point references.
- **Feature** uses a point set or sketch. Sketch points take precedence over the centers of full circles. Existing point associations retain their order after a sketch reorder. Reselect a source if an associated point is deliberately deleted.

Enter literal values, units and formulas in the panel or in-view dimensions. Type `Pilot = 6 mm` once to create a named value, then `Pilot + 4 mm` in another size. Tab cycles visible callouts, Escape restores the field and Enter accepts the value. Callouts for groups use the first position. The preview reports the pilot diameter and solid count.

## Style and sizing

| Choice | Dimensions and limits |
|---|---|
| Simple | Cylindrical pilot with optional drill tip. |
| Counterbore | Larger cylindrical seat with its own diameter and depth. |
| Countersink | Larger entry diameter and included cone angle. |
| Stepped | A counterbore followed by a smaller cylindrical step before the pilot. Step Ø must be strictly between the head and pilot diameters. Step length is additional to the first seat depth. |
| Tapered | Hole only. Diameter is measured at entry. Positive taper narrows the bore, negative taper widens it. The angle is per side from the axis. The floor diameter must stay positive. |

**Seat depth** can be a value, the distance to a parallel face or plane, or a signed **Offset from plane**. Positive offset extends the seat farther into the material. Leave a cylindrical pilot below the seat. A stepped profile applies this setting to the first shoulder.

**Edge chamfers** adds independent radial entry, neck and exit offsets where the style permits. The common angle is measured from the hole axis. A 1 mm radial offset at 45° uses 1 mm of axial length. Zero disables that chamfer. The neck lies at the last step into the pilot. An exit chamfer requires an uninterrupted through pilot. The countersink already defines its entrance. Tapered bores omit chamfers.

The **Drill size** menu provides selected nominal millimetre and fractional-inch diameters. These retain their physical size in either unit system. Choose **Custom** for a dimension or formula. The existing **Metric size** menu supplies selected M3–M16 presets. Hole uses a clearance diameter and a Fine, Medium or Coarse fit choice. Threaded Hole uses a nominal pitch and pilot. The [local preset table](../../src/machining/hole_options.py) lists the values and their source notes. These are geometric presets without tolerance, strength or fit certification.

## Start and end

Clear **Through** for a blind hole. **Advanced start, end and drill point** exposes additional controls.

- **Start from** can use the entry face, the placement plane or a selected parallel plane. **Start above** moves that level outward. For a blind depth, travel before the entry face counts toward the entered depth. The effective start must be at or outside the stock.
- **Until selected** uses a parallel end plane with a signed offset. Positive offset extends farther into the stock. **To next** ends at the first exit. **Offset from exit** leaves the entered thickness before that exit.
- **Symmetric** uses the entered total length centered about the placement plane, shifted outward by **Start above**. Its interval must cross the entry face. The cut stops at the last exit if the interval is longer.
- A **Conical** blind bottom uses an included tip angle. **Shoulder** measures depth to the end of the pilot wall. **Tip** measures to the apex. A tapered bore with a tip uses the diameter at the shoulder to calculate tip length.

## Threaded Hole

**Symbolic** retains the pilot and adds display-only helix curves. **Modeled** cuts a truncated V groove into the solid. Only the latter contributes thread faces to STEP. Both support left and right hand, start offset, radial depth, pitch and runout. For a custom diameter, clearance adds to the pilot radius. Metric clearance reduces the remaining radial thread depth to preserve the nominal major diameter.

- **Thread starts** accepts 1–4 phased helices. Pitch is the axial spacing of successive crests. Lead per revolution equals pitch times starts.
- **Thread span** accepts a length, full remaining wall, a number of revolutions or a multiple of the major diameter from 1 to 3 in half-diameter steps. A two-start thread with 1 mm pitch and two turns covers 4 mm.
- **Drive depth from thread** sets a blind pilot's shoulder depth from the end of the seat or entry chamfer, plus the thread start, thread span and extra pitches. A drill tip continues beyond the shoulder. Full-wall span requires an independent pilot depth.
- **Thread both ends** uses the same finite span at each end of a through pilot. Leave an unthreaded interval between them. Each start is measured from the usable cylindrical rim after seats and chamfers.

## Multiple solid bodies in one part

1. Use **Target** for the first member. **Uniform** in Hole keeps one pilot diameter. **Series** in either command accepts a first diameter, a common middle diameter if present and the final pilot size.
2. Choose **Pick bodies in order**. Pick each additional solid along the hole direction, then press the button again. Use the arrows and **Remove** to correct the order. Choose active, separate solids in this Work Part. They may touch or have air gaps. They must not overlap. Each location must intersect every selected solid in the specified order.
3. Entrance seats belong to the first member. Intermediate members receive through bores. Depth, end conditions, the exit chamfer and any threads apply to the last member. Blind depth defaults to the last member's entry face.
4. One native feature preserves the ordered input references and produces a compound containing one distinct solid per member. Its named axes begin at the first member's pilot. Shared occurrences retain their definition and placement. Use the native file for further feature edits.

For example, stack three 60 × 40 mm plates. The top occupies Z = 20…28 mm, the spacer 14…20 mm and the base 0…12 mm. Place centers at (14, 18) and (42, 18) mm. Use 8 mm first and 7 mm middle pilots, a 12 mm counterbore 2 mm deep and a symbolic M6 final pilot 9 mm deep. The final floors are at Z = 3 mm. The measured plate volumes are 18,144.425, 13,938.186 and 28,446.571 mm³ respectively.

## Scope and checks

Stacks support up to 16 members, 250 positions and 500 body-position combinations per feature. Stacks use a single axial direction, cylindrical pilots and one optional threaded last member. Selection is explicit. Cross-component cutting, per-intermediate-member settings and automatic fastener matching are outside this workflow. Use one complete pilot wall for threads, tapered paths and exit chamfers. Advanced profiles reject intersecting bores, edge breakouts and missing material. Modeled cuts are limited to 32 helices per group. Complex sweeps can fail the topology or volume checks and require revised values or a symbolic representation.

The [Siemens multi-body holes and threads guide](https://blogs.sw.siemens.com/designcenter/nx-multi-body-holes-threads/) describes body selection and series sizing. The [Siemens-hosted engineering guide](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=79) identifies the general, drill, clearance, threaded and series choices. The public NX 2406 managed reference for `NXOpen.Features.HolePackageBuilder` also describes seat limits, projection, hole forms, entry and exit treatments, thread lengths and series data. The local controls above define the implemented subset and extensions. No NX installation is required.

Run the targeted checks from the project directory.

~~~powershell
.\run.cmd test tests.hole_options.test_kernel tests.hole_options.test_window tests.holes.test_holes tests.holes.test_hole_ui tests.machining.test_machining tests.accept_detail.test_machining tests.accept_modeling.test_sections.Sections.test_hole_by_point_depth tests.integration.test_part_workflow.PartWorkflows.test_point_driven_hole_and_view_position tests.integration.test_references.Geometry.test_direct_callout_live_update_invalid_undo_and_thread_symbols tests.integration.test_continuous
~~~

The tests check measured sections, radial openings, pilot and thread lengths, volume, side picks, typed values, invalid changes, undo and redo, native reopen and STEP read-back of two shared occurrences. A local read-back does not establish independent CAD-reader compatibility.

## Related work

Use [Point Set](POINT-SETS.md) to drive a repeated layout. To constrain pins against bores in a STEP assembly, see [Seat Components](SEAT-COMPONENTS.md). Retain the FCStd master for editable hole and thread definitions.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
