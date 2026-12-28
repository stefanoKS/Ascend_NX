# Datum settings and curve placement

## Select a displayed datum

In a millimeter **Model**, start **Home → Datum Plane**. **Inferred** is first. Activate **Select Object** and click the displayed **Datum CSYS → XY plane**. Check the highlight and owner, type 5 in **Distance** under **At Distance**, then click **OK**. Use the navigator to select an overlapping ABS reference by name. Switching to a named construction method is still available. [Compare the actual view and placement](../usability/U21-WALK.html#en-01).

## Place a plane along a curve

1. Create a rail from X = 0 to X = 80 mm. Open **Datum Plane → Normal to curve** and select the rail. Use the target for a view pick or the three dots for more selection choices.
2. Choose **Distance**, select **From end** and enter **12 mm**. The plane origin is X = 68 mm. Its normal follows the tangent. **Reverse direction** changes orientation. **From end** changes the reference for the measured distance.
3. Choose **Through point** to set the station with a selected point on the curve. **Distance from point** shifts the station. Use the closest-point option for an eligible off-curve point. Check the preview before committing.
4. Drag the orange point to adjust the station. An out-of-range distance such as 81 mm blocks OK on this segment. Cancel restores the part.

The [U7 review](../usability/U7.html) shows the menu icons and the two placement examples. The [curve interaction guide](../usability/CURVE-INTERACTION.md) lists supported orientations and selection limits. The [U8 actions](../usability/evidence/U8-actions.json) include 97 reference, geometry and WCS combinations opened and cancelled.

## Earlier M0 revision 2

[Open the example](../../examples/Open%20example.cmd) · [Run a blank part](../../run.cmd) · [View the M0 test log and option index](../evidence/datum-settings.json)

The **Modeling** tab has separate commands for creating a derived plane and changing the placement of an existing datum. All of them keep the current part, camera and selection context. Ctrl+K also searches the individual construction methods.

## Automatic placement

Open **Home → Datum CSYS** or **Move WCS**. Automatic starts on. Drag the orange center in a plane parallel to the screen. Snap places it at the exact 3D location of a visible point or CSYS origin. A snap records a displacement. Choose a reference-based construction method to keep the position linked. Hold Ctrl to bypass snapping. Drag a colored arrow along its local axis or the matching arc grip to rotate. Hold Shift for whole part units or 5° steps.

Click a grip to type an exact local increment or an expression. The center exposes all three increments. **Back** discards the last pending step and **Reset** clears this set of moves. Clear Automatic for single-field handles. Apply or OK commits the sequence in one transaction for a datum. Reopen it to change individual Position steps (64 per feature). The working coordinate system stays session-local.

![Seven-grip control with the Automatic option enabled](../evidence/dynamic-csys.png)

The layout follows the [Siemens Community description of Dynamic CSYS](https://community.sw.siemens.com/s/question/0D54O000068UblpSAC/how-can-i-change-the-rotation-axis-to-make-a-dinamic-rotation-of-a-model-inside-an-assembly-in-the-nx12). The NX 2406 API reference also describes dynamic offsets. The activation defaults and modifier keys are Ascend NX choices. A live comparison remains open.

## Try it on the example

**Offset a plane.** Select Top and choose Modeling → Offset plane. Set Distance to 14 mm and Number of planes to 3. Preview three planes at absolute Z = 31, 45 and 59 mm. Reverse offset side moves them to 3, −11 and −25 mm. Reverse normal changes their facing direction independently. One Apply creates the set and one Undo removes it. While associative, editing the first plane changes the pitch of the other instances. The series limit is 100 per operation. The base and first instance must remain parallel.

![Three planes spaced 14 mm apart](../evidence/datum-offset.png)

**Create an angled plane.** Select Top and choose Modeling → At angle. Expand Fixture A and pick its X axis. Enter 35 degrees or drag the orange control on the dial. Enter 6 mm for Additional offset. The plane rotates around the actual line through (100, 20, 5), including its displacement from that line. The additional distance follows the rotated plane normal. Reverse rotation, Reverse additional offset and Reverse normal each control a different part of the result. With all three off the preview origin is approximately (110.324, 20, 19.7447) mm. Parallel and Perpendicular relations use a line parallel to the source plane and place the result through that line.

![Selecting a pivot, angle and additional offset](../evidence/datum-angle.png)

**Rotate or move Top itself.** Select Top and click Rotate datum. Pick a local, absolute or referenced axis. Enter a signed angle or drag the orange grip. Use + Translate to append a distance along another axis. Steps execute in order. Each local axis is evaluated at its step. Remove deletes an individual positioning step in the preview. The original feature ID survives the edit. A selected CSYS child belongs to its owning CSYS. Use a new derived plane to move just one support independently.

![Editing a plane's local rotation without recreating it](../evidence/datum-rotate.png)

**Change size without changing support.** Select a datum plane and choose Resize plane. Drag a corner or side handle, or edit width, height and local center. Turn off Resize symmetrically to hold the opposite edge. Reset size uses the application default of 80 × 60 mm centered on the support. An edge-on plane must be reoriented before resizing. Grid pitch of zero hides the grid. View → Datum grid exposes origin, orientation, major interval, subdivisions, labels, origin symbol, line styles, widths, colors and top display. A CSYS can show grids on selected principal planes.

## Method map

Counts refer to selectable methods in this build. They do not count distinct Siemens commands. The complete method names appear in the [machine-readable record](../evidence/datum-settings.json).

| Editor | Methods | Options in this build |
| --- | ---: | --- |
| Datum Plane | 19 | Principal or WCS plane, offset and dependent instances, midplane, alternate bisectors, rotation, three points, parallel through point, point and normal, normal to segment, axis plus point, coplanar axes, perpendicular relations, coincident, equation, view and fixed placement |
| Datum Axis | 13 | Two points, point and direction, principal or frozen WCS axis, two-plane intersection, normal, parallel, two reference directions, perpendicular foot, rotation, offset, existing and fixed. Separate start and end display lengths and a reverse switch |
| Datum CSYS | 13 | Offset and angles, three points, two directions from coordinates or a picked origin, captured WCS, rotation around a line, plane with projected origin and direction, three planes, copy, view, move origin, directional offset and fixed. Display scale starts at 1.25 |
| Datum Point | 17 | Absolute or relative coordinates, captured WCS, mirror, existing, percentage between points, rectangular, vector, cylindrical and spherical offsets, rotation, three types of intersection, two projections, station along an axis and fixed |
| WCS | 12 | Move and rotate, align to CSYS or plane, reset, external-axis rotation, set origin, change one direction, three points, origin and two directions, view, local rotation and directional offset |

- **Infer** accepts one to three references, suggests compatible methods and lists missing inputs. Choose a method and press Use picks. The normal construction controls remain available, including alternate solutions. Geometry validation still applies.
- **Point placement** offers Pick XY in view at current Z. The cursor is projected into the selected coordinate frame. Between points allows percentages outside 0–100. Spherical offsets use longitude from positive X and colatitude from positive Z.
- **Associative** keeps expressions and references live. Clear it to store the evaluated placement without its original geometry parents. Fixed placement on an existing datum captures its current committed position, including previous rotations and reversals. View-derived methods and fixed WCS captures also stay put after a camera or WCS change. Save WCS creates a persistent CSYS. A session WCS move never relocates existing geometry.
- **CSYS orientation** offers six ordered direction pairs, direction flips, twelve fixed-parent rotation sequences, and translation before or after rotation. A rotated-first offset uses the rotated basis. Three planes define the intersection and the first two normals set the primary and secondary directions. Plane equations use Ax + By + Cz = D in ABS or a captured WCS.
- **Dragging** changes the corresponding numeric input, including replacing any expression in that input. Enter a named expression to retain a driven value. Focus an offset or angle component to select that handle. A dial seen edge-on uses a face-on control. An end-on distance uses vertical motion. Cancel discards pending changes.
- **Native files** use GPT_NX/M0/2 in an FCStd container. The reader upgrades original M0/1 input defaults in memory and validates stored placements and parent links. Use Save As to leave an older project readable by the original build. The original reader cannot open revision 2. Undo history and the session WCS reset on reopen.

## NX comparison and limits

The reference audit used the installed NX 2406.1700 public API descriptions under `NXBIN/managed/NXOpen.xml`, WCS menu entries in `UGII/menus/ug_main.men` and the display default in `UGII/ug_modeling.dpx`. It examined DatumPlaneBuilder, PlaneTypes, Plane, DatumAxisBuilder, DatumCsysBuilder, Point, OffsetCollection, XformCollection and WCS. These interfaces document capabilities. They do not establish exact dialog layouts, entitlement or operator defaults. NX was not launched. No Siemens assets or runtime code were imported.

The [Siemens coordinate-system explanation](https://community.sw.siemens.com/s/article/understanding-the-coordinate-systems-in-nx) and [Siemens-hosted engineering guide](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=68) informed the distinction between working coordinates, datums and derived references. Secondary NX 2212 summaries helped check [plane options](https://nx.xcelerator.us/docs/feature-design/datum-plane-dialog-box), [axes](https://nx.xcelerator.us/docs/feature-design/datum-axis-dialog-box), [CSYS](https://nx.xcelerator.us/docs/feature-design/datum-csys-dialog-box), [resizing](https://nx.xcelerator.us/docs/feature-design/size-and-resize-datum-planes) and [grid settings](https://nx.xcelerator.us/docs/feature-design/datum-plane-grid-options). Ordered motions, the full sequence selector, input limits and inference suggestions are application design decisions.

**Outside this historical datum-only test** are tangency to curved faces, axes of cylindrical or revolved faces, curve stations and Frenet frames, spline and surface points, edge and arc snaps, grid sections through bodies and cross-part links. The complete NX snap engine, every dialog preference and live UI parity remain unverified. Ambiguous constructions such as skew axes defining a single plane are rejected. Very distant, near-parallel intersections can lose precision. The plane intersection calculation rejects measured support residuals above 0.000001 mm.

## Verification

The Windows x64 build used the [pinned FreeCAD and PySide6 runtime](../../runtime/README.md). One lead and three subagents covered the NX option audit and grids, geometry and drag controls, independent verification, and integration. All **85 tests passed in 26.781 seconds** on the reference PC. Windows hidden-window launch checks also opened the example and an original M0 project. The first command below discovers the suite in the current folder, so its count changes as the program grows. The remaining commands target the original datum checks. See [M0](../M0.md) for the earlier 35-test acceptance run and [the integrated workflow](INTEGRATED.md) for subsequent face and curve support.

```powershell
.\run.cmd test
.\run.cmd test tests.independent.test_mode_sweep
.\run.cmd test tests.independent.test_settings tests.test_extended
.\run.cmd --smoke-test --example
```

The [Qt sweep](../../tests/independent/test_mode_sweep.py) checks preview, OK, re-edit, Cancel and native reopen for 62 methods in a 67-object document, plus position and orientation expectations for all 12 WCS modes. The [independent settings checks](../../tests/independent/test_settings.py) verify external pivots, both rotation signs, motion dependencies, invalid inputs and fixed copies. The [gesture and file tests](../../tests/test_extended.py) include actual Qt drag events, inference, XY cursor placement, linked series, old schema migration, blank edits and undo. [Analytic geometry](../../tests/test_constructions.py), [handle projections](../../tests/test_manipulator.py) and [grid rendering](../../tests/test_grid.py) have dedicated checks. The sweep verifies operation and persistence. It does not establish numerical equivalence to NX for every combination.
