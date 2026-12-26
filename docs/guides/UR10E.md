# UR10e assembly and tool positioning

[Design review](../usability/B1.html) · [Measured results](../usability/evidence/B1.json) · [AP242 export](../usability/evidence/B1-step.json) · [NX import](../usability/evidence/B1-nx.json) · [Assembly edits](ASSEMBLY-EDITS.md)

This is the second verification after the [base command review](../usability/B0.html). The exact model was measured on the owner's PC. The public example uses simple shapes and is suitable for learning the controls. Only the measurement report marked with the source file digest describes the vendor model.

## Move the tool

1. Launch **examples/Open UR10e.cmd**. It opens `local-models\UR10e.FCStd` when present. A new checkout opens the **Analytic training arm**. The status line identifies the loaded example.
2. To prepare your own copy, use **Open UR10e → Open STEP or ZIP…** and select the [official UR10e/UR12e assembly](https://www.universal-robots.com/download/mechanical-e-series/ur10eur12e/robot-step-file-ur10eur12e-e-series/). Allow several minutes. Review the STEP report, accept and save a native file. Ordinary **Import STEP** imports products and placements only. **Open UR10e** also measures this specific layout, sets the base and builds the hinges.
3. In **Assembly → Motion → Inverse Kinematics**, choose **Wrist 3**. Keep the tool offset at zero. Click **Use current pose** to read the current coordinates. Leave **Position only** clear to hold the displayed orientation.
4. For the measured trial, start in the ready pose. Enter **X −650, Y −320, Z 390** in mm. Keep the roll, pitch and yaw. Review the six proposed angles and residuals, then use **OK**. **Undo** returns to the ready pose in one step. **Cancel** discards an uncommitted preview.
5. For a different target, drag the translation grip or use **Snap to point**. Enable **Position only** to release the orientation. The target is in the Work Part. The offset is in tool-link axes. An unreachable solution leaves the last committed pose in place.

**Keep the native project to edit the joints.** The STEP copy transfers the solved assembly with fixed placements. Reopening it does not recover the hinge constraints, sketches, selection rules or edit history.

## How the assembly was constrained

The official ZIP selected for this trial contained `UR12e.step`. Universal Robots lists the two product names together on its [shared mechanical download](https://www.universal-robots.com/download/mechanical-e-series/ur10eur12e/robot-step-file-ur10eur12e-e-series/). The trial used the supplied geometry and the UR10e kinematic reference. Payload, dynamics and controller calibration are outside the comparison.

| Item | Measurement |
| --- | --- |
| Input | AP214, mm, 44,041,428 bytes, eight definitions including the root and seven placed components |
| Source SHA-256 | `2c395d2eb995db32962ea9cc014d7fbda4b5d92c861ad0b058b5f3a8444cfff2` |
| Solid counts from base to tool | 16, 1, 1, 1, 2, 1, 1. Total 23. No failed entities or repairs reported |
| Joint witnesses | Pairs of cylindrical faces with radii 75, 75, 58, 45, 45 and 45 mm. The final rim radius is 30.4 mm |
| Axes and frame | Transform source Y-up to base Z-up by +90° about X. Fix the base. Drive six serial Hinge constraints from definition-local axes. Place the last component origin on the measured flange and its Z axis outward |
| Supplied pose | 0°, −90°, 0°, −90°, 0°, 0°. The straight wrist triggers the singularity indication |
| Native volume | Sum over 23 solids of 20,996,451.1986 mm³ at both reopened poses |
| Input warnings | A missing occurrence name was synthesized. Body colors may use defaults. Individual face and occurrence overrides are outside the transfer |

The [UR kinematic dimensions](https://www.universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics) and [versioned UR10e description](https://github.com/UniversalRobots/Universal_Robots_ROS2_Description/tree/d2d53bb3dd80ff343852c01464474fd2aee18453/config/ur10e) supply the independent comparison. The measured wrist spacing is 119.854532 mm against a nominal 119.85 mm. This accounts for about **0.00453 mm** of tool displacement compared with the nominal equations. The benchmark retains the measured geometry. It does not move a face to make the figures match.

| Hinge | Driven component | Limit used | Ready | Solved |
| --- | --- | ---: | ---: | ---: |
| Shoulder pan | Shoulder | ±360° | 12° | 11.80534° |
| Shoulder lift | Upper arm | ±360° | −78° | −82.09403° |
| Elbow | Forearm | ±180° | 102° | 111.56180° |
| Wrist 1 | Wrist 1 | ±360° | −114° | −119.45756° |
| Wrist 2 | Wrist 2 | ±360° | −87° | −87.00002° |
| Wrist 3 | Wrist 3 | ±360° | 15° | 14.80507° |

These are the model's planning limits. Each driver was varied independently by 7°. The test checks its signed phase, coincident joint axes and downstream flange against a separate Denavit–Hartenberg calculation. Both a 181° elbow and a 5,000 mm target were rejected without committing a change.

## What was measured

| Case | Requested TCP in mm | Check |
| --- | --- | --- |
| Free orientation | −600, −350, 550 | Position within 0.01 mm. The tool was free to rotate and did so by about 8.04° |
| Rotated tool | −660, −290, 370 | Local TCP offset 8, −5, 100 mm with a rotated tool frame. The solver met the position and angle criteria |
| Locked orientation | −650, −320, 390 | Five evaluations. After native reopen, the measured rim center was within 0.000001 mm. The acceptance thresholds are 0.01 mm and 0.001° |

The three trials check preview isolation and undo/redo. The [solver](../../src/assembly/kinematics/tool_ik.py) reads a serial chain of driven hinges. It uses bounded numerical search from the current pose and alternative starts. It reports singularity and failure to converge. A solution describes a CAD pose only. There is no collision check, certified trajectory, calibration, controller connection or command to move hardware.

The first native benchmark finished in **335.692 seconds**. An independent repeat on the integrated source finished in **337.567 seconds**. The constrained start, all test measurements and the reopened target matched exactly in the two reports. The published [report](../usability/evidence/B1.json) is the repeat. The original local models and their report were preserved. Opening the solved project, exporting AP242 and checking the result took **471.070 seconds** in a separate run. Of that, 51.778 seconds elapsed before the model was ready and 418.224 seconds from starting the File command to verification. The exporter retained the original geometric definitions for 22 eligible unchanged solids and regenerated the single rebased Wrist 3 solid. The result contains eight definitions, seven occurrences and 23 solids. Its file size is 43,972,445 bytes. These times refer to this workstation and model.

## Independent NX import and return

The [paired measurements](../usability/evidence/B1-nx.json) refer to the exact [AP242 trial file](../usability/evidence/B1-step.json). NX 2406.1700 ran separately with its own temporary profile and output directory. The reference system is optional. Ascend NX never starts it.

1. NX imported AP242 as a new, fully loaded assembly with flattening off. The importer created eight part files. The lead used NXOpen to read each component origin and three basis vectors and to count solid and sheet bodies in its prototype. All seven links matched the expected body counts. The largest origin difference was under 0.000001 mm. The largest basis-vector difference was below 10⁻⁹. The Wrist 3 origin was (−650, −320, 390) mm.
2. NX also imported the supplied AP214 independently. Using the same NX mass-properties settings on the two imports gave 20,999,826.451 and 20,999,825.714 mm³ at accuracy 0.9999. The total difference was about 0.74 mm³. The largest component difference was about 0.00109% on Wrist 2. The report includes the second setting, 0.999. These are numerical comparisons. They do not establish a manufacturing tolerance.
3. NX exported the solved assembly as AP214. The returned file retained the eight definitions, seven occurrences and 23 solids. Product labels gained suffixes and some faces were repartitioned. The measured flange rim returned to the target. The default OCCT solid-volume sum changed from 20,996,451.199 to 20,992,693.572 mm³, about **−0.01790%**. The largest local change was +0.35073% on Wrist 1. The two measurement paths disagree. The comparison has not established how much comes from integration, repartitioning or the translators. Do not rely on persistent face numbering or claim exact mass-property equivalence.
4. The first attempt to store the return as an editable project failed on a planar shoulder face. On reloading its binary BREP, one straight edge with a distant parameter origin needed an additional **2.7664 × 10⁻¹¹ mm** of tolerance. The [storage check](../../src/exchange/native_storage.py) tests a detached face, bounds the change by four floating-point parameter steps and 10⁻⁹ mm, compares every byte except one tolerance value and runs the ordinary reader again. It rejects other changes and reports accepted adjustments. This recovery applies only to newly imported STEP bodies. It cannot change an existing project on open.
5. After the fix, **File → Import STEP** opened the returned model in 172.827 seconds. Saving and reopening the native copy brought the total to 198.961 seconds. All solids passed validation and the measured rim error remained below 0.000001 mm. [Storage tests](../../tests/exchange/test_native_storage.py) reproduce the failure on a synthetic square. The UI run used scripted file and review choices. The longest gap in the UI timer was 2.04 seconds on export and 8.24 seconds on import. Both operations still have work to do on the main thread.

The trial's direct geometry reader reported zero STEP repairs. The subsequent native conversion reported **one** edge-tolerance correction. These describe different stages. The return contains geometry only. Use the ready and solved native projects for the editable hinges.

## Repeat privately

Use a fresh output name. The verifier rejects existing output files and writes a second file with the suffix `-target.FCStd`. Keep the vendor download, terms, geometry, private screenshots, logs and any native NX conversions out of Git.

```powershell
.\run.cmd test tests.test_ur10e tests.test_tool_ik tests.command_windows.test_ik_task
.\run.cmd benchmark-ur10e "D:\CAD\UR10eUR12e.step.zip" local-models\trial.FCStd local-models\trial.json
```

The first command passed 31 tests in 13.275 seconds. The second needs your own local download. Replace the sample input path with its actual location. To repeat the STEP check, open the solved file, choose **Export STEP**, select the displayed assembly, AP242 and millimetres, and use a new file name. Compare the report with [the reference measurements](../usability/evidence/B1-step.json). File timestamps and internal record ordering can change the file hash.

[STEP adapter](../../src/assembly/ur10e_step.py) · [Joint model](../../src/assembly/ur10e.py) · [Verification recipe](../../verification/ur10e.py) · [Exchange boundaries](../EXCHANGE.md)
