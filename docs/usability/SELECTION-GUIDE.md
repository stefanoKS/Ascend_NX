# Selecting geometry in Ascend NX

26 December 2026 · [Interactive examples](SELECTION-REVIEW.html) · [All commands](U20-COMMANDS.html) · [Review gates](index.html) · [Verification](../VALIDATION.md)

The guide offers 14 worked examples under specific tool and rule combinations. Try [overlap filtering](SELECTION-REVIEW.html?rule=Single#composite/sections), [one feature as a path](SELECTION-REVIEW.html?rule=Feature#composite/sections), [the origin guide](SELECTION-REVIEW.html?rule=Connected#curve_mesh/guides), [a seam on a closed section](SELECTION-REVIEW.html?rule=Connected#swept/sections) or [one free edge](SELECTION-REVIEW.html?rule=Single#extend_sheet/edges). Each card links to its review. The circle filter example is a preselection exercise. The options available inside an active tool can be narrower.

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

Use [STEP](../EXCHANGE.md) for geometry and product structure. Save a native project to retain editable features, formulas and constraints. The [UR10e check](evidence/U20-robot.json) exercises a model’s inverse kinematics with three targets. It says nothing about a physical robot’s accuracy, collision avoidance or safe motion.

## Repeat the examples

On a prepared Windows checkout with Python 3.10 or later, open a terminal at the project root and run the [example checker](replay_selection.py).

```powershell
python -IB -X utf8 docs/usability/replay_selection.py --display
```

The checker creates a fresh folder under `.runtime/checks`. The default six reports cover history, section picks, surface and edge intent, [Composite Curve](check_rail.py), [wrapped networks and Swept](check_network.py) and mirrored pins. The rail opens in a separate process. The optional `--display` adds QuickPick and pointer checks plus two layout comparisons, one offscreen and one with hidden Windows widgets. Expect **Matched 9 reports on the recorded build** on the measured source. A different source fingerprint is reported separately. These comparisons use synthetic parts and isolated profiles.

## What to report

Use the [review form](U20.html#feedback-title). Give the tool and ribbon tab, yellow input, rule, filter, Work Part, first unexpected click and expected highlight. For an icon or placement problem, add the theme, language and Windows scale. Responses are saved locally. No private CAD file is required.
