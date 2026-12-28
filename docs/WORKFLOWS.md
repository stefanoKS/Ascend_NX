# One modeling session in Ascend NX

See the [selection guide](usability/SELECTION-GUIDE.md) for input priority, section replacement, editable edges, picker recovery and assembly examples.

**27 December 2026 · U21.** [Ribbon and command locations](RIBBON.md) · [Navigation](usability/U5.html) · [Current review](usability/U21.html) · [Command review](usability/U21-COMMANDS.html)

[History and Show Sketch](usability/U9.html) · [Input browser](usability/SELECTION-REVIEW.html) · [Per-tool selection](usability/U10.html) · [Method icons](usability/U11.html) · [NX comparison plan](usability/PARITY-PLAN.md)

Open the command and activate a yellow input. From the ellipsis, choose the supported type and rule. The graphics-area strip follows the current input. Selecting a new row changes the target of the next pick. Cancel a partially selected chain before committing a different result. **Ctrl+click** on the history bar or Time Stamp jumps to a position. Ctrl-click names for multiple selection. The sketch Show cell and the consuming feature’s **Show Sketch** command restore the outline over the result.

This guide describes the current source and retains the Guide fixture as a repeatable comparison plan. The reference is Siemens NX 2406.1700 and its [published workflows](REFERENCES.md). Actual action counts, timing and the owner's personalized NX layout remain unmeasured. The earlier walkthrough and option checks below apply to their recorded builds. They do not establish complete NX equivalence.

## Try Profile or Polyline

[Follow the seven illustrated steps](usability/U21-PATHS.html). In Sketch, choose Profile or Polyline and click the origin. Type `12`, Tab, `0`, Enter, then `8`, Tab, `90`, Enter. End the path with Escape for Profile or **End open** for Polyline. Finish Sketch, click blank space and open Extrude. Pick the first leg with Infer Curves active. Replace End with 5 mm, press Enter to preview and click OK. The selected sheet reports 100 mm². The separate edge-length readout counts the edges of the two faces.

For a [wall on the same profile](usability/U21-PATHS.html#wall), edit the extrusion and choose **Offset → Total thickness**. Enter 1 mm in **Wall thickness**. The preview switches to a solid. At 5 mm travel its volume is 100 mm³ and its surface area is 250 mm². **Symmetric** takes the width per side, so 0.5 mm matches a 1 mm total. To return to the sheet before committing, choose **None / Profile shift**.

For a wall on one side, use a fresh **Extrude** on the path from left to right, then up. Set the in-view End to 5 mm along +Z and press Enter to preview. Choose **Offset → Two-Sided**. In the dialog enter **0**, Tab, **1**, Tab for the two offsets. Enter in the dialog can commit the feature. The wall is outside the bend (105 mm³). **Reverse offset direction** moves the wall inside (95 mm³) without changing the extrusion arrow. [The comparison](usability/evidence/U21-offsets.json) records the two cases in which Ascend and NXOpen behaved differently.

During Line input, Shift chooses the nearer sketch axis and Alt bypasses snapping for a free click. The current proposal updates when those keys or Snap change. After drawing, select an existing dimension and type a new value. Enter applies the change. Escape restores the previous value.

## Make two sheets in one part

Follow the [step-by-step example](usability/SELECTION-GUIDE.md#from-a-datum-to-two-sheets). On a new model, hover the Datum CSYS plane, pick it in Inferred and offset it. Create Sketch uses a separate placement step. OK opens the sketch tools and closes placement. With Snap and Infer on, hover near the desired side of the circle. If the cue says **On**, move slightly outwards until it says **Tangent**, then click. Finish returns the earlier camera. The Sketch tab is contextual and shares the same part and history.

Use Studio Spline on the visible sketch. **Specify Points** accepts the circle center, the circumference and a line midpoint. In Extrude the three dots beside Select Curve control selection intent. Open **Section Options** for additional features and regions. Use the in-view End value or the Limits group. Inferred output chooses a sheet for an open line, wire or spline and a solid for a suitable closed section. Changing the curve rule and changing the body type are independent actions. Explicit Solid requires a closed or otherwise valid solid section.

With an inferred planar face, Extrude can start Sketch. Finish returns to the same Extrude with its limits. A canceled internal sketch restores the earlier input and any pending chain. To use a complete face as a section, choose **Planar Face Boundary**. The [U21 results](usability/evidence/U21-part.json) cover the datum, all seven sketch edges, a linked curve, two sheet bodies, redisplay and rollback.

## Follow the command in progress

Use **Home**, **Modeling**, **Curve**, **Surface** and **Assembly** in the same window. Browsing tabs keeps the Work Part, displayed assembly, camera, selected geometry and active command. A sketch can supply a section to a solid or sheet feature. A part can contain its own geometry and component occurrences. Components can also be placed without constraints.

- Press **Ctrl+Space** or **Ctrl+K** for Command Finder. Use the upper-right language and appearance buttons to switch between English and Japanese or light and dark. The buttons name the choice you can switch to. Names you give parts and features remain project data.
- Use the **Resource Bar** to open Part Navigator for the Work Part's history, Assembly Navigator for occurrences, or Constraint Navigator for relations and their participants. Drag the sidebar's right edge to resize it. Double-click the edge to reset the width. Right-click a column heading to choose columns. [Navigator details](usability/NAVIGATOR-INTERACTION.md)
- Use **Show** to change visibility. **Suppress** changes whether a feature contributes to the model. **Now** or **Make Current Feature** moves the history position. Release the timeline slider to regenerate. Roll forward to return to the end. Select features and choose **Feature Group** to organize them. [Groups and dependencies](guides/GROUPS.md)
- Set type, subtype where available, and scope on the selection bar. The active command's selection row controls what a pick means. Use its three-dot button to inspect the available rules. A broad scope such as **Entire Assembly** does not authorize editing a different Work Part. [Selection choices](usability/SELECTION-OPTIONS.md)
- For overlapping objects, pause and click, or right-click → **Select from List**. Hover a QuickPick row to inspect the candidate. Select it to supply that object to the command. The [click audit](usability/NX-CLICK-AUDIT.md) covers delay settings, pinned placement, temporary See-Thru, view rotation and rendering.

**Start with a reference.** Open **Modeling → Construction → Datum CSYS** for the working basis. A datum is part of the model. Moving the WCS changes the input frame. To place a plane along a curve, choose **Datum Plane → Normal to curve**, select the curve and set the distance. Use **From end** to measure back from the far endpoint, or pick a supported point for **Through point** and enter a signed offset. The plane normal follows the tangent for the normal-to-curve method. Right-click the orange grip for position options. See [datum controls](guides/DATUM-SETTINGS.md) and the [curve-location checks](../tests/command_windows/test_datum_curve.py).

**Start with the command or the geometry.** Extrude can consume an existing sketch, curves or a suitable face boundary. With no section ready, choose Sketch Section inside Extrude. Sketch tools appear temporarily on the chosen plane. Finish Sketch returns to the running Extrude with its section populated, limits preserved and preview updated. Cancel Sketch returns to the previous section. A standalone sketch finishes back in Modeling and can drive more than one feature.

**Choose the result in the command.** Extrude and Revolve can produce sheet or solid bodies when the section permits. An open line can generate a trimming sheet. A closed rectangle can generate a solid or a sheet. Show the result in preview. No permanent category choice, document transfer or conversion is needed.

## Edit a sketch, curve or assembly in place

| Task | Operator steps | What to check |
| --- | --- | --- |
| Reopen a sketch | Double-click its Part Navigator row or visible sketch curve. Use **Sketch parameters** to change the support. | The view faces the sketch plane. **Sketch → Display** contains Sketch Grid and Sketch Navigator. Finish or Cancel returns to the caller or previous view. |
| Set a dimension | In the active sketch, double-click the callout, type a value and press **Enter**. | Typing alone leaves the geometry unchanged. Escape or moving focus away discards unaccepted text. Other modeling dialogs can update their preview while you type. [On-model entry](guides/INTEGRATED.md#edit-dimensions-and-formulas) |
| Constrain or draw | Open **Constraints** on the sketch ribbon, bottom strip or shortcut menu. Use the Arc arrow for three-point, center or radius methods. | Choose a relation and select compatible geometry. Review dimensions and suppressed relations in Sketch Navigator. [Sketch controls and limits](usability/SKETCH-INTERACTION.md) |
| Create a spline | Start **Spline** inside Sketch, or **Curve → Base → Studio Spline** for a modeling curve. Place points or poles. Set Start and End independently where supported. | Opening either tool creates no points. G0 joins positions, G1 adds tangency, G2 matches curvature and G3 adds the curvature derivative. Check the selected endpoint and degree. [Curve controls and limits](usability/CURVE-INTERACTION.md) |
| Collect a chain | Choose **Curve → Derived → Composite Curve**. Try Single Curve, Connected Curves or Tangent Curves on the floating rule bar. | Inspect highlighted source edges and path direction. Use Show Result to compare the proposal. Resolve branches explicitly. Available rules vary by command. |
| Position a part | Make the parent assembly the Work Part. Use **Assembly → Position → Align** for two explicit references or choose **Auto Align** from its arrow and drag between compatible faces. | Review moving and stationary references, inferred relation and remaining freedom. Ambiguous drops need individual picks. [Assembly options](usability/ASSEMBLY-OPTIONS.md) |
| Inspect a relation | Right-click an occurrence and choose **Show Constraints of Component**. Open the first header's menu to group by constraint, status or component. | Expand participants. The same relation can appear below both components. Suppressing either row affects the same saved relation. Nested changes require the owning parent to be the Work Part. [Assembly edits](guides/ASSEMBLY-EDITS.md) |

**Confirm or recover.** In commands with an Apply button, Apply commits the current result and keeps the command open. OK commits and closes. Cancel discards the current preview. Earlier Apply results remain undoable. For a supported selection row, right-click → Back reactivates the previous input. Invalid geometry or a missing reference requires correction before acceptance. See [mouse and radial controls](guides/NAVIGATION.md).

## Guide fixture walkthrough

These checkpoints describe the comparison exercise. For a ready-made example, [Open Guide](../examples/Open%20Guide.cmd) loads the assembled fixture. To build it yourself, begin with an empty design named **Guide** in millimetres. W0–W4 use that same session and displayed root. For the short demonstration, stop at W4 step 2 and omit the W3 conflict trial. W5 deliberately tests reopening and exchange. W6 continues on a copy of the exchanged design.

### W0 · Establish the datum references

1. The project used [T00](ACCEPTANCE.md) to verify the datum foundation before this integration exercise. In **Guide**, use **Add Component** to create **Plate** at the origin and make it the Work Part.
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

Save a native project (`.FCStd`), close the program, reopen and edit one dimension. Restore the reference values. Use **File → Export STEP**, choose **Displayed assembly** and check the product count and exclusions. Record the protocol, units and optional report. Use **File → Import STEP** to review the return file before accepting. Save the imported design under a new native name. STEP transfers geometry and supported product structure. Keep the native project for feature history and assembly constraints.

For the independent exchange comparison, open the result in a second CAD system. Compare the structure, placements and physical measurements. Repeat in the inbound direction with a file created by the other system. Follow the [STEP window guide](usability/STEP-WINDOWS.md) and [exchange procedure](EXCHANGE.md).

### W6 · Modify the exchanged plate

In a copy of the STEP assembly from W5, make the imported plate the Work Part. Offset its top plane by 2 mm, enlarge a simple through-hole and add an edge blend. Save as a native project, reopen and change the offset. On a separate copy delete a simple hole and heal it. Show the original import and each local change in order. For a case where a face edit would self-intersect, fail cleanly and allow a different value.

### Continue from a neutral assembly

Open the [STEP version of Guide](../examples/Open%20STEP%20Guide.cmd) as a separate exercise. Select **Plate-1** in the assembly and search for **Seat pins**. Review both contacts, fix the plate and create four new native constraints. Change the Work Part to Plate-1. Keep the assembly visible as you [edit hole pitch and bore diameters](guides/DRIVING.md). Follow the [seating sequence](guides/SEAT-COMPONENTS.md) for the 75 mm and 78 mm checks. A native reopen must preserve the constraints. STEP exchanges the resulting geometry.

### Historical automated walkthrough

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
