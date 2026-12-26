# Cylindrical Joint

26 December 2026 · [Assembly comparison](ASSEMBLY-OPTIONS.md) · [Command evidence](evidence/U5-assembly-options.json)

## Operator check

Open **Assembly → Position → Assembly Constraints → Joints → Cylindrical Joint**. Siemens places the [corresponding command](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/xid1601726/xid1601730.html) under Assemblies → Position → Joints and Couplers. The installed public NX 2406 reference also identifies `NXOpen.Positioning.Constraint.Type.Cylindrical`.

1. Left-click the piston wall, then its circular rim. The first row captures the axis. The second uses the rim's center. Repeat those two clicks on the housing. Numbered arrows show the directions. Reverse the second vector if necessary.
2. For a named datum, open the three-dot chooser on each row. Select an axis, then an on-axis point or Axis Origin. Right-click a pick row to clear it. Clearing a vector also clears its associated center.
3. Leave both values unchecked to allow axial travel and spin. Check Distance or Angle to drive that coordinate using a value, unit or expression. The two drives are independent. With no other constraints, either drive leaves one freedom and both together leave none.
4. Set optional lower and upper limits separately. Test a 5–20 mm stroke and a −15° to 10° turn. At either stop, travel back into the interval remains possible. A driving value beyond its limits blocks acceptance. A requested Move Component pose outside a limit fails without changing the saved assembly.
5. **Delay Position Update** keeps the saved position visible until Apply or OK. Cancel discards the preview. Apply creates one relation and clears the four pick rows for the next pair. Edit that relation to change or release a drive.

The [Cylindrical dialog](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/xid2246292/xid2246299.html) and [limits documentation](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/assemblies/id666286/id666351/xid1185486.html) establish the vector and point pairs, independent values and stops, and delayed positioning. The exact click sequence, three-dot reference list, right-click reset and arrow styling above describe Ascend. No live NX comparison was run.

## Geometry and persistence

The [solver](../../src/assembly/solver.py) uses one relation with independent signed distance and angular coordinates. The [coordinate model](../../src/assembly/constraints/cylindrical.py) evaluates expressions in millimetres and radians. The UI uses document length units and degrees. Axial travel measures the first center from the second along the second vector. The signed angle measures the first frame's X direction from the second frame’s X direction about that vector. The [panel](../../src/ui/commands/assembly/cylindrical_task.py) displays the solved pose, so an equivalent angle may appear in the −180° to 180° range.

Existing Hinge, Slide and Coaxial records retain their meanings. In the new `Cylindrical` record, missing `distance` or `angle` leaves that coordinate free. Optional `_minimum` and `_maximum` fields bound it. Equal bounds lock it. `local2` and `remote2` select explicit centers, otherwise the corresponding vector origin is used. Native save preserves these inputs. STEP provides geometry for new picks and transfers the solved placement.

| Boundary | Current behavior |
|---|---|
| Rotation | Two angular stops can span a branch such as 170° to 195° up to one revolution. A single stop on a free angle uses signed principal orientation. There is no accumulated turn counter. |
| Picking | Each point must lie on its vector. A circular rim must resolve unambiguously. Separate center picks, datum axes, cylindrical or conical faces, circular rims and straight edges are supported. |
| Mirroring | Two generated hands retain signed travel. Clocking reverses and the negated angular limits exchange ends. Where signs cannot be established for a reused or externally mapped pair, add signed settings after placement. |
| Arrangements | Capture retains existing drive values. Limits remain shared. Restoring a saved drive into a joint with a different drive selection requires an explicit arrangement update. |
| Scope | Joint Driver and mechanism couplers retain their earlier inputs. Multi-turn tracking, coupled cylindrical drives, live hardware operation and measured NX interoperability were outside these checks. |

## Reproduction

The pinned [Windows runtime](../../runtime/README.md) used FreeCAD 26.3.0 build 20261203, Python 3.13.18, Qt and PySide6 6.11.3, and OCCT 8.0.2. The isolated regression below passed **79 tests in 31.411 s**. The [eight new model tests](../../tests/mate_options/test_cylindrical.py) and [four new UI tests](../../tests/mate_options/test_cylindrical_ui.py) cover driving, stops, conflicts, undo and redo, a closed constraint group, native reopen, mirroring, four viewport picks, delayed display, cancellation, Apply, editing and imported STEP wall and rim selection.

```powershell
.\run.cmd test tests.mate_options.test_cylindrical tests.mate_options.test_cylindrical_ui tests.mate_options.test_values tests.mate_options.test_review tests.mate_options.test_review_ui tests.mate_options.test_step_refs tests.accept_moves.test_arrangement_values tests.mirror_options.test_hands tests.accept_assembly.test_mates tests.accept_assembly.test_variants tests.command_windows.test_pick_options
```
