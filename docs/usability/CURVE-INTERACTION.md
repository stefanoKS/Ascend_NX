# U7 · Curve interaction review

26 December 2026 · [U7 design review](U7.html) · [Gate order](GATES.md) · [Command comparison](COMMAND-REVIEW.html) · [Current evidence](../../STATUS.md)

This review covers modeling Studio Spline, six commands that take curves as inputs and the placement of datums along a curve. [Sketch Spline and Spline by Poles](SKETCH-INTERACTION.md#choosing-a-construction-method) use the active sketch plane in the same workspace. Ascend runs the checks without an NX license, library or exported NX session.

## Reference evidence

- Siemens describes the [NX design workspace and modeling resources](https://www.siemens.com/en-us/products/designcenter/cad-software/new-user/). The linked [NX Interface](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.nx_interface/xid664040) page returned a shell without usable command illustrations in this check.
- Siemens explains why the exact contact point matters in [How NX manages G1 tangency for Studio Splines](https://community.sw.siemens.com/s/article/How-NX-manages-spline-G1-tangency). Ascend uses the selected start or end of an open supporting edge. A user explicitly requests continuity.
- Siemens illustrates the individual, connected, tangent and grouped curve choices in [Delete Curves](https://blogs.sw.siemens.com/designcenter/nx-design-tips-tricks-delete-curve/). That article establishes a selection pattern. The command-specific subsets below reflect which inputs Ascend can preserve.
- The public NX 2406 articles on [selection intent](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/selecting_objects/xid1852418/uiu_selection_intent_ov.html), [Composite Curve](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651596/id651976/ext_cur_op.html) and [Studio Spline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/xid863171/id651566/id653696/sspline_options_dialog.html) now give specific option descriptions. See the [command audit](NX-SURFACE-AUDIT.md) for source links and remaining differences.
- Read-only comparison with the installed NX 2406 public NXOpen XML covered `Features.StudioSplineBuilderEx`, `Features.GeometricConstraintData`, `Features.CompositeCurveBuilder` and `ScRuleFactory`. These document the two spline construction methods, endpoint derivative data, join and direction options, and curve chain, tangent, feature and group selection rules. The API does not establish precise menu placement, gestures or click counts.

## What the operator can try

Counts below start with the command already open. A pick means one left click on an unambiguous visible object. Opening a closed list and selecting a choice normally adds two clicks. Right-click opens a menu without submitting a point or changing the path. The counts describe Ascend. No live Siemens NX click-through was performed.

| Command | Input and useful comparison | Visible result and recovery |
| --- | --- | --- |
| Studio Spline | Opening creates zero points. Click twice to preview an open curve, then click OK once to commit. Choose a G level in Start or End and click once near the intended support endpoint. Add the opposite point with a further click. Either endpoint may be placed first. | Numbered grips, square locked points and G labels identify the constrained end. Right-click a point for its available conditions, remove or edit a free point, or switch the curvature comb. Right-click empty space for Add Point Here. Ctrl+right-click also offers command actions. Cancel removes the preview and grips. |
| Composite Curve | Single Curve takes one pick per segment. Connected Curves and Tangent Curves expand one seed. Chain Between takes two ordered picks, with Reverse available. Feature Curves, Curves in Group, Face Edges and Outer Loop of Face each take one pick. | The floating Curve Rule bar counts inputs. Highlighted source edges and path vertices show intent. Right-click offers the same rules, removal, clearing and review. Shift-click removes a segment. The back button removes the last batch. Show Result switches to the proposed curve. Reordering and per-row reversal remain available. |
| Divide Curve | Pick one edge with Single Curve, or select the complete wire with Feature Curves. The selection row also clears the current source. | A 20 × 12 mm rectangle yielded a 20 mm edge or a 64 mm perimeter. Stations appear as markers. Clearing the required support disables approval. |
| Bridge Curve | Pick a start edge, then one whole curve as the end. Each support maintains its own rule. | After the first pick the other curve input becomes active. Direction, station, tangent controls and independent end orders continue to work. Editing restored the edge reference and the other whole curve. |
| Swept | Select one sketch edge as a section, activate Guides and select a whole guide feature. | A 20 mm edge swept along a 24 mm guide gave 480 mm². The ordered rows and retained edge reference survived a native reopen. |
| Through Curves | Switch from a whole sketch to Single Curve, then pick two opposite edges of that sketch in order. | The 20 × 12 mm example gave 240 mm². Moving the second row upward reversed the two saved edge references while retaining the area. |
| Through Curve Mesh | Pick two opposite edges as primary curves and two crossing edges as guides. Each input has its own selector. | Reusing a primary edge as a crossing rail was rejected. The fitted example gave 240 mm². Select Input highlighted the two active rails and Show Result cleared the source marks. |

The same choices are available through the shared picker while the corresponding selection row is active.

## Picking and checking the result

- **Studio Spline.** In Curve, open Studio Spline and verify that the table is empty. Left-click three positions. Drag the middle grip and inspect its coordinates in the selected movement frame. With **View** movement, a drag can change more than one part coordinate. Right-click the middle point, then dismiss the menu. The point count and coordinates should remain unchanged. Reopen the menu and remove the middle point. The two endpoints should remain. Use **Add Point Here** on empty space to add a point deliberately.
- **Composite Curve.** Create three connected lines of lengths 16, 16 and 12 mm, with the second line drawn in the opposite direction. Use **Connected Curves** on the first line. Confirm all three highlights, then Shift-click the last segment. Switch to **Single Curve** and pick it again. Review orientation or reverse an individual row as needed. **Show Result** should clear the source highlights and show an open curve 44 mm long. **Select Input** returns to picking. **Remove Last Pick** removes the last accepted batch, which can contain several segments.
- **Labels and appearance.** Toggle Japanese and dark appearance with either command active. Check the prompts, point menu, rule name, input count, coordinates and preview. The selected rule and references must survive. In Japanese, **連結曲線** is Connected Curves and **最後の選択を解除** removes the last pick. **開いた曲線** describes an open result. User-entered part names, coordinates and expressions stay unchanged.

The [event checks](../../tests/sketch_workflow/test_sketch_appearance.py) use Qt mouse and keyboard events on synthetic geometry. Offscreen checks of the Studio Spline grip also distinguished a left drag from a right drag. The latter showed a menu without changing the point coordinates. The [pointer comparison](NX-CLICK-AUDIT.md) lists open timing and device questions.

## Curve selection options

Click the three dots once on a curve input, select a rule, then adjust the options for that rule. OK accepts the settings. A subsequent left click picks geometry. Cancel discards the staged rule and settings. In the small-window test the four Composite Curve options and action row stayed inside the dialog with the application sized to 1024 × 640.

| Input | Rule scope |
| --- | --- |
| Composite Curve | **Single Curve**, **Connected Curves**, **Tangent Curves**, **Chain Between**, **Feature Curves**, **Curves in Group**, **Face Edges** and **Outer Loop of Face**. Chain Between requires a start and end. Face Edges can encounter several loops. Choose the outer loop explicitly when the inner boundaries are unwanted. |
| Divide Curve and Bridge Curve | **Single Curve** identifies an edge. **Feature Curves** identifies the entire supported curve or wire. Each Bridge input keeps its own choice. |
| Swept, Through Curves and Through Curve Mesh | Use **Single Curve** or **Feature Curves** on the active section or guide row. A selection supplies one station. Build a composite path first when that station needs several connected pieces. |

The active input determines the choices. Face and region rules for other operations are documented in the [selection review](SELECTION-OPTIONS.md).

| Option | Availability and observed behavior |
| --- | --- |
| Tangent Angle (Degrees) | Tangent Curves in Composite Curve, Extract Geometry, Edge Blend and Chamfer. The allowed range is 0–90°. A reversed line at 2.86° joined at 3° and stayed out at 2°. The existing default is about 0.0081°. |
| Chain within Feature | Connected or tangent selections in Composite Curve. A seed on an independent curve stops at the end of its owning feature. An edge on a modeled body already stays within that feature output. This does not infer which earlier operation originally generated each edge. |
| Follow Fillet | Connected or tangent selections in Composite Curve. A fork with one tangential circular arc follows the arc and a unique tangent continuation. Two eligible arcs require an individual selection. Fitted, approximately circular splines receive no arc preference. |
| Boundary Edges Only | Connected or tangent selections in Composite Curve and Extract Geometry. Only the picked sheet rim participates. Shared edges between adjacent faces and solid edges are ineligible. A hole stays separate from the outer loop. The Extract Geometry hover preview and accepted geometry both contained six edges for the two-face example. |

Composite Curve and Extract Geometry apply settings to future picks. A change of extraction rule starts a fresh list. Custom tangent angles in Edge Blend and Chamfer expand the current seed rows before commit. The resulting explicit edge rows reopen as Single Curve. The ordinary default tangent rule keeps its live growth behavior. The custom tolerance and chain choices are temporary selection aids. They do not become editable feature parameters. A moved or split edge whose stored reference cannot be resolved needs reselection.

Stop at Intersection remains unavailable. Supporting it requires exact interior splits against visible geometry and a persistent way to reference a partial edge. A branch at a shared endpoint cannot stand in for such a split.

## Geometry, persistence and limits

| Studio Spline choice | What the geometry holds |
| --- | --- |
| Free | Position comes from the entered point, with no extra end derivative. |
| Direction | An axis sets the endpoint tangent direction. |
| G0 · Position | The endpoint follows the chosen neighboring curve endpoint. The tangent remains free. |
| G1 · Tangent | The oriented unit tangent is matched at that same point. |
| G2 · Curvature | The arc-length second derivative is matched as well. |
| G3 · Curvature derivative | The third arc-length derivative is also matched. Automatic degree is at least four. A lower explicit degree is rejected. |

The solver uses the same oriented derivative evaluation as Bridge. On circular supports, the test independently checked the signed third derivative divided by speed cubed against the negative unit tangent divided by radius squared. It repeated the measurement after a support radius edit and tangent reversal. A screen label alone cannot establish continuity.

End matching applies to open through-point splines. Periodic and weighted pole definitions keep their own controls. The user can switch the contact end explicitly. Studio Spline does not reproduce the complete NX inference, knot-matching, geometry projection or movement-tool set. A closed supporting edge has no unique end for this workflow.

Composite chain selection traverses visible earlier curve geometry in the Work Part. Solid and sheet picks stay on their exact topological support. Ambiguous forks and disconnected group or face boundaries are rejected. Select a shorter chain or a single loop to resolve them. Native features store ordered owners, individual edge references and reversals. A future new curve is never silently added by replaying an old connected selection.

## Datums on a curve

The [original datum prerequisite](../M0.md) used no curves. The [later station cases](../../tests/command_windows/test_datum_curve.py) cover a single exact trimmed edge. The [method inventory](evidence/U8-methods-options.json) records individual construction choices and gaps.

1. Make a straight line along +X from 0 to 80 mm. Open **Datum Plane** and choose **Normal to curve** from the illustrated method list. Select the edge. The corresponding choices for Point, Axis and Datum CSYS are **Along curve**, **Curve tangent** and **Normal to curve**. When creating a new datum, picking an eligible curve can also switch to the corresponding method. An existing feature retains its original type.
2. Choose **Distance** and **From end**, then enter `12 mm`. The origin should be X = 68 mm. The default plane normal follows the tangent, +X. **From end** changes the measuring end. **Reverse direction** changes orientation. An out-of-range distance such as 81 mm must disable acceptance and remove the invalid grip.
3. With a literal value, drag the orange point. Right-click the grip to switch between arc length, percentage of arc length, parameter and percentage of parameter while retaining the physical position. **Fraction** in the panel accepts 0 to 1 along the trimmed length. A raw parameter uses the edge's own domain. Half of a nonuniform parameter span may differ from half of the trimmed length. If the position is driven by a formula or named value, edit that expression directly.
4. Pick a point on the line at X = 54 mm. **Through point** locates the station on the edge. Set **Distance from point** to `-4 mm` for X = 50 mm. Positive offsets follow increasing curve parameter. **Nearest point** can use an off-curve point with a unique projection. For an associative datum, moving the original point to X = 34 mm moves the station to X = 30 mm. Verify undo and native reopen. Clearing **Associative** at creation instead captures a fixed frame.
5. Check **Tangent**, **Normal** and **Binormal** on a curved support. For a plane, also inspect **Normal to vector**, **Parallel to vector**, **Through axis** and **Relative to object** with appropriate references. In a curve-based CSYS, **Use curve normal for X** requires nonzero curvature. A straight segment has no unique Frenet normal. A point on the axis of a full circle has no unique nearest station. Reject these ambiguous cases and retain the last valid model.

**Limits.** A station belongs to one selected edge. Automatic travel across several trimmed edges remains outside this check. Relative to object currently uses a plane. Recheck alternate solutions, reversed or replaced supports, ambiguous projected picks and direction controls against the operator's installed NX role. See the [operator acceptance cases](../ACCEPTANCE.md#operator-review-checks) for the expected coordinates.

## Reproduction

**Original focused run on 26 December 2026** — 172 tests across 24 modules passed in 104.664 seconds. This included 23 new cases in the three linked interaction suites. No test was skipped. The original command appears first below. The second command covers the additional station and appearance cases. Refer to [project status](../../STATUS.md) for the integrated application evidence.

Use the [pinned runtime](../TECHNOLOGY.md#what-is-in-the-stack) and the test launcher's isolated profile. The focused checks use FreeCAD 26.3.0, OCCT 8.0.2, CPython 3.13.18, PySide6 6.11.3, NumPy 2.5.3 and SciPy 1.18.1. No additional dependencies were installed.

```powershell
.\run.cmd test tests.curve_inputs.test_curve_interaction tests.curve_inputs.test_path_intent tests.curve_inputs.test_curve_modifiers tests.curve_inputs.test_studio tests.curve_inputs.test_studio_ui tests.curve_inputs.test_composite tests.curve_inputs.test_division tests.curve_inputs.test_bridge tests.curve_inputs.test_bridge_ui tests.sweep_options.test_swept_ui tests.sweep_options.test_through_ui tests.sweep_options.test_network_ui tests.sweep_options.test_t17 tests.selection_rules.test_active_selection tests.selection_rules.test_box tests.selection_rules.test_extraction tests.selection_rules.test_profiles tests.selection_rules.test_sweep_regions tests.selection_rules.test_topology tests.command_windows.test_pick_options tests.edge_details.test_base_edges tests.edge_details.test_edge_ui tests.edge_details.test_edges tests.detailing.test_extraction_ui
.\run.cmd test tests.command_windows.test_datum_curve tests.sketch_workflow.test_sketch_appearance
```

The [interaction cases](../../tests/curve_inputs/test_curve_interaction.py) exercise real Qt pointer events and menus. The [path cases](../../tests/curve_inputs/test_path_intent.py) combine real picks and direct selection of exact feature or edge identifiers. The [modifier cases](../../tests/curve_inputs/test_curve_modifiers.py) check staged options, explicit references and preview agreement. The suites include invalid selections and native persistence checks. Visual correspondence on a licensed NX workstation, imported vendor geometry and independent STEP interoperability remain outside these tests.

## Next check and owner input

After the pause, compare the location of the G selectors, the handling of a fork, the station grip and the visibility of the floating rule bar on the operator's normal monitor. Check compact layouts and both languages. Record the command name, intended endpoint or station, and first click that differs from the preferred NX workflow. The [U8 review](U8.html) tracks remaining option comparisons. No input is needed during the pause.
