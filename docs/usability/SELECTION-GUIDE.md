# Selecting geometry in Ascend NX

27 December 2026 · [Interactive examples](SELECTION-REVIEW.html) · [All commands](U21-COMMANDS.html) · [Review gates](index.html) · [Verification](../VALIDATION.md)

The guide offers 15 worked examples under specific tool and rule combinations. Try [overlap filtering](SELECTION-REVIEW.html?rule=Single#composite/sections), [one feature as a path](SELECTION-REVIEW.html?rule=Feature#composite/sections), [the origin guide](SELECTION-REVIEW.html?rule=Connected#curve_mesh/guides), [a seam on a closed section](SELECTION-REVIEW.html?rule=Connected#swept/sections) or [one free edge](SELECTION-REVIEW.html?rule=Single#extend_sheet/edges). Each card links to its review. The circle filter example is a preselection exercise. The options available inside an active tool can be narrower.

## From a datum to two sheets

Use a new millimeter model. Use [the illustrated guide](U21-WALK.html) or its [Japanese version](U21-WALK.html#ja-01) to see the actual targets. The [U21 review](U21.html) also includes full-size command windows. Choose a point in the graphics area after the target row turns yellow. A suggested object in a list does not count as a pick.

1. **Home → Datum Plane.** Leave **Inferred** at the top of the method list. Hover over the XY patch of **Datum CSYS** until that plane highlights. Click it, set Distance to 5 mm and choose OK. To use Absolute CSYS deliberately, choose its named plane in the tree.
2. **Home → Sketch.** Click the new plane, check the origin and choose OK. Placement closes. Use the grid, Sketch tab, Constraints and Finish Sketch. Double-click the sketch to return directly to the curves. If a command launched Sketch, Finish returns to it. Cancel restores its values and pending input.
3. Choose **Circle**, click the origin, point right, type **20** in **Diameter** and press **Enter**. With automatic constraints on, start **Line** near (20, 0). Move near (5, −8.66) and then (5, 8.66). If the cue reads **On**, move slightly outside the circle until it reads **Tangent**. Click to accept the upper contact. An ordinary point on the rim is a different relation. Choose **Line** again, click near (−10, −20), point right, type **20** in **Length** and press **Enter**. Draw a rectangle from (23, 8) to (31, 19). [Typing both values](evidence/U21-typed.json) avoids the rounding that comes from clicking the nearest screen pixel.
4. Choose **Finish Sketch**. Before using Fit, look for all seven edges, the plane and the restored camera. If you intentionally hid an item, use the **Show** column. A section can also be hidden later when a feature consumes it.
5. **Curve → Studio Spline.** Start with no point selected. Leave Through points, Degree 5 and View. Hover near the circle center, then click. Repeat near (6, −8) on the circle and at the midpoint of the separate line. Check the marker and the XYZ list before accepting. All three rows should have Z = 5 mm. The rim location follows the exact curve near the cursor, so the last decimals may vary with the view. Use the icons or the three dots if you need a particular snap. After Arc Center, return to Inferred for the rim. Keep all three points linked. In a top view the center can align with both CSYS origins. Choose the **Sketch 1 · Edge1 · Circle** row in [QuickPick](evidence/U21-center-choices.png) to keep the reference on the circle.
6. Select the spline by name, choose **Home → Extrude** and set End to 5 mm. Keep **Infer Curves** and **Body type → Inferred**. Check for **Sheet** and click OK. Click blank space to clear selection, then start Extrude again. Click the **three dots** on Select Curve. Choose **Selection Intent → Single Curve → OK**. In Extrude, **Section Options** expands and Select Section Edges becomes active. Click the independent line and then **Cancel**. Only the first sheet should remain. Click blank space to clear any retained selection.
7. Reopen Extrude. Leave **Infer Curves** active and click the independent line away from its midpoint. Set End to 5 mm, check for **100 mm²** and choose OK. A 12 + 8 mm open chain with the same perpendicular travel also gives 100 mm².
8. Use **Show** for the plane and sketch. Click the dash beside the hidden item to restore its eye icon. Click blank space and check both stay visible. The individual datum override belongs to the current view. Showing a consumed sketch is an undoable native change that survives reopen. **Ctrl-click Now** beside the sketch and then the last extrusion to compare the two stations. Ctrl-clicking a name changes the selection.

**If starting from a face.** A preselected planar face can start Sketch in the inferred workflow. To use its full boundary, cancel the nested Sketch, choose **Planar Face Boundary** on Select Curve and pick the face again.

**A smaller example.** To use only two straight legs, follow the [Profile and Polyline exercise](U21-PATHS.html). It shows which tool to choose, how to enter a 90° turn, how to stop drawing without closing the loop and where to type 5 mm for the sheet. The [Japanese version](U21-PATHS.html#ja-line-01) uses a datum 5 mm above XY.

**Inferred has four meanings in this sequence.** Datum chooses a construction from the references. Sketch infers a support and origin. Studio Spline looks for a point. Extrude has a curve rule and a separate body type. For an open wire without an offset, explicit Solid reports an error. Return to Inferred or Sheet. A fork needs an explicit curve choice.

**For a solid wall, use Offset.** Try the [same two legs as a sheet and as a wall](U21-PATHS.html#wall). Set End to 5 mm. With Offset → Total thickness, type 1 in Wall thickness. You should see one solid at 100 mm³. Its area including both caps is 250 mm². Symmetric takes the distance **per side**. Enter 0.5 mm there for the same width. Editing a plain sheet and choosing Total thickness switches to Solid. Switching back to None / Profile shift before accepting restores Sheet. Previous projects with uncapped offset sheets keep their saved choice. A line, a straight chain and a single arc support this open wall. A mixed line and arc or open spline can be extruded as a sheet without a wall.

**Choose a side at the bend.** In a fresh Extrude, use a rightward leg followed by an upward leg. Set the in-view End to 5 mm along +Z. Press Enter for the preview. Under **Offset → Two-Sided**, type **0** as Start offset, Tab, **1** as End offset, Tab. Enter in the dialog can accept Extrude. The wall goes outside the corner. **Reverse offset direction** moves it inside. The arrow still points up. [Compare the two previews](U21-PATHS.html#wall) or [filter the NXOpen results](U21-PATHS.html#nx-compare) to the two differences. The 1 mm outer wall is 105 mm³ and the inner wall is 95 mm³. A single reversal of path or arrow changes the side. Reversing both restores it.

**Change the proposed point.** [Compare the five point cues](U21-WALK.html#contacts). While placing a line, hold Shift for a horizontal or vertical segment or Alt for a free click. Toggle Snap in the sketch bar or right-click menu to compare the candidate before pressing Enter. Toggle Infer to review the relationship before keeping it. In Studio Spline, return from Frame by clicking the **Specify Points** target or editing Degree. To pick a center, use the snap toolbar or **Specify Points → … → Arc Center**. Use **… → Selection Options** to change the filter. Clicking the active row label again ends point placement. A deliberate Circle filter continues to exclude line midpoints.

**Check the fresh view.** The [illustrations](U21-WALK.html) show both coordinate systems to test overlapping picks. A new Model normally hides and collapses Absolute CSYS. Its sketch zoom follows the window size. Follow the named controls and type exact dimensions where needed. See the [new-model comparison](evidence/U21-new-model.json) for the separately measured window sizes.

## Start with the highlighted row

Open the command from a ribbon tab or Command Finder. Keep the model visible. A yellow row is waiting for input. The target on the right arms that row. The three dots open its selection options. Depending on the row you can choose a rule, object type, subtype, scope, priority or named reference. For a set of curves or faces, the **rule** determines which neighbors follow your pick. A **type filter** controls which objects qualify as the first pick.

1. Check the Work Part, scope and active row. A face of a component and the whole occurrence are different inputs.
2. Choose the rule **before** picking. After OK in Selection Options, look at the graphics bar. For example, Connected Curves can switch from the whole section row to Select Section Edges. The [input browser](SELECTION-REVIEW.html) names the destination for all 300 checked choices.
3. Hover and inspect the highlight. When a chooser appears, select the specific owner and member. Right-click a highlighted member for the operations supported by that collector. Empty space gives a different menu.
   - Pause over stacked geometry before clicking. In [QuickPick](U18.html), inspect the geometry icon and owner. Filter to circular edges to distinguish two bore rims. Type a literal part name, including `&` if present. Confirm the row and check the viewport highlight.
   - If the source is ambiguous, pick the intended object first or change the rule. Wait for the active yellow row to change before supplying another input. The three dots open details for that row.
4. Complete both ends of a bounded chain. During station replacement you may still see the previous preview. The incomplete station cannot be accepted. Check that the count and preview belong to the new selection before accepting. Show Result changes what you see. Cancel leaves the model unchanged.
5. To reuse an extruded sketch, right-click the extrusion in the Part Navigator and choose **Show Sketch** or use the sketch’s Show cell. Double-click a visible sketch to edit. Ctrl-click the timeline or Time Stamp to move history. Ctrl-click on names continues to select several rows. See [navigator controls and limitations](NAVIGATOR-INTERACTION.md).

The history bar and extra Ctrl gesture are Ascend NX shortcuts. Siemens documents the [Current Feature column](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654296/id654261/partnav_stnd_col_names.html). Exact keyboard, delayed-click and toolbar behavior still depend on the operator’s NX role.

## Regions and members

**Extrude and Revolve** can start before you choose the profile. For Region Boundary Curves, hover inside a visible closed profile in the Work Part. The outline and area help you distinguish a solid region from an opening. A Suggested profile is provisional. Selecting its name explicitly restricts the source. When several candidates overlap, resolve the choice before committing. Visible input geometry remains selectable through a translucent result.

| Decision | Try it | Expected result |
| --- | --- | --- |
| Region or whole section | [Choose a cell in Extrude](SELECTION-REVIEW.html?rule=region_pick#extrude/section). Draw a 40 × 24 mm plate divided at X = 16 mm. Add a 6 mm hole at (7, 12). Hover and click at (11, 8). | A 5 mm extrusion gives (16 × 24 − 9π) × 5 = 1,778.628 mm³. Choosing Complete Section releases the edge request. |
| Change one set | [Inspect the member menu](U13.html). In Sheet output, select a bent rail and a separate line with Connected. Right-click the middle edge and change just its group to Tangent. | The 2 mm sheet changes from 48 to 20 mm². Shift-click can remove one member. Check the resulting explicit edges before accepting. |
| Keep the picked side | On a second 40 × 24 mm plate divide at X = 19.9 mm. Pick (20, 6) and extrude 5 mm. Reopen, then move the divider. | At X = 20 the witness lies on an edge. At 20.1 it lies on the wrong side. Both changes are rejected. Moving to 19.8 gives 2,424 mm³. Undo returns 2,412 mm³ and center X = 29.95 mm. |
| Tangent or connected | On the [three-segment fixture](CURVE-INTERACTION.md#compare-six-commands-on-one-path), choose a rule, pick the first leg, then repeat with a different rule. Repick for each trial. | A 2 mm sheet has area 32, 64 or 88 mm² depending on whether one, two or all three segments are selected. Inspect the tangent angle and branch. |

The saved-side check applies to supported interior picks. Older files and hand-entered coordinates may have no saved witness. Repick the region to record it. A topology change can require a new pick. Switching between an edge request and a face, axis or direction must never silently accept a whole suggested sketch.

In Extrude and Revolve a pending section request clears the previous preview, handles and dimensions. This keeps short edges under the pointer available, including at high display scale. **Edit dimensions in view** stays at its previous setting and the dimensions return with a valid preview when enabled.

## Sections and guides

In Through Curves, Through Curve Mesh, Swept and Sweep Along Guide, use **Chain Between** for supported open paths spanning connected free-curve features. Check which field is active. Through Curve Mesh distinguishes the two crossing directions. Sweep Along Guide has one section and one guide. The multi-row commands also offer row operations. A right-click in a different row must leave the earlier selection alone.

- **Add** arms the next station. A valid selection adds its row. Select the first and last curve in order. A first middle-click can start another station and a repeat can advance the collector. Follow the highlighted row.
- **Replace Selected** keeps the row’s position while it waits. The highlighted pending row is unavailable for submission. A duplicate target leaves the old list in place. Cancel the replacement to retain the original.
- **Reverse** changes traversal within a row. Moving the row changes its order relative to the other stations. Inspect the order, seam and alignment before OK.

[Two bent sections](SELECTION-REVIEW.html?rule=Chain#through_curves/sections) use separate 12 mm legs and 6 mm returns at Z = 0 and 20 mm. The four parent features survive a native reopen. The expected sheet area is (12 + 6) × 20 = 360 mm². A different [replacement fixture](U14.html) moves one parallel 20 mm section from Y = −9 to −5 against another at zero. Its area changes from 180 to 100 mm².

A general mixture of solid edges from different bodies, ambiguous forks and periodic chains is outside the demonstrated case. The [curve comparison](CURVE-INTERACTION.md) covers per-command differences. Check [Siemens sources](../NX-SOURCES.md) for the reference settings and [surface audit](NX-SURFACE-AUDIT.md) for unmeasured options.

## Faces and edges

| Tool | Where to click | What to check |
| --- | --- | --- |
| [Thicken](SELECTION-REVIEW.html?rule=Tangent%20faces#thicken/wall) | When several candidates exist and nothing was preselected, choose a face or a sheet explicitly. On a folded sheet, select Tangent Faces and click one coplanar patch. | One list entry shows Tangent faces (2). The graphics bar counts two faces and excludes the sharp return. A 2 mm wall gives 200 mm³. Review faces to inspect the set. A duplicate is rejected. |
| [Law Extension](SELECTION-REVIEW.html?rule=Loop#law_extension/target) | Use the top of a 20 × 10 mm block with a 4 mm bore. Set Type to Vector (ABS Z) and Length Law to Constant at 3 mm. With Edge Loop, select the top face and the bore rim. Use **Remove Last Pick**, switch to [Outer Loop of Face](SELECTION-REVIEW.html?rule=Perimeter#law_extension/target) and choose that top face again. | A 3 mm vector extension gives 12π mm² on the inner rim or 180 mm² on the exterior. Base selections share one owner. Review the curve direction separately from the reference vector. |
| [Edge Blend](SELECTION-REVIEW.html#fillet/edges) and [Chamfer](SELECTION-REVIEW.html?rule=Tangent#chamfer/edges) | Keep Tangent active and pick the outside run and the bore rim. Right-click the rim and choose **Edit Selection → Single Curve** for its group. Changing the main rule affects every group. | The tested chamfer kept the two rules after reopen. A second rounded corner grew the exterior to five edges. Moving the bore beyond its saved reference was rejected. An explicitly excluded edge must stay excluded. |
| [Extend Sheet](SELECTION-REVIEW.html?rule=Connected#extend_sheet/edges) | Select a free edge. Try the seam between two joined 10 mm squares. Then select Connected on the boundary. | One side gave 250 mm². The attempted seam kept the last good preview. The six free sides gave 500 mm². |
| [Extract Geometry](SELECTION-REVIEW.html?rule=Connected%20faces#extract_geometry/face) | Collect connected faces of a bored block. Right-click the bottom face and change that collection to a single face. | Seven faces gave 2,331.947 mm². Keeping the bottom face gave 571.726 mm². Mixed sets can resolve to explicit members, so inspect parent edits. |
| [Move Face](SELECTION-REVIEW.html?rule=Equal%20radius#move_face/face), Pull Face and Offset Region | On the two-bore example, compare Coaxial Faces with Equal Radius. | One axis selects one bore. Matching radii can select both. Recheck split imported cylinders separately. |

## Edit the selected path

Use [Composite Curve](U18.html) on three connected lines of 8, 6 and 6 mm. Start with one edge and right-click a highlighted member. **Edit Selection** offers rules appropriate for that member. **Feature Curves** uses the entire three-edge feature. A branch can stop **Connected** before any geometry changes.

Shift-click the last 6 mm segment. The retained path measures 14 mm. The menu at a delayed pick can also offer the whole collection. Check the ordered list before OK. Show Result protects the preview while you inspect it. To change the path, leave result review. Removing a middle segment may require a replacement before the path is valid.

After reopening a native copy, edit the parent. The [recorded example](evidence/U18-composite.json) changed to 15 mm. The next change removed a necessary reference and was rejected. A saved explicit list can have different grouping from the original interactive collection.

## Choose a start on closed sections

- In [Through Curve Mesh](U19.html), use an open crossing rail already in the wrap. Reverse a mismatched rail before setting **Origin rail**. Pick on the original curve. Reopen and check its name. Use the dialog and navigator to identify the origin when the rails share one color. A multi-edge rail is unsupported for this wrap.
- In **Swept**, select a closed section and enter a start in **Seam %**. Move the row, then confirm the value still belongs to the intended section. The two-ring test at 25% produced 4,188.790 mm³. In this example changing the seam alters the solid, while choosing a different mesh origin preserves its volume.
- In [Extend Sheet](U20.html), select a free side of the sewn pair. An internal seam leaves the preview unchanged. Use Show Result, type 6 for Distance and press Enter. Click Show Result again to return to input. Move the panel if it hides the navigator. The automatic label moves away from the rim when space allows. Your own label position takes priority.

## Assembly checks

The Assembly Navigator shows occurrences and the Work Part. Constraint Navigator shows mates in the active scope. Part Navigator shows the feature history of the part you are editing. Switching the Work Part preserves the displayed assembly.

[Follow the Guide example](U17.html). Move Pin-L off the plate. Select its axis and a cylindrical wall for Coaxial, then seat its shoulder using Touch. Two freedoms remain after Coaxial and one after Touch. Lock rotation to remove the last one. Unlock it and use Mirror Component with Reuse. Map the axis to Right bore and keep the contact on Plate top. The two occurrences share a pin definition. With the plate active, changing HalfSpacing from 35 to 40 mm moves both pins. Native save retains all four mates. See [script and exact selections](check_mirrored_pins.py).

Use [STEP](../EXCHANGE.md) for geometry and product structure. Save a native project to retain editable features, formulas and constraints. The [UR10e check](evidence/U21-robot.json) exercises a model’s inverse kinematics with three targets. It says nothing about a physical robot’s accuracy, collision avoidance or safe motion.

## Repeat the examples

On a prepared Windows checkout with Python 3.10 or later, open a terminal at the project root and run the [example checker](replay_selection.py).

```powershell
python -IB -X utf8 docs/usability/check_part_flow.py
python -IB -X utf8 docs/usability/check_new_model.py
python -IB -X utf8 docs/usability/check_new_model.py --typed
python -IB -X utf8 docs/usability/check_new_model.py --chain
python -IB -X utf8 docs/usability/check_new_model.py --contacts
python -IB -X utf8 docs/usability/check_offset_reference.py
python -IB -X utf8 docs/usability/check_spline_reference.py
python -IB -X utf8 docs/usability/replay_selection.py --display
```

The [part checker](check_part_flow.py) draws the part at three scales. It tests a canceled selection before using the independent line, reopens the native file separately, moves the datum, rejects an ambiguous parent edit and checks the two STEP sheets. The [spline checker](check_spline_reference.py) compares the actual CAD curves against the [measured reference](U21-SPLINES.html). Neither requires NX.

To make a set of editable practice files, run `python -IB -X utf8 docs/usability/make_practice.py "<part-walk-folder>"` with the folder printed by the **part** checker. Use a new part run if you previously created its Practice folder. Open **Practice → Read me.html**. The [installed check](evidence/U21-practice.json) used eight independent native stages and one AP242 example. File selection and STEP report confirmation were automated.

The selection replay creates a fresh folder under `.runtime/checks`. The default six reports cover history, section picks, surface and edge intent, [Composite Curve](check_rail.py), [wrapped networks and Swept](check_network.py) and mirrored pins. The rail opens in a separate process. The optional `--display` adds QuickPick and pointer checks plus two layout comparisons, one offscreen and one with hidden Windows widgets. Expect **Matched 9 reports on the recorded build** on the measured source. A different source fingerprint is reported separately. These comparisons use synthetic parts and isolated profiles.

## What to report

Use the [review form](U21.html#feedback-title). Give the tool and ribbon tab, yellow input, rule, filter, Work Part, first unexpected click and expected highlight. For an icon or placement problem, add the theme, language and Windows scale. Responses are saved locally. No private CAD file is required.
