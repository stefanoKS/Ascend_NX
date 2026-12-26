# Stock and Removal Review · X016

Use **Modeling → Stock and Removal Review**, or search for **stock**, **material removal** or **gouge**. Select the intended solid before opening the command, use **Pick part**, or choose an earlier body in the Work Part. This is an offline geometric comparison. It performs no machine simulation or physical safety assessment and generates no paths, posts or instructions for equipment.

## Set up the comparison

1. Choose a **Setup CSYS**. **CSYS roll** rotates the setup axes about local Z. The lower and upper stock coordinates are reported in that frame. The intended part stays in its original position.
2. Choose **Box around part** to enclose the exact part bounds along those axes. Specify six independent nonnegative margins. Enter values, expressions or a declaration such as `Rim = 3 mm` in a margin callout. **Earlier body** uses the actual stock geometry. Select it from the menu or use **Pick stock**. A previous review's single-solid result can serve as the next blank.
3. Optionally add distinct solids to **Fixture checks** by selection or from the list. Overlaps with the current stock and with the stage's removal region are reported separately for each fixture. A shared point, edge or face without volume is not counted as penetration.
4. Choose a review type, then inspect stages using **Play**, the slider, the arrow buttons or a row in the table. Playback changes the displayed result without changing the model or the saved stopping point.

| Review | Meaning |
| --- | --- |
| Compare only | Evaluate the original blank against the part. |
| Difference slices | Partition only the excess material into equal spatial bands in the selected setup direction. **+Z** starts with the highest local Z band. This idealized sequence includes inaccessible and enclosed regions. |
| Removal bodies | Select an ordered list of exact solids to subtract from the current stock. Use **Earlier** and **Later** to change the order. Overlapping removal volumes remove their shared material only once. The check against a fixture uses the full selected region, even beyond the stock. |

Siemens describes part, blank and check selections in [NX for Engineering Design](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=194) and reuse of an earlier state in [In-process material models](https://blogs.sw.siemens.com/nx-manufacturing/let-nx-cam-create-your-in-process-material-models-automatically/). This local command compares user-defined solid regions. It cannot infer tool access, clearance in transit, kinematics, timing or process capability.

## Read a stage

**Compare** colors retained part material blue, remaining excess amber, newly missing part material red and initial stock shortage purple. **Stock** shows the current material. **Stage removal** isolates the change at that stage. **Missing material** isolates shortage and gouges. **Fixtures** displays the selected checks and highlights volumetric intersections in pink. Hover over the stage summary for the full list of overlaps. Volumes use the cube of the part unit.

The initial intersection of stock and part is the intended material available in the blank. The rest of the part is the initial shortage. The **Planned** volume is the original stock outside the part. **Removed** is cumulative and the parenthesized increment covers the current stage. **Gouge** counts previously available part material lost since the start. Every stage checks both balances.

- Available part material equals retained material plus gouge.
- Initial stock equals removed material plus retained material plus remaining excess.

For a 40 × 20 × 10 mm blank and a matching part with a single 8 mm diameter through-hole, the difference is 160π mm³. In four equal Z bands the partial result after stage two retains 80π mm³ of excess. A separate comparison using a concentric 12 mm diameter through-volume removes 360π mm³ and records 200π mm³ of gouge.

## Save, recover and reopen

**Stop here** makes the selected stage the result. **Saved result** can also choose an earlier checkpoint after a failure. Later entries remain in the ordered list and are evaluated again with **All stages**. A stage removing everything is invalid. A result separated into pieces is reported. Check any reported shortage, gouge, no-change region or fixture overlap before accepting the geometric review.

**Apply** saves a single undoable change and leaves the task open. **OK** saves and closes. **Cancel** stops playback and drops pending edits. The plan is a hidden construction feature. Edit it from the Part Navigator to replay or revise it. Native projects preserve the references and parameters and rebuild the stages. The plan itself is excluded from STEP. Existing input bodies, including any fixture or comparison solids, retain their individual visibility and export settings.

Each input must be one closed solid in the Work Part. A review supports up to 12 stages and eight fixtures. Review stages are exact CAD Boolean results. Invalid topology and inconsistent volume balances stop evaluation. A reviewed state with several solids cannot serve as a single blank for the next plan.

## Verification

~~~powershell
.\run.cmd test tests.cam_review.test_stock tests.cam_review.test_window
~~~

The synthetic checks cover the inclined setup, directed slices, subset blank, selected removal order, overlap volumes, checkpoint recovery, formula entry, viewport picks, playback, cancellation, undo, native reopen and STEP exclusion. No external machine or NX interoperability check was performed.

## Related work

Use the [coordinate system controls](DATUM-SETTINGS.md) to check setup orientation. Keep the result with the native design for [revision comparison](REVISIONS.md). The STEP evidence concerns shape transfer and does not validate a machining process.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
