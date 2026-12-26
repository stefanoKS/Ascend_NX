# One NX Modeling workflow

**Reference** is the installed NX 2406.1700 environment. These are target interactions based on the owner's requirements and [published examples](REFERENCES.md). The actual local toolbar, mouse profile, defaults and action counts remain unmeasured.

The current application provides [configurable mouse and radial controls](guides/NAVIGATION.md), [on-model dimension entry](guides/INTEGRATED.md#edit-dimensions-and-formulas), [group editing](guides/GROUPS.md) and [in-context assembly changes](guides/ASSEMBLY-EDITS.md). Operator timing against a live NX session remains unmeasured.

## Follow the command in progress

Keep one session across the [Modeling, Curve, Surface and Assembly ribbon tabs](RIBBON.md). Browsing a tab never changes work target or discards pending selections. Use a shared Home tab with direct commands such as Datum CSYS, Plane, Axis, Point, WCS, Sketch, Extrude, Revolve, Hole, Trim Body, Add Component and Move Component. Offer the same commands through Command Finder and appropriate selection menus. Keep the Work Part, Displayed Part, selection filter and next input visible. The Part Navigator shows the Work Part's history. The Assembly Navigator shows where it is used. The Sketch Navigator helps inspect active curves and dimensions. Changing navigator views never changes which modeling operations are available.

**Start with the command or the geometry.** Extrude can consume an existing sketch, curves or a suitable face boundary. With no section ready, choose Sketch Section inside Extrude. Sketch tools appear temporarily on the chosen plane. Finish Sketch returns to the running Extrude with its section populated, limits preserved and preview updated. Cancel Sketch returns to the previous section. A standalone sketch finishes back in Modeling and can drive more than one feature.

**Choose the result in the command.** Extrude and Revolve can produce sheet or solid bodies when the section permits. An open line can generate a trimming sheet. A closed rectangle can generate a solid or a sheet. Show the result in preview. No permanent category choice, document transfer or conversion is needed.

| Action | Expected response |
| --- | --- |
| Hover or select | Highlight the same occurrence or feature in the view and tree. Show ambiguity candidates and respect filters. |
| Select before starting a tool | Consume compatible objects in the correct field and prompt for missing ones. Do the same operation starting with the command. |
| Confirm a field | Advance the next required selection. Offer a configurable middle-button shortcut and keyboard equivalent. Never accept a destructive action implicitly. |
| Edit a number or flip a direction | Preview the affected geometry and target promptly. Suppress outdated previews. Include units and expressions. |
| Apply, OK or Cancel | Apply commits one result and keeps the tool ready. OK commits and closes. Cancel removes only the current preview. Earlier Apply results remain undoable. |
| Invalid selection or operation | Explain the problem beside the relevant input. Keep other entries and the last valid model. Offer reselection, an orientation change or a return to editing. |

## Guide fixture walkthrough

W0 to W4 are consecutive checkpoints in **one session on the same fixture**. Keep Guide displayed throughout. For the first demonstration, run through W4 step 2, omitting the W3 conflict trial. W5 deliberately tests reopening and exchange. W6 continues on a copy of the exchanged design.

### W0 · Establish the datum references

1. The standalone datum trial T00 must already have passed. For this integrated fixture, start **Guide** in millimetres. Create **Plate** at the origin and make it the Work Part.
2. In Modeling, define **Plate CSYS** at the absolute origin with aligned axes. Expose its XY support, X direction and YZ mirror plane. Create an offset plane at +10 mm for checking the top face.
3. Move the WCS temporarily, verify that Plate CSYS and its children stay fixed, then reset the WCS. Keep the named references available throughout the build.

### W1 · Extrude from the datum plane

1. Preselect the XY plane of Plate CSYS. Browse Curve and Surface, then return to Modeling. The selected support and displayed assembly must survive.
2. Start **Extrude**. Set an end distance of 10 mm. Choose **Sketch Section** on the selected XY plane with Plate CSYS X as horizontal and dimension a rectangle from (−60, −30) to (60, 34) mm. The extra 4 mm at the back will be trimmed.
3. Choose **Finish Sketch**. Check that Extrude still has the 10 mm limit. Preview the solid in +Z and accept. The blank measures 120 × 64 × 10 mm.

### W2 · Trim that plate and locate the pins

1. Start **Sketch** directly on Plate CSYS XY. Draw a line from (−62, 30) to (62, 30) mm. Finish and preselect the line. Use **Extrude** again with limits −2 and 12 mm along +Z. Preview a sheet and accept.
2. Select **Trim Body**. Keep the portion of the plate at y ≤ 30 mm. Inspect the 120 × 60 × 10 mm result. Mark the sheet as construction geometry and hide it. Retain its editable link to the trim in the Part Navigator.
3. Select the top face and use **Hole**. Place a Ø10 mm through-hole at (−35, 0) using the position input inside Hole. Mirror the feature across Plate CSYS YZ. Drive both centers with one half-spacing expression.
4. Make **Guide** the Work Part. Create **Pin-L** as the first occurrence of a new **Pin** definition. Use **Revolve** with a stepped section around local Z. The shaft is Ø10 mm from z = −10 to 0. The head is Ø16 mm from z = 0 to 4. Its underside is the local origin plane. Keep the plate visible.

### W3 · Seat the pin and test its motion

Make Guide the Work Part and fix Plate at the absolute origin. Select the existing Pin-L and use Move Component to drag or key in an approximate position. Align the shaft axis to the left hole. With only the coaxial relation the pin can translate along and rotate about the axis. Touch the underside of the head to the plate top. Translation is removed and spin remains. Lock rotation, verify that no motion remains, then unlock.

Drag a seated pin laterally. Explain which constraint blocks it. Suppress Touch and enter a 3 mm upward translation along Z. Cancel first, then repeat and accept. Resume Touch and verify the pin reseats. Try adding a conflicting 3 mm separation while Touch is active. Identify the conflict and keep the last valid pose.

### W4 · Mirror, reuse and edit in context

1. Mirror Pin-L about the center YZ plane. Choose reuse, map its axis to the right hole and retain the top contact. Show two occurrences, one part definition and independent placements.
2. Make Plate the Work Part. Change the half-spacing to 40 mm. Both pins follow the holes to x = ±40 mm without a duplicated placement constraint. Undo to 35 mm. Reject a value that places the cut entirely outside the plate.
3. Make Pin-R the work part. Change head height from 4 to 5 mm. Highlight both affected occurrences, recompute and check both contacts. Undo. Make Pin-R unique and repeat. This time only one head changes. Undo to the shared state.
4. Use the keyed stop in the [fixture](fixtures/guide-fixture.json). Preview reuse versus true opposite hand. The blind hole must stay on top and exchange sides. Generate the linked hand, edit the master hole and confirm the update. Resolve any unmapped mates. Test an independent hand in a separate branch.
5. Group the stops into the rotated subassembly defined by the fixture. Verify global poses, inspect quantities, replace a component, exercise undo and restore the reference configuration.

### W5 · Exchange and reopen

Save a native project, close the program, reopen and edit one dimension. Restore the reference values. Export the displayed assembly to STEP. Review included items and expected losses. Open the result in a fresh session and another CAD system. Compare the full structure and physical measurements. Repeat in the inbound direction with a file created by the other system. Follow [the exchange procedure](EXCHANGE.md).

### W6 · Modify the exchanged plate

In a copy of the STEP assembly from W5, make the imported plate the Work Part. Offset its top plane by 2 mm, enlarge a simple through-hole and add an edge blend. Save as a native project, reopen and change the offset. On a separate copy delete a simple hole and heal it. Show the original import and each local change in order. For a case where a face edit would self-intersect, fail cleanly and allow a different value.

### Continue from a neutral assembly

Open the [STEP version of Guide](../examples/Open%20STEP%20Guide.cmd) as a separate exercise. Select **Plate-1** in the assembly and search for **Seat pins**. Review both contacts, fix the plate and create four new native constraints. Change the Work Part to Plate-1. Keep the assembly visible as you [edit hole pitch and bore diameters](guides/DRIVING.md). Follow the [seating sequence](guides/SEAT-COMPONENTS.md) for the 75 mm and 78 mm checks. A native reopen must preserve the constraints. STEP exchanges the resulting geometry.

### Reading the automated walkthrough

[The continuous test](../tests/integration/test_continuous.py) and [workflow checks](../tests/integration/workflow_checks.py) exercise W0–W6 in one Qt session, including WCS reset, sketch return, sheet trim, motion conflict, shared edits, STEP and a direct edit after reopening. [The timing runner](../verification/walkthrough.py) records stage medians after warm-up. It supplies file-dialog choices programmatically and still writes actual native and STEP files. The [26 December report](usability/evidence/U4-walkthrough.json) covers five measured trials. Operator comparisons below remain a separate exercise.

## How to compare with NX

Use the same synthetic dimensions, display scaling, pointer device and operator. Record version, role, units, shortcuts and starting view. Use a disposable project during normal licensed operation. Do not alter the user's defaults. Separate first-use discovery from steady-state work.

Run one rehearsal and three measured attempts per workflow in each program. Count deliberate picks, clicks, confirmation presses and shortcuts as individual actions. Treat a continuous drag or one completed numeric entry as one action. Time from the identical initial state to the verified result. Record forced context switches, failed attempts, recovery steps and unattended compute time separately. Use medians.

| Workflow | NX actions / seconds | App actions / seconds | Extra context changes | Correct result and recovery | Evidence |
| --- | --- | --- | --- | --- | --- |
| W0 Datum references | Pending | Pending | Pending | Pending | Pending |
| W1 Extrude the blank | Pending | Pending | Pending | Pending | Pending |
| W2 Trim, drill and create pin | Pending | Pending | Pending | Pending | Pending |
| W3 Position | Pending | Pending | Pending | Pending | Pending |
| W4 Mirror and revise | Pending | Pending | Pending | Pending | Pending |
| W5 Exchange | Pending | Pending | Pending | Pending | Pending |
| W6 Imported edit | Pending | Pending | Pending | Pending | Pending |

Proposed target for each comparable task is zero forced workbench changes, the same correct outcome, median actions within 10% of NX rounded up and median time within 20%. For a claim of improvement, show a verified reduction in actions or time without weaker geometry, recovery or precision. If a baseline cannot be run, report the application measurements alone and withhold the comparison.
