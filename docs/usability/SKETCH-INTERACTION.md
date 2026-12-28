# Sketch interaction review

## U21 placement and drawing

[U21 review](U21.html) · [Reproduce the part](SELECTION-GUIDE.md#from-a-datum-to-two-sheets) · [Placement and return](../../tests/sketch_workflow/test_sketch_session.py) · [Tangent cases](../../tests/sketch_workflow/test_tangent_snap.py)

**New sketch.** Select a support before or after starting Sketch. Inferred accepts a datum, planar face or coordinate system. A whole CSYS supplies XY. Check the horizontal or vertical reference. Use Specify Point or Use Work Part Origin if the inferred origin is unsuitable. A chosen face corner provides local offsets. Recheck the origin if that corner later moves. Press OK to end placement and enter the canvas. The command window no longer stays open over the drawing.

**Tangent.** With Line, approach a circle from either side or start at its rim and move out. Check the marker before accepting. Alt permits free placement. A deliberate ordinary rim contact remains a different constraint. The two external solutions for a 10 mm radius and a start 20 mm from its center have coordinates (5, ±√75) in the test frame. The regression also checks common tangents, arcs, radius changes, locked inputs and rejected picks.

**Override a suggestion.** In Line, hold Shift to lock a horizontal or vertical stroke and click or press Enter. Release Shift to restore automatic inference. Alt bypasses snapping for a free click. In the active preview, changing Snap from the bottom bar or the right-click menu recomputes the proposed point without moving the mouse. Infer controls whether to keep a relationship automatically. A typed length remains locked. Shift-click in a selection list or on a selected curve outside the drawing tool still removes a member.

**Finish.** The camera returns to its earlier orientation. Check the datum patches and sketch before using Fit. Showing a consumed sketch after extrusion is separate from restoring the drawing view. If a second tool opened Sketch, Finish restores its inputs and Cancel restores any pending pick. Refer to the [Manual placement dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850134/xid2291122.html) and [Automatic placement dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850134/xid1931583.html) for the two Siemens options. The U21 sequence uses the owner’s explicit OK step.

## Earlier U6 comparison

[U6 design review](U6.html) · [Operator checks](../ACCEPTANCE.md#operator-review-checks) · [Command comparison](COMMAND-REVIEW.html) · [Current evidence](../../STATUS.md)

The [23-command inventory](evidence/U6-sketch-options.json) records the controls, the closest verified NXOpen entry and the remaining differences. The original focused Windows run on 26 December 2026 passed **130 tests** under an isolated Qt profile. That result predates the additional appearance checks below. It did not include a live Siemens comparison or NX file interchange.

## Try the workflow

1. Draw a rectangle, finish the sketch and double-click the saved feature in the Part Navigator or double-click its visible sketch curve. The sketch becomes active immediately. The view faces the sketch plane and fits that sketch even when unrelated solids are far away. A bottom strip shows the edit target, remaining degrees of freedom, constraints, grid, Finish and Cancel. Open **Sketch parameters** to change the support or origin. [Siemens documents opening saved sketches by double-click](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849551/xid1856439.html).
2. Double-click the width callout and enter a new value. The value stays in the field while typing. Press Enter to solve and update the sketch. Esc or a focus change restores an unaccepted edit. Invalid input keeps the prior geometry. Finish Sketch or Ctrl+Q commits the sketch and returns to the previous view or the calling feature. Cancel discards the pending edit. [Siemens describes entering and locking values](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/sketcher/id187541/sk_input_box.html).
3. Start **Arc** and pick two endpoints. Move the pointer to preview the arc, then pick a point on it. Cross either circular marker to treat the existing second pick as the through point and the next pick as the endpoint. The marker switch preserves both positions. A dimension locked to the second endpoint must first be removed with Back. [Siemens describes the marker and both pick orders](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849734/xid1849970.html).
4. In the Arc menu select **Center and endpoints**, choose the direction, then pick the center. Enter a radius or diameter and starting angle. Tab moves between fields. After placing the start point, use F6 to switch between end angle, sweep angle and end coordinates. A named sweep such as `Turn = 40 deg` stays editable when it crosses zero. Choose **Two endpoints and radius** to select a minor or major arc explicitly.
5. Open **Constraints** from the ribbon, the sketch strip or the viewport shortcut menu. Select Parallel and pick two distinct lines. With automatic progression on, the second valid pick creates the relation. With it off, choose Pick for each input and then Add. Use **Sketch Navigator** to inspect or suppress it. The navigator groups dimensions under Relations, with separate Curves, Refs and Issues views. [Siemens describes automatic selection progression](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/sketcher/id969617/xid385594/xid385324.html) and [navigation between sketch objects](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/).
6. Start **Spline** or **Pole spline**. Both commands wait for coordinates or picks. Select Free, G0 position, G1 tangent, G2 curvature or G3 curvature rate independently for the start and end. For a join, pick a single existing endpoint. Move to see a disposable curve, then double-click the last point, middle-click or choose End open. Edit coordinates in Sketch parameters and choose Use values. Ambiguous or incompatible joins leave the pending input available for correction. [Siemens describes both construction methods and endpoint controls](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849737/xid1850009.html).

## Choosing a construction method

Use the arrow next to the ribbon tool to see the method icons. The strip in the view shows the active method and the next values to enter. Choose the method before picking points. Changing it resets the unfinished picks.

| Tool | Available choices | Check before accepting |
| --- | --- | --- |
| Arc | Start, end, point on arc. Start, through, end. Center and endpoints clockwise or counterclockwise. Two endpoints and radius. Tangent to previous line. | Check which point is the endpoint. For a center arc, verify the start angle and direction. For a radius arc, select the minor or major solution. Tangent continuation needs a preceding line. |
| Circle | Center with diameter or radius, or three points on the circle. | Use F6 to change the size input after choosing a center. Three distinct non-collinear points are required for the other method. |
| Rectangle | Opposite corners, center and corner, or three points for an angled rectangle. | Confirm the center or first corner stays in the intended place. The first two points of the angled method define the first side. |
| Sketch spline | Through points or by poles, with independent end conditions on compatible open geometry. | Opening the tool creates no points. Check the indicated support and the solved join after accepting. For the 3D curve command see [Studio Spline](CURVE-INTERACTION.md#geometry-persistence-and-limits). |

**Dimension entry.** While placing a line, pick its start, enter `Trace = 24 mm` and an angle of `20`, then press Enter. The cursor preview may move during placement. For an existing dimension, type the entire replacement value in the callout or parameter field. The accepted shape must remain unchanged until Enter. Right-click an eligible curve and choose **Dimension here** for a new driving dimension. Use **Reference** for a measurement. Dragging a dimension label changes its placement. Dragging a free endpoint changes the sketch preview subject to its constraints.

## Mouse and display checks

| Gesture or setting | Checked behavior in Ascend NX |
| --- | --- |
| Left-click and hover | Place a point or select the requested reference. The cursor and highlight indicate a compatible target. Dimension boxes move out of the way during reference picking. Overlapping references require an explicit choice. |
| Left double-click | A saved sketch enters the editing session. Inside the session, double-clicking an eligible curve starts Rapid Dimension. During open path construction it completes the path without duplicating the last pick. |
| Right-click in Profile | After the first line, switch the next segment between a line and a tangent arc. A provides the same switch. A right-click alone adds no segment. |
| Right-click elsewhere | Contextual entries include editing the hit element, dimensioning, placement methods, constraints, Sketch Navigator, grid and axes, Finish and Cancel. A pending path also offers Back or End open. |
| Left drag and right drag | A left drag can move a free point. In the observed sketch case, pressing and dragging the right button brought up the shortcut menu without moving the point. Dismiss the menu to continue. Test the physical mouse profile separately. |
| Middle-click | A stationary click while drawing an unlocked, independent line toggles Chain. During point-list entry it ends an open path. The Profile and Chain interactions follow [Siemens sketch and profile examples](https://blogs.sw.siemens.com/designcenter/sketch-and-profile-creation/). |
| Esc, Tab and F6 | Esc exits the current pick, chain, quick edit or dimension draft first. Tab advances between entry fields. F6 cycles compatible coordinate, size or dimension types. |
| Sketch appearance | A grid follows the active plane, with adaptive spacing in document units. An explicit datum grid takes precedence and retains its origin and rotation. Grid visibility preserves picks. Optional adaptive snapping is separate from visibility. X and Y arrows can be hidden independently. |
| Preview and status | Dashed curves preview pending geometry. A dotted polygon shows spline poles. Movable sketch geometry uses brown, fully constrained geometry uses black, and selected or failing items have separate highlights. See [Siemens sketch creation guidance](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-creating-sketch/). |

The grid spacing, menu grouping and colors are Ascend design choices. NXOpen documents `SketchDragGeometryBuilder.SnapToGridOffset`. This establishes a snapping facility, without establishing the default grid appearance. The installed NX 2406 managed reference also identifies `SketchArcBuilder` start, through and end points, locked radius and full-circle properties. The [Siemens NX 2406 index](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1851843/xid1851946.html) distinguishes Sketch from Legacy Sketcher. The command table uses the current Sketch book and general Grid Preferences. The value-entry and automatic-progression links above describe Legacy Sketcher. Current [Make commands](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850317/xid1859282.html) distinguish moving and stationary objects and offer a dialog when the operator chooses the command first. Ascend uses one ordered collector per relation.

## Labels, appearance and repeated edits

1. Start a line and pick the first point. Enter a named length. Use **日本語** and **Dark** or **ダーク** at the upper right. Check the prompt, input mode, units, locks and the current length. The expression, point and active command must survive both switches. Return with **English** and **Light**.
2. In Japanese, place the first two arc points. The reused radius field should say **入力して固定** when empty. The prompt should identify the third point and marker action. Open **Sketch parameters** and inspect the unfinished-pick message. Check that the menu artwork and disabled controls remain readable.
3. Narrow the main window and drag the navigator divider. The input strip can wrap. The sketch strip should still expose constraints, Finish and Cancel. The [window review](U5.html) covers the active command window, title-bar switches and local display preferences.
4. Finish a rectangle, then reopen it twice from the view and twice from Part Navigator, alternating Finish and Cancel. Check that only one sketch session appears each time and only accepted changes persist. Recheck in a nested section to confirm return to the caller.

The [language and appearance cases](../../tests/sketch_workflow/test_sketch_appearance.py) cover named input, reused placeholders, construction menu icons, spline choices and curve selection. The compact offscreen exercise kept the two strips separate at 1366 × 768, 1160 × 720 and 1024 × 700. Some painted view annotations and technical diagnostics can still appear in English. User-entered names and expressions keep their original text. Physical monitor scaling and comparison with the operator's NX role remain open.

## Native records and limits

The existing native schema now accepts `curvature` and `curvature_rate` endpoint relations and the angular dimension `sweep`. No file-version number changed. Legacy smooth joins and radius-only arcs retain their original records and lengths through rebuild, undo, redo and reopen. **Older readers may reject projects containing any of these new record types.** Keep a pre-edit copy for rollback, or remove the new relations and sweep drivers with the current reader before saving a separate copy. Removing those drivers changes design intent.

Continuity uses regular, open planar endpoints. Line and arc derivatives are analytic. Spline and rational conic derivatives come from the exact Open CASCADE curve, normalized by arc length. G3 matches the rate of change of signed curvature after matching position, tangent and curvature. Tests include reversed parameter directions, an independent circular reference, a fixed straight support and unsupported pairs. A line and finite circular arc cannot match curvature. A closed spline has no free endpoint. These cases report a reason and retain the prior sketch.

The live spline preview displays the unconstrained interpolant. Continuity is solved at acceptance. Interior handles, arbitrary spline degree, face constraints, external boundary coverage, grouped automatic constraints, and all NX solver variants still need direct comparison. The three-point circle stores a native center and diameter. Its construction points guide placement. For a named dimension, use the center-and-size method or dimension the resulting circle.

## Command reference

Each command ID links to the closest verified Siemens page. Polyline uses the related line-chain example. Axes and Grid link to related manual placement and grid preferences guidance. The exact toggle controls remain unverified. The [inventory](evidence/U6-sketch-options.json) marks corresponding differences.

| Command | Siemens topic |
| --- | --- |
| [sketch](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850134/xid1931583.html) | Create Sketch On Plane dialog box (Automatic) |
| [finish_sketch](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850134/xid1849563.html) | Finish |
| [cancel_sketch](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850134/xid1849563.html) | Finish |
| [sketch_profile](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849722/xid1849945.html) | Profile dialog box |
| [line](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849735/xid1849974.html) | Line dialog box |
| [rectangle](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849723/xid1849947.html) | Rectangle dialog box |
| [circle](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849733/xid1849972.html) | Circle dialog box |
| [arc](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849734/xid1849970.html) | Arc dialog box |
| [slot](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid2249737/xid2252557.html) | Slot dialog box |
| [polyline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849735/xid1849975.html) | Close a profile with lines |
| [spline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849737/xid1850009.html) | Spline dialog box |
| [quick_trim](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1904655/xid1849797/xid1850054.html) | Trim dialog box |
| [quick_extend](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1904655/xid1849868/xid1850060.html) | Extend dialog box |
| [sketch_point](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849736/xid1849751.html) | Sketch Point |
| [polygon](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849739/xid1850014.html) | Polygon dialog box |
| [sketch_ellipse](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849740/xid1850016.html) | Ellipse dialog box |
| [pole_spline](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849737/xid1849752.html) | Spline |
| [sketch_conic](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1849553/xid1849741/xid1850030.html) | Conic dialog box |
| [sketch_constraints](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850317/xid1859282.html) | Make commands dialog |
| [rapid_dimension](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849551/xid1856437.html) | Creating dimensions |
| [sketch_navigator](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid2249720/xid2290830.html) | Sketch Navigator tabs |
| [sketch_axes](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/xid1849545/xid1849716/xid1850134/xid2291122.html) | Create Sketch On Plane dialog box (Manual) |
| [sketch_grid](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/customizing_nx/id1358586/id1358646/prf_wrkpln_grid_t.html) | Grid Preferences dialog box |

## Reproduction and next review

For later reproduction, use the project root and the [pinned Windows runtime](../../runtime/README.md). The original focused suite passed in 84.199 seconds using FreeCAD 26.3.0 build 20261203, Python 3.13.18, PySide and Qt 6.11.3, Open CASCADE 8.0.2, NumPy 2.5.3 and SciPy 1.18.1. The second command covers subsequent language and appearance changes. No new dependencies are required.

```powershell
.\run.cmd test tests.sketch_workflow.test_interactions tests.sketch_workflow.test_continuity tests.test_sketch_ui tests.sketch_workflow.test_canvas_entry tests.sketch_workflow.test_live tests.sketch_workflow.test_profiles tests.sketch_workflow.test_names tests.sketch_workflow.test_quick tests.accept_sketch.test_panel tests.accept_sketch.test_relations tests.accept_sketch.test_geometry tests.accept_sketch.test_edit tests.sketch_workflow.test_sweep
.\run.cmd test tests.sketch_workflow.test_sketch_appearance tests.command_windows.test_appearance
```

The [event tests](../../tests/sketch_workflow/test_interactions.py), [endpoint tests](../../tests/sketch_workflow/test_continuity.py) and [sweep tests](../../tests/sketch_workflow/test_sweep.py) add 25 cases. They use synthetic geometry, actual Qt input events, rendered grid comparisons, native shape measurements and persistence checks.

**Next review.** After the pause, compare the same picks with an NX 2406 desktop session. Check compact-screen placement at the operator's scaling, overlapping selections, label readability, spline handles and return from a nested section. The most useful feedback is the first unexpected pick or label. The current defaults are a visible grid and End angle for a center arc. Record whether Sweep would be preferable. No input is needed during the pause.
