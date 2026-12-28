# U5 and U9 · Navigators and viewport shortcuts

**U16 confirmation.** [Four positions on the two-bore plate](evidence/U16-history.json) were retested on the integrated source. [Replay](check_history.py) widens the sidebar by 80 px, shows the Time Stamp column, clicks history, reopens at the first bore and restores the consumed outline for direct sketch edit. See the [screenshots](U16.html). The [U21 plate replay](evidence/U21-history.json) matched the four positions and sketch recovery after Extrude. In the [two-sheet exercise](U21-WALK.html#en-17), click the dash under **Show** beside Sketch 1, then click blank space. Ctrl-click **Now** on the sketch and then on the final extrusion. The history changes from 4/4 to 1/4 and back to 4/4.

**26 December 2026 · Focused interaction checks passed.** The Assembly Navigator lists component occurrences. The Part Navigator lists features belonging to the Work Part. The Constraint Navigator lists relationships between components. All three share one graphics view. A part can contain geometry, component occurrences and constraints. An assembly can contain unconstrained components. Siemens describes the three navigators and assembly hierarchy in [NX 12 for Engineering Design, §6.3](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=131).

## How to use this build

1. Drag the divider at the right of the navigator. The same divider works with the resource bar unpinned. Double-click to reset. Keyboard users can focus the divider and press Left or Right. Width, selected columns, chronological order and timeline visibility stay in the local profile.
2. Right-click the header of any navigator to change columns. The name column stays visible. In Part Navigator, **Time Stamp Order** switches between model history and groups by result. Explicit feature groups stay intact. **Show Timeline** controls the bar under the tree.
3. In Part Navigator, **Show** changes visibility. **Now** makes a feature current. **Suppress** changes the model. Review affected children before accepting a parent suppression. Drag the timeline, then release to regenerate once. Use the final arrow to restore the end of history. Earlier suppression choices survive rollback, save and reopen. Siemens describes the original suppression behavior in [§2.3, Part Navigator](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=27) and the newer visibility behavior in [Show/Hide from Part Navigator](https://community.sw.siemens.com/s/article/design-show-hide-from-part-navigator).
4. Click **Assembly Navigator** on the left. Expand the assembly, then select an occurrence. Repeated sibling names have an ordinal. Right-click **Show Constraints of Component**, or use the button below the tree. The same command is available from the graphics view, command search and Assembly ribbon. Siemens documents these entry points in [Designcenter NX assembly constraints](https://blogs.sw.siemens.com/designcenter/designcenter-nx-tips-tricks-assembly-constraints/).
5. Select a relation to highlight its participants. Inspect the exact reference markers and the line joining them. Use **Show All Constraints** to return to the Work Part list. For nested occurrences, **Make Parent Work Part** is an explicit choice before editing. The displayed root stays in view. The Work Part's **Constraints** folder also contains its assembly relations.

## U9 · Jump through history and bring a sketch back

### Move the current feature

1. Open **Part Navigator**. Right-click the header and enable **Now**, **Time Stamp** and **Show Timeline** as needed. **Time Stamp Order** restores the modeling sequence when the tree is grouped by result.
2. Click a cell in **Now**, or right-click a feature and choose **Make Current Feature**. The arrow identifies the current feature. Later features remain in the tree as rolled back. Use **Roll Forward** to reach the end, retaining earlier suppression choices.
3. Click the bar at the desired time stamp. Drag to preview a different number, then release for one regeneration and one undo step. **Escape** cancels a drag and returns the thumb to the current feature. The arrow keys step through features when the bar has focus.
4. **Ctrl+click** also jumps on the bar, **Now** or **Time Stamp**. **Ctrl+click** on names still selects multiple features. Finish or cancel an open edit before moving the history position. A press made during an edit has no effect if released after the edit closes. Changing the Work Part or model revision during a drag also cancels the jump. The native project retains the last confirmed position.

Siemens documents the clickable Current Feature column in [NX 2406 Part Navigator columns](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654296/id654261/partnav_stnd_col_names.html). Ascend labels it **Now**. The clickable slider and Ctrl shortcuts are Ascend choices requested for this workflow. These sources do not establish an identical NX key binding.

### Show a section after Extrude or Revolve

1. Find the sketch row. A dash in **Show** indicates hidden geometry. Click the dash to show the sketch, or right-click its name and choose **Show**. Click its eye or choose **Hide** to hide it again. The solid stays in place.
2. Alternatively, right-click the consuming feature and choose **Show Sketch**. When more than one direct sketch supplies inputs, **Show Sketches** reveals them together in one undo step. The [NX 2406 feature menu](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654296/id654326/partnav_mb3_popup_selection.html) describes Show/Hide and Show Parents. Ascend's shortcut is narrower. It follows direct sketch references, without exposing unrelated parent bodies or distant ancestors.
3. The Work Part's shown section is drawn over the result. Hover to highlight the outline. Double-click it to edit. Use **Curves** to limit a click to curves. Use **QuickPick** or a solid, edge or face filter to reach overlapping geometry. A section cut clips the overlay and its pick targets together.
4. Undo and redo the eye change. Save and reopen the native project to retain it. A definition shared by several components shows the sketch in all eligible occurrences. Only the Work Part's sketch gets priority over its solid. A hidden layer, hidden parent, isolated view, suppression or rollback can still exclude it. Restore those conditions first. **Immediate Hide** remains temporary and **Show All** clears temporary masks.

Older projects continue to omit consumed sections by default. An explicit Show stores the optional `show_consumed` switch on the native sketch. Earlier readers can ignore this display switch. The [display path](../../src/ui/viewport/section_display.py) reads retained geometry without modifying the feature's shape or its list of product outputs. Showing a sketch does not add it to normal STEP exports.

### U9 evidence

The initial three pointer cases exposed two failures. Clicking the center of a five-feature bar missed the third feature. A consumed sketch had a visible eye even though the scene omitted it. A later overlap check caught the nearer solid winning the double-click. The [original ten focused tests](../../tests/integration/test_history_pointer.py) passed in **8.972 seconds** after correction. They use real Qt mouse events and small synthetic parts, including a nested section, Revolve, Through Curves, a repeated component and an occluding body. The checks include pixel sampling, clipping, filters, editing and cancellation, reorder, invalid input, undo, redo and native reopen. The wider run passed **150 tests in 87.175 seconds**, including those ten.

```powershell
.\run.cmd test tests.integration.test_history_pointer tests.integration.test_navigator_interaction tests.integration.test_part_navigator tests.history_edits.test_history_ui tests.history_edits.test_history_edits tests.history_edits.test_groups tests.history_edits.test_group_panel tests.integration.test_view_shortcuts tests.integration.test_selection_filters tests.integration.test_quickpick_preferences tests.accept_assembly.test_display tests.display.test_display tests.accept_modeling.test_sections tests.extents.test_section_intent tests.integration.test_rotation_reference tests.integration.test_see_thru tests.sketch_workflow.test_interactions tests.command_windows.test_appearance
```

The check after widening the Time Stamp heading passed **30 tests in 29.624 seconds** using the four modules below. A further review found that releasing a held press after Escape could roll back the model. Three added regressions cover cancelling a drag, releasing a blocked press after an editor closes, and changing the model during a drag. The expanded run passed **33 tests in 31.803 seconds**, including all 13 history and sketch pointer cases. The runs overlap and use an isolated Windows offscreen session with FreeCAD 26.3. Live NX comparison and release acceptance remain separate. U5 results below refer to the earlier build.

```powershell
.\run.cmd test tests.integration.test_history_pointer tests.integration.test_navigator_interaction tests.integration.test_part_navigator tests.command_windows.test_appearance
```

## Constraint Navigator

On the Resource Bar, choose **Constraint Navigator** and right-click the first column heading to change grouping or columns. The grouping and visible columns stay in the local profile. Click a column heading to sort ascending, click again for descending and a third time to restore the original order. Name, component and type searches work alongside the status and type filters. **Show All Constraints** clears the filters and selection scope. These controls leave the feature history unchanged. See [Siemens’ Constraint Navigator overview](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/id1267687/id1267736.html) and [its step-by-step inspection example](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/id1267687/id1267739.html).

| Header choice | What the tree shows |
|---|---|
| Group by Constraints | The default list has one row per constraint. Expand a row to see its participants. |
| Group by Constraint Status | Folders show Error, Warning, Info and OK counts. Ascend flags redundant or inactive constraints as warnings and suppressed constraints as information. Invalid edits are rejected before commit, so a failed preview does not create an error row. |
| Group by Components | Expand either participant to reach the same constraint. Editing or suppressing either copy changes the one underlying record. Unconstrained components appear when filters allow them. |
| Group by Component Status | The current solver supplies remaining degrees of freedom. Fixed, unloaded and suppressed cases are distinguished. These are local solver states. A support path alone does not establish full constraint. |
| Group by Inherited and Group by Component Level | Ascend can list the owning assembly and its immediate children. It does not yet support NX positioning overrides. A nested component's own relations remain in its parent assembly. |

The [NX 2406 grouping guide](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/id1267687/id1267738.html) explains positioning overrides. The [NX 2406 column reference](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/id1267687/id1267737.html) distinguishes a driving input from a driven value. Ascend shows both cylindrical coordinates and their limits when present. Hinge and slide followers show solved motion and a driven indicator. Component rows can show Layer. A direction to fixed geometry appears on relations under a component when the network provides an unambiguous direction. Loaded and Alerts use the actual local assembly state. Creation and modification dates, Teamcenter revision, arrangement-specific flags and inheritance metadata are unavailable.

The follow-up run passed **47 tests in 30.070 seconds**, including [six new checks](../../tests/integration/test_constraint_navigator.py) for real header clicks, duplicate branch selection, edit and suppression, sorting, filters, limits, nested ownership, Japanese labels and native reopen.

```powershell
.\run.cmd test tests.integration.test_constraint_navigator tests.integration.test_navigator_interaction tests.mate_options.test_review tests.mate_options.test_review_ui tests.mate_options.test_cylindrical tests.mate_options.test_cylindrical_ui tests.command_windows.test_appearance
```

## Mouse and display comparison

The Siemens-hosted guide covers [selection, middle-button rotation and contextual menus](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=22) and [held right-button commands and combined buttons](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=23). The following table records Ascend behavior. The precise shortcuts and command positions vary across NX versions.

| Target | Left click and double-click | Right click or hold | Middle button and visual feedback |
|---|---|---|---|
| Empty graphics area | Clear the selection. Double-click fits the model when enabled. | Click for Refresh, Fit, Zoom, Pan, Rotate, orientation, display styles, selection filters and creation tools. Hold for the view wheel. | Drag to orbit. Hold over geometry to mark a pivot. Shift-drag pans and Ctrl-drag zooms. Press middle first, then right or left, for pan or zoom. |
| Feature in the view | Select its visible result. Double-click opens editing. An imported supported face can offer a driving dimension. | The menu binds to the pointed object. Choose Edit, visibility, isolation or a history action. A hold offers the feature wheel. Opening and dismissing a menu leaves the model unchanged. | With no command, a click has no effect. Lock Rotations blocks orbit while retaining pan and zoom. |
| Component in the view | Select the occurrence. Double-click its geometry to work in that occurrence. | Show Constraints of Component filters to direct relations. A hold on an immediate component offers assembly commands. | View navigation stays active. Matching relations show named markers on the participating geometry. |
| Part Navigator | Click the name for selection and dependency colors. Double-click a sketch to edit directly in its plane. Click Show, Now or Suppress for the distinct operations above. | Right-click the row for Edit, Make Current Feature, suppression or organization actions. Right-click the header for columns and timeline options. | Scrolling moves the tree. No special middle-click command is assigned to a row. |
| Assembly Navigator | Click an occurrence. Double-click or click its Work Part cell to change the edit target. | Right-click a component for constraints and component operations. The parent owns nested edits. | The active Work Part is bold. Visibility changes leave the placement intact. |
| Constraint Navigator | Click a row to locate the pair. Double-click to edit when its owner is the Work Part. | Right-click for Edit, Related Constraints, Suppress or Unsuppress. Filtering leaves the native graph intact. | Solved, redundant, inactive and suppressed states come from the existing assembly review logic. Suppressed relations lose their markers. |
| Active command | Left click supplies inputs through that command's selection filters. | Sketch and curve tools can supply their own menus. In Sketch, Finish Sketch and Cancel Sketch remain available. | A normal middle click advances a collector or accepts eligible work. Ctrl+middle can Apply. Destructive changes requiring review keep explicit confirmation. |

## Evidence and limits

The installed NX 2406 public managed reference `NXBIN/managed/NXOpen.xml` identifies `Features.Feature.MakeCurrentFeature`, `Timestamp`, `Suppressed` and collection suppression methods. These names establish the operations. They do not specify the exact navigator artwork or every default column. No NX session was opened or changed.

The timeline starts at the first modeling feature. Independent reference datums and assembly relations are outside that sequence. The slider, separate Show and Suppress columns, ordinal labels and result grouping are Ascend interaction choices. The compact wheel, menu ordering, status set and marker graphics have no pixel-level NX comparison. The release-specific NX menu inventory, Teamcenter read-only state, alternate mouse profiles and every NX shortcut remain unverified. The joint tests use a synthetic repeated component and a nested assembly. No vendor model or STEP feature-history claim is involved.

The following focused command passed **28 tests** in the private Windows offscreen profile with FreeCAD 26.3.0, OCCT 8.0.2, Python 3.13.18 and PySide6 6.11.3.

```powershell
.\run.cmd test tests.integration.test_navigator_interaction tests.integration.test_part_navigator tests.integration.test_navigation tests.command_windows.test_resources
```

[Ten U5 tests](../../tests/integration/test_navigator_interaction.py) exercise Qt clicks, drags, menu choices, invalid and stale edits, cancellation, native reopen, work ownership, constraint markers and undo. [Part Navigator](../../tests/integration/test_part_navigator.py), [navigation](../../tests/integration/test_navigation.py) and [resources](../../tests/command_windows/test_resources.py) cover existing workflows. The broader integration run flagged compact Assembly ribbon access to Mirror Component at 1366 px. The lead tracks this separately. No full release gate is claimed here.
