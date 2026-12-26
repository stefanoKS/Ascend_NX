# Organize and rename a part

[Try the Guide assembly](../../examples/Open%20Guide.cmd) · [Grouping tests](../../tests/history_edits/test_groups.py) · [Window interactions](../../tests/history_edits/test_group_panel.py)

## Rename selected rows

Double-click **Plate-1** in the Assembly Navigator. Expand **Locating holes** in the Part Navigator. Ctrl-click **Left bore** and **Right bore**. Press **F2** and choose **Number**. Enter `Mounting bore ` including the trailing space. Start at 1, step by 1 and leave minimum digits at 2. Check the two names and choose OK. Both names change in one undo step. Changing the name leaves the feature ID and all references intact.

![Numbering two selected holes while Guide stays displayed](../evidence/group-numbering.png)

Use **Prefix and suffix** to keep the existing names or **Replace** for case-sensitive text substitution. Preview order follows the work part data, with reference datums first and modeling features in calculation order. One selected item uses simple Rename. In the Assembly Navigator, choose immediate children of the current work part. The occurrence labels change and the shared component definition keeps its name. The panel rejects empty or excessively long names and ambiguous batch results.

## Create a group

Ctrl-select features in the Part Navigator, press **Ctrl+G**, enter a name and check membership. Search filters the list and leaves the checked state intact. A group can contain other groups. Each member belongs to at most one immediate group. Select a group alone and choose **Edit** to change it. Select two groups and press **Ctrl+G** to put them under a new parent. Ungroup releases one level. Deleting a group releases its members. Deleting the last member removes an empty group.

| Choice | What to expect |
| --- | --- |
| Floating | Preserve calculation order. Members can be separated in history. This is the default for existing and new projects. |
| Timestamped | Move the members together while preserving internal order. Required inputs move before the group where possible. The preview lists affected positions. If a member requires an intervening child of another member, include that child or use Floating. |
| Earlier or Later | Move a consecutive group by one timeline position. A move that separates timestamped members or crosses a required input fails. |
| [Edit Dimensions](INTEGRATED.md#edit-several-features-together) | Stage changes to driving dimensions across nested members. Search across features and commit once. |
| Suppress / Resume | Group suppression covers nested members. On resume, earlier manual choices, formula-driven conditions, nested groups and rollback state still apply. Review dependencies outside the group in the preview. |
| Properties | Set a group name, hide the outputs or explicitly assign a color to member features. Color changes replace prior member colors and can be undone. |
| Visibility | Toggle or isolate all displayed members in the work part. These changes affect the current view. |
| Reference Sets | Choose a group in the member list to follow future membership edits. After ungrouping, an existing set retains the released members. |
| Pattern Feature or Pattern Body | Start from the group's selected modeling features or final bodies. Check the proposed seeds and input body. The pattern stores the selected feature IDs. Later membership changes do not rewrite its selection. |

Groups containing reference datums stay floating. Use view visibility for those groups. Use **Body Group** to collect eligible solid outputs with body-specific validation. A group cannot contain itself or its ancestors. No membership operation duplicates a solid, creates a component or transfers it to another part.

## Navigate the history

Drag the sidebar divider or use Left and Right when it has focus. Double-click the divider to reset the width. Right-click the column header to choose visible fields, **Time Stamp Order** and **Show Timeline**. The name stays visible. Show changes visibility, Now makes a feature current and Suppress changes the model. Dragging the timeline rebuilds once on release. The final arrow returns to the end of history. See the [navigator review](../usability/U5.html).

## Preview the effects of suppression

Select the [Point Set example](POINT-SETS.md) centerline and choose **Suppress**. The preview lists the Point Set and the bolt holes as **Will suppress**. The plate remains visible. Clear **Include dependent features** to see whether the source can be suppressed alone. If a live dependent requires it, the command prevents acceptance. Cancel keeps all three active.

![The two dependent features in the suppression preview](../evidence/dependent-preview.png)

Previously inactive features appear under **Stays off**. The preview follows local dependencies, including features outside a selected group. Resume restores the affected chain subject to independent suppression, formula and rollback decisions. Unresolved external links or assembly constraints can still prevent an edit. Undo restores all changes from an accepted preview together. See the [timeline checks](../../tests/accept_modeling/test_timeline.py).

## Reference and compatibility

The installed NX 2406 public metadata for Features.FeatureGroup documents conversion between floating and timestamped groups, member editing and optional consecutive order. The [NX Open group methods](https://www.ugapi.com/doc/nxopen/a02831.html) and [Siemens design organization overview](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-design-organization/) informed the workflow. This implementation uses the native Ascend NX dependency graph. Older native projects with flat groups load as floating. Save a copy before editing with an older application build. Nested membership requires this reader, and STEP exchanges the resulting geometry and product structure only.

## Related work

Before suppressing a group, review later features that consume it. A group can supply current outputs to [Move Object](MOVE-OBJECT.md). To compare complete saved model states, use [Project Revisions](REVISIONS.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
