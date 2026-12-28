# Ascend NX handover

**U21 · Holiday handover · 28 December 2026 UTC.** Work is paused after U21. Wait for the owner to resume before starting U22. The seven reported problems have an integrated part, focused regressions and a comparison with NX 2406.1700. The operator’s working role still needs a physical comparison. M0 remains the only accepted milestone.

[One-page overview](docs/usability/HANDOVER.html) · [Current status](STATUS.md) · [U21 design review](docs/usability/U21.html) · [Command comparison](docs/usability/U21-COMMANDS.html) · [Verification](docs/VALIDATION.md) · [Agent instructions](AGENTS.md) · [Technology](docs/TECHNOLOGY.md)

## Use the current build

1. On the prepared development PC, double-click [Ascend NX.cmd](Ascend%20NX.cmd) for a millimeter Model, or [Open Guide.cmd](examples/Open%20Guide.cmd) for an assembly. On another Windows x64 PC use [Install.bat](bat/README.md). Setup includes **First steps** and the public examples.
2. Keep the starting Model. Choose **Home → Datum Plane → Inferred**, click **Datum CSYS → XY plane** in the view, enter 5 mm and choose **OK**. Start **Sketch**, select **Datum Plane 1** and choose **OK**. [The 19 steps](docs/usability/U21-WALK.html) show the targets.
3. For a short check, open `08 Extrude an open chain.FCStd` from the separate [local practice set](#local-offline-handover). Clear the selection, start **Home → Extrude** and click the first leg once with **Infer Curves**. Both legs should highlight. Enter **5** in the in-view **End** box, press Enter and choose OK. Verify a 100 mm² sheet. Click the dash in **Show** beside **Sketch 1**, then click blank space to check that the sketch stays visible.
4. Use **Save As** for an editable native copy. Use STEP for exchange. A STEP return does not restore the original feature tree or assembly constraints.

**Published installer verified.** On 28 December a fresh clone of [the U21 handover](https://github.com/stefanoKS/Ascend_NX/commit/678dbc493b8e292cb4ff0bafb85840a434670f9d) passed the archive audit. A separate [download test](docs/usability/evidence/U21-download.json) started with only Install.bat and matched all 637 application files. The shortcuts opened Model and Guide after setup removed its temporary source. The short exercise above passed in the checkout and both local and downloaded installations, in English light and Japanese dark. It included Show, undo, redo and reopening a copy. These trials used the development PC. Testing on an independent clean machine remains open.

[All 2,670 tests](docs/usability/U21-CHECKS.html) passed. Each configured display also passed the same 817-case subset. [Validation](docs/VALIDATION.md) records the two NXOpen differences, prior failures, storage interruption and remaining acceptance work. No input is required during the break.

## U21 results

Start with [one part from a datum to two sheets](docs/usability/SELECTION-GUIDE.md#from-a-datum-to-two-sheets). The [integrated record](docs/usability/evidence/U21.json) identifies the reviewed source, program and installer commits. Use the [test index](docs/usability/U21-CHECKS.html) for named cases and the [setup receipt](docs/usability/evidence/U21-install.json) for installed files. The final program commit is `bf6ffd01b392`. Its Windows setup pin is `da19edc29d82`. The source fingerprint across 1,164 inputs starts with `82aa30bc36da`. Documentation and evidence follow these commits. Preserve the [older U20 baseline](#u20-baseline) with its original checks.

| Owner report | What works in Ascend NX | Check on the operator’s part |
| --- | --- | --- |
| 1 · Select a datum in the view | Datum Plane opens with **Inferred** at the top. Select Object takes a displayed plane or model CSYS plane. An XY pick and 5 mm offset placed the test plane at Z = 5. Explicit construction methods remain available. | On overlapping datums confirm the highlighted owner. The model CSYS takes precedence over its coincident ABS overlay. A deliberate ABS selection remains available by name. |
| 2 · Enter Sketch on OK | A datum, face or coordinate system defines the support. OK closes placement. The grid, sketch controls and Finish Sketch stay available. Double-click enters editing. Nested Finish restores the caller and Cancel restores the pending input. | Check the horizontal reference and origin on a moved occurrence. A chosen face corner stores local offsets and will need review if the corner itself moves. |
| 3 · Choose a tangent | Hovering near either solution changes the proposal. The saved automatic contact survives a radius change. Start on the circle or approach from outside. Ordinary rim contact, deliberate constraints and Alt for free placement remain distinct. | Try a small arc and two close circles at the usual zoom. Record the first proposed contact that differs. |
| 4 · Preserve the finished view | Finish restored the camera with all seven edges and the visible datum in the test part. After Extrude the sketch can be shown again. Individual datum Show survives deselection, and the visibility override applies to Capture Scene. | Compare the view immediately before and after Finish, before using Fit. Distinguish deliberate hiding, a consumed sketch, a hidden layer and a temporarily visible construction aid. |
| 5 · Place Studio Spline points | The empty Specify Points row offers nine snap modes. The part acquired the center, circumference and midpoint in an oblique view. Each click added one linked point. A new unrestricted spline starts at degree 5. | Try a different curve and a crowded intersection. The [numerical review](docs/usability/U21-SPLINES.html) covers 324 open cases and 1,620 interior comparisons. It leaves periodic and constrained fits open. |
| 6 · Extrude open curves | Inferred creates sheets from lines, open chains and splines. A 20 mm stroke or a 12 + 8 mm chain at 5 mm travel gives 100 mm². A closed planar profile can create a solid. Single Curve also reaches a pending internal sketch after a whole-section failure. | At a fork choose the intended members explicitly. A new internal sketch must be the primary owner. Without an offset, explicit Solid rejects an open chain. Choose Sheet or Inferred. |
| 7 · Check defaults | The plane method, sketch support, point acquisition, curve intent and body type each have their own inferred behavior. New End defaults to 25 mm or 1 inch. The three dots expose selection options. Additional Extrude inputs are under Section Options. | Compare the [builder observations](docs/usability/evidence/U21-nx2406.json) against the desired saved role. NX has manual and automatic sketch entry. Ascend uses the requested OK step. |

**Recheck the short path.** The [Profile and Polyline exercise](docs/usability/U21-PATHS.html) starts from New Model and uses the keyboard for two legs. The previous WCS label obscured 49 of 94 sampled pixels on the first leg. The current result obscures zero. Existing sketch dimensions defer to drawing, then return for editing. The [typed-size check](docs/usability/evidence/U21-typed.json) verifies the same 100 mm² flat sheet at seven window and scale settings.

**Change a sheet into a solid wall.** In the [offset comparison](docs/usability/U21-PATHS.html#wall), the 12 + 8 mm open sketch at 5 mm travel gives 100 mm² with no offset. Choosing Total thickness and entering 1 mm creates a solid of 100 mm³ and 250 mm² surface area. A saved plain sheet now switches to Solid on that choice. Removing the offset before accepting restores Sheet. An existing uncapped offset sheet keeps its geometry. Symmetric specifies a distance per side. Use 0.5 mm per side to match the 1 mm total.

**Place the wall on one side.** Return to the open preview with +X, then +Y, and the extrusion arrow at +Z. In Offset → Two-Sided, enter 0 for Start offset, press Tab, enter 1 for End offset, then Tab. Enter in the dialog can accept the feature. The outside wall measures 105 mm³ and 262 mm². **Reverse offset direction** leaves travel unchanged and gives 95 mm³ and 238 mm². Reversing just the path or just the extrusion arrow also changes sides. Reversing both restores the first result. Saved signed walls keep their original side.

The [14 NXOpen cases](docs/usability/evidence/U21-nx-offsets.json) and [Ascend results](docs/usability/evidence/U21-offsets.json) agree in 12 cases. On this open path NXOpen returned a sheet for Solid with no wall and rejected SingleOffset. Ascend disables OK for the first request and supports the second as Single-Sided. Use **Inferred** without a wall or **Two-Sided** from 0 to 1 mm for the shared results.

**Recheck the press.** A former [fractional-scale error](docs/usability/evidence/U21-fractional.json) could accept a tangent under an ordinary rim cue. Keep Snap and Infer on and approach the rim from just outside for Tangent. [Installed picks](docs/usability/evidence/U21-installed-picks.json) tested the two tangent choices, three spline points and a separate wall at 125% and 175% with English and Japanese across both themes.

**Recover a point input.** Frame temporarily filters for coordinate systems. Editing Degree or reactivating Specify Points restores the point filter. A deliberate Circle selection still excludes line midpoints. A closed conic snap now saves the center in the owner frame. If an older reference is ambiguous, select the point again. Keep the [native edit cases](tests/curve_inputs/test_spline_snaps.py) when working on U22.

**Additional checks.** Ctrl-click the Now cell beside the sketch and then the final extrusion. The part returned from station 4 to 1 and back to 4. Ctrl-click names for multiple selection. An individual datum eye is a view change. Showing a consumed sketch is undoable and persists in the native file. The [part report](docs/usability/evidence/U21-part.json) also records a datum edit from Z = 5 to Z = 11, unchanged areas and atomic rejection of an ambiguous second circle.

The [imported-boundary tests](tests/curve_inputs/test_trimmed_import.py) cover a trimmed spline on a split STEP sheet, a three-way branch, a changed trim and the wrong bend. The separate [NX exchange](docs/usability/evidence/U21-exchange.json) took the two sheets from AP242 to AP214. Their contact and areas survived. Keep the native file for editing. The [robot benchmark](docs/usability/evidence/U21-robot.json) remains a secondary check.

### Repeat the review

Prepare the [Windows runtime](runtime/README.md). In the reviewed Git checkout run `python -IB -X utf8 docs/usability/audit_u21.py --git-archive` to compare the installer and evidence with the U21 source. For the functional checks, run the following commands from the project root. Use [the verification guide](verification/README.md) for the configured display profiles, additional input checks and isolated installer tests.

```powershell
.\run.cmd test
python -IB -X utf8 docs/usability/check_part_flow.py
python -IB -X utf8 docs/usability/check_new_model.py
python -IB -X utf8 docs/usability/check_new_model.py --typed
python -IB -X utf8 docs/usability/check_new_model.py --contacts
python -IB -X utf8 docs/usability/check_offset_reference.py
python -IB -X utf8 docs/usability/check_new_model.py --chain
python -IB -X utf8 docs/usability/check_spline_reference.py
python -IB -X utf8 docs/usability/replay_selection.py --display
```

The [practice guide](docs/usability/SELECTION-GUIDE.md#repeat-the-examples) explains how to generate eight editable native examples plus AP242 from the part replay. The local set is under `dist/U21` on the development PC. Use `Read me.html` there. The replays use local synthetic fixtures. They do not launch NX or require a license. Independent measurements and physical operator acceptance have different requirements. Keep the original five owner screenshots in the local reference, separate from the synthetic review images. See [what the evidence establishes](docs/VALIDATION.md).

## Next checkpoint

**U22 · Queued until the owner resumes.** Compare continuity and thickness across a seam. Preserve U21 as the first regression. Follow the [comparison plan](docs/usability/PARITY-PLAN.md#order-for-the-next-comparisons). A new reproducible failure on the owner’s part takes priority.

1. Use a periodic section, a reversed row and a split guide. Record the first differing hover, accepted edge, seam and direction. Repeat after an edit and native reopen. Keep unsupported combinations explicit.
2. For Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken, compare a supported continuity or wall setting at a time. Measure tangent and curvature or actual thickness on both sides. Reject a wrong-side edit with unchanged history.
3. Keep physical display behavior, mixed monitor scales and remaining symbol recognition for U23. Recheck occurrence paths, mirrored constraints and exchanged appearance in U24. The second benchmark stays the robot. Keep drafting, the cross-part prototype and distribution outside this queue.
4. Record the result in an HTML review with behavior, evidence, limitations, next work and required user input. The only useful input for the current comparison is the first differing gesture or saved default, if one remains.

[Team procedure](docs/ORCHESTRATION.md) · [Acceptance checks](docs/ACCEPTANCE.md) · [Validation and replay](docs/VALIDATION.md) · [All gates](docs/usability/index.html)

## U20 baseline

| Identifier | What it controls |
| --- | --- |
| `0ace87790f5cb7889d650325a13493a07edc3e7d` | Reviewed program, test sources and installation content used by the one-file download. |
| `6504ccc4e33d230fb251760996652d2c60386ead` | Installer pinned to that program. Later commits publish the guides and measured results. |
| `a3ec0e67a38586dfef958601562e7a731cdb3e59359731ef5d44f819de6ae7da` | Normalized source fingerprint over 1,136 files. Check the [integrated record](docs/usability/evidence/U20.json) and the [installation receipt](docs/usability/evidence/U20-install.json). |
| `eb2c42dd312c35e2` | Staged application directory. All 624 application modules were imported from the installed copy and all 632 staged files matched. |

All [2,501 tests in 364 modules](docs/usability/U20-CHECKS.html) passed without skips. The same 538 cases passed on simulated screens at 150% and 200%. Five Guide runs passed from source and five from the installed build. [Nine reports](docs/usability/replay_selection.py) matched with `--display`. The [prior display failure and correction](docs/VALIDATION.md) remain attached to U16.

The U20 documentation commit followed the program and installer commits. Its installer targeted program `0ace87790f5c`. Compare the complete [installation receipt](docs/usability/evidence/U20-install.json) before replacing an existing installation. The [U16 archive](docs/usability/evidence/U16.json) remains available for a controlled comparison.

### How to repeat the earlier U20 checks

1. Read the [selection guide](docs/usability/SELECTION-GUIDE.md) and [open the current review](docs/usability/index.html). On a two-bore plate, verify the timeline changes the solid, restore the sketch and enter sketch editing. Check the [four-feature trial at positions 2–4](docs/usability/evidence/U20-history.json).
2. Check [region and member edits](docs/usability/U13.html), [feature-spanning stations](docs/usability/U14.html), [face and edge intent](docs/usability/U15.html) and [small controls](docs/usability/U16.html). The click target must agree with the saved source. Use a valid edit, an invalid edit, cancellation or undo, and a native reopen.
   - [U18](docs/usability/U18.html) follows a single segment, the whole feature and the retained pair through native reopen. A closed loop can keep its continuous remainder. An open gap requires repair. Search QuickPick by literal object name and inspect both bore rims.
   - [U19](docs/usability/U19.html) checks the picked origin rail and seam ownership with exact solids. The first patch changes at constant volume. Reordering a sweep section preserves its seam.
   - [U20](docs/usability/U20.html) checks the selection controls and the Distance editor at the actual click positions. Repeat with `python -IB -X utf8 docs/usability/replay_selection.py --display`. The standard library runner starts the pinned CAD interpreter.
3. Check the [assembly trial](docs/usability/U17.html) after the part. Repeating one definition across two occurrences retains four mates. Change the plate’s HalfSpacing and inspect both pins. Read [what the STEP files proved](docs/EXCHANGE.md) before interpreting any round trip.
4. Keep private models and all vendor installation data outside Git. [U20 robot measurements](docs/usability/evidence/U20-robot.json) contain numerical results only. Do not overwrite the local start pose. Use a fresh destination for a new benchmark.

## Where the code moved

The [source map](src/README.md) lists the new entry points. All application packages now live in `src`. Tests and verification remain at the root. Run `.\run.cmd test` from the project directory. Use the pinned interpreter and the new [runtime entry point](runtime/entry.py) for custom source-tree commands. The installed launcher and icon retain their paths under `bat`.

The [examples](examples/README.md) contain all seven sample launchers. Old shortcuts or scripts pointing to `Open Guide.cmd` at the root must point to `examples\Open Guide.cmd`. The same applies to the six other sample commands. The main launcher, developer launcher and desktop shortcut still use their original paths. Imported internal modules that moved to subpackages require updated import paths.

User guides moved to `docs/guides`. The two PDF reports and two spreadsheets moved to `docs/reports`. The dated inventory uses its original paths. The unmerged prototype and user data stay in their local folders. If a comparison requires the original layout, use commit `7195ca3` in a separate checkout. Avoid replacing the working folder or its local data.

## Installation and updates

Use the [Windows setup guide](bat/README.md) and [I0 review](docs/usability/I0.html). A new user needs only the current **Install.bat** from the repository. It checks the downloaded source and opens setup. The installed application includes First steps. The current engineering reviews and U21 practice generator are in the repository. The older private U20 offline package belongs to its original version. The normal installation copies public application files into an independent folder, uses its own settings and keeps existing application versions. A development shortcut follows the working folder in place, including its private models. Both use the [letter-free Windows icon](bat/AscendNX.ico).

The lead owns the installer revision. For a new build, commit the reviewed application files first, then run `python -IB verification/installer_pin.py HEAD --write` and commit the updated batch file as a second change. Publish both together. The download points to the immutable first commit so it can verify itself without a circular dependency. A fresh copy of the installer is required to select a new revision. A complete checkout uses the adjacent local source.

Before publication, run `.\run.cmd test` and the [offline installer checks](verification/check_installer.ps1) with `-Full`. After publication, fetch the raw file from GitHub into an empty folder. Verify the checksum, an unattended install into new paths and the shortcut after the temporary source has gone. Keep the post-publication result with the handover. A local test leaves T14 open until an independent offline system completes the same workflow.

### Local offline handover

For **U21**, the verified development copy includes the editable examples in `dist/U21` and the same 18 files in `dist/Ascend_NX-U21-practice.zip`. The companion `.zip.sha256` checks that local archive. Open `U21/Read me.html` after extracting it. Only the practice parts, illustrative views, STEP file and guide are included. The command to recreate the [practice folder](docs/usability/SELECTION-GUIDE.md#repeat-the-examples) uses the current Windows build. File identifiers and export dates can vary between runs.

#### Earlier U20 offline package

The original U20 development checkout used `dist/U20` for `Ascend_NX-Windows-x64-offline.zip`, its `.zip.sha256` checksum and the separate `Ascend_NX-U20-verification.json` receipt. They are local artifacts. A clone omits them. The receipt associates the archive and published installer checks with a Git revision. It is separate so verification can run against the exact archive after it is sealed.

The separate `Ascend_NX-U20-examples.zip` contains 18 synthetic, editable practice projects and an illustrated guide. Extract it and open `Read me.html`. Use Ascend NX to open a copy of the chosen native project. The assembly example is the paired pins. The private robot stays outside both archives. Projects 15–18 cover two bore rims, a retained 14 mm Composite Curve, the original mesh rail and a 25% Swept seam. Open the copies after extraction and cancel each edit to return to the starting state. The installed program opened all 18 files through File → Open in one session with automated path choices. Copies of the originals were byte-identical after closing.

Compare the ZIP with its checksum before extracting to a new directory. Use **bat → Install Offline.bat** in the extracted `Ascend_NX` folder. Retain the earlier GPT_NX ZIP separately. The package contains the pinned runtime archive and synthetic examples. Keep it private pending the distribution review.

## Working copy

1. Use [Ascend NX.cmd](Ascend%20NX.cmd) or [Open Guide.cmd](examples/Open%20Guide.cmd) with the [pinned Windows runtime](runtime/README.md). No paid CAD software is needed. Keep the old offline ZIP separate.
2. Start with [base features](docs/usability/B0.html). Check the five illustrated tools and their [detailed limits](docs/usability/OPTIONS.html). The [B0 catalog](docs/usability/BASE-COMMANDS.html) distinguishes editor opening, valid creation and undo, and native edit checks. It retains the older requirements as a separate filter.
3. Follow the [original Guide review](docs/usability/U4.html) from datums to a nested sketch, solid and sheet operations, components, STEP and a direct edit. Review the physical desktop before signing off positions, timing and pointer feel.
4. Then open [the robot](examples/Open%20UR10e.cmd). The private `local-models` directory on the benchmark machine contains `UR10e.FCStd`, `UR10e-target.FCStd`, `UR10e-target.step` and `benchmark.json`. Keep them outside Git. A clean checkout opens an analytic arm. Use the [preparation steps](docs/guides/UR10E.md#move-the-tool) with an authorized copy of the source to reproduce the detailed arm.
5. Report the first unexpected action, the expected behavior and a small reproducible part through the relevant review. The feedback buttons save or copy text locally. They do not send it.

## Team and next work

The lead coordinated the [three specialist handoffs](docs/ORCHESTRATION.md#u21-assignments-and-follow-up), tested the integrated source and handled publication. Give each writer a distinct group of files, a common part and an agreed starting revision. A specialist sends any proposed escalation to the lead first. Confirm live availability before assigning the next packet. Prior discussions are historical context.

## Historical holiday record

Everything below records the 23 December snapshot and its former recovery plan. The [current U21 result](#u21-results), [U20 baseline](#u20-baseline) and [next checkpoint](#next-checkpoint) supersede those working paths.

**Paused on 23 December 2026 at 20:15 UTC · Windows x64**

Implementation stopped at the owner’s request. Resume only after a new request. No build, application edit, test execution, integration, release or scheduling took place during the documentation update. Drafting remains last.

[Status](STATUS.md) · [Technology and libraries](docs/TECHNOLOGY.md) · [Evidence](docs/VALIDATION.md) · [All guides](docs/INDEX.md) · [Printable handover](docs/reports/GPT_NX-holiday-handover-2026-12-23.pdf) · [Feature workbook](docs/reports/GPT_NX-feature-evidence-2026-12-23.xlsx)

## Preserve the work first

At the December 23 checkpoint Git tracked zero files. The folder then held the only identified source tree. No backup, commit or upload was made during that documentation pass. Ignored development material still requires its own local preservation.

| Local material | Why it matters |
| --- | --- |
| Main project, including `examples`, `docs`, `tests`, `verification`, `runtime` and launchers | The only identified working source tree. Its verification input digest begins `4162c71a93c2`. |
| `.runtime/expand20/` | Separate cross-part extraction prototype. Six changed and three additional Python files. The [file comparison](docs/HANDOVER-FILES.md) identifies them. |
| `.runtime/` logs and pinned 7z | Unique evidence for the stopped run, focused checks and prototype. The archive permits offline setup. Protect local profiles, recovery files and private projects separately. |
| `dist/GPT_NX-Windows-x64-offline.zip` and its checksum | Earlier portable trial. Retain it for comparison. It cannot recover the latest workspace. |
| `docs/evidence/`, `output/pdf/` and `outputs/` | Recorded checks, measurements, screenshots, original planning editions and the updated holiday documents. |

Before a future cleanup, integration or package refresh, keep a separate recoverable copy and compare it against the [835-file checksum list](docs/HANDOVER-SHA256.txt). This list omits profiles and personal design files. Keep those private. Avoid cleaning ignored files or extracting the earlier ZIP over the workspace.

## Where development stopped

- **Accepted prerequisite.** M0 passed G4 and T00. Datums, WCS and CSYS precede sketches. F4 selected the private FreeCAD runtime, project-owned Qt interface, sketch and assembly solvers and structured STEP adapter.
- **Working workflows.** One displayed assembly and one Work Part support parts, sheets, curves, sketches, named dimensions, feature groups, rename, direct edits, mates, placement, arrays, mirrors and motion. [Guide examples](docs/INDEX.md#follow-an-example) document the intended interactions.
- **Completed run.** The last [published result](docs/evidence/regression.json) passed 1,508 tests in 955.109 seconds. It covers the source beginning `80f44e2ee5cd`. The [306 worked examples](docs/ACTIONS.md) cover M1–M4, including 178 with published limits. Only M0 has passed its full gate.
- **Later workspace.** M077 now covers eight local extraction choices. [Three STEP returns](docs/EXCHANGE.md#extracted-sheets) exercised the spline trim correction. The 46-test and 29-test logs share six tests. The next full run stopped on request after 868 successful lines, without a final verdict. Start it from the beginning when authorized.
- **Package.** The [earlier offline trial](docs/VALIDATION.md#offline-package) ran locally with a source digest beginning `62cb9edea555`. The STEP Guide and Indexed Plates launchers are newer. T14 and broad release acceptance remain open.
- **Exchange.** The [37 measured returns](docs/VALIDATION.md#independent-step-checks) cover eight families. Nine additional files were authored by NX. Save editable history and constraints in FCStd. Select STEP to exchange supported geometry and product structure. The normal program needs no paid CAD license or NX installation.

## Cross-part extraction

**Unmerged prototype only.** The main workspace supports [local extraction](docs/guides/EXTRACTION.md). The ignored copy explores selecting a body, region, face or edge from a different occurrence without leaving the destination Work Part. The affected definitions and both destination occurrences must be visible to the user before commitment. An explicit change of source during editing requires confirmation.

Review the [nine differing files](docs/HANDOVER-FILES.md#two-source-trees). Evaluate the extraction rule in the donor frame, then transform it to the destination. An associative link stores the extraction settings. A held placement also retains a captured relative transform. A snapshot stores an independent imported boundary representation. Construction geometry should remain excluded from ordinary model output unless the user changes that choice. Check this behavior before integration.

### Reference fixture

The prototype test is `.runtime/expand20/tests/integration/test_linked_extraction.py`. A 30 × 20 × 10 mm Tool has origin (15, 5, 10) mm and a +90° rotation about Z. Housing starts at (10, 0, 0) mm. Each definition has another occurrence. Select the right face and exclude the top and bottom. Change the Tool origin to (40, 5, 10) mm and its length to 36 mm. Expected centres are local to Housing.

| Mode | Source geometry | Placement | Area in mm² | Centre in mm |
| --- | --- | --- | ---: | --- |
| Follow | Rebuild | Follow the moved Tool | 1,120 | (20, 23, 15) |
| Hold | Rebuild | Keep the captured transform | 1,120 | (−5, 23, 15) |
| Snapshot | Keep initial shape | Keep initial position | 1,000 | (−5, 20, 15) |

The four side faces have area `2 × (length + width) × height`. A held placement can therefore change its centre when the length changes. Check all four faces, both uses of Housing, the nested destination case and a link to another occurrence of the same definition. Selecting an invalid face, a circular dependency or an incompatible replacement must preserve the document and undo depth. Reopen the native project, relink, undo and redo.

**Evidence boundary.** Six prototype checks and nine existing checks passed in that copy only. Cross-part extraction has no completed main-tree regression or separate NX transfer sign-off. Review compatibility with existing links and older FCStd projects. Use disposable native examples for the trial. If the new inputs fail review, keep the previous source and original files together and leave this prototype isolated.

## Historical extraction checkpoint

**Proposed order after explicit authorization.** The lead owns the shared document, assembly and command changes. One independent verifier can check placements, invalid cases and saved files without editing the same paths. The [agent guide](AGENTS.md) and [orchestration plan](docs/ORCHESTRATION.md) define boundaries. A single lead can follow the same sequence.

1. Preserve both source trees, the current raw reports and the earlier ZIP. Check the [snapshot IDs](docs/VALIDATION.md#which-result-belongs-to-which-copy). If they differ, review intervening changes before applying any prototype change.
2. Establish the current local extraction baseline. Review M077 and A055–A058 against the [requirements](docs/REQUIREMENTS.md) and [acceptance criteria](docs/ACCEPTANCE.md). Review the nine differences individually. Avoid replacing the workspace with the scratch tree.
3. On an agreed integration candidate, verify the three placement modes above. Preserve the displayed assembly, explicit shared target, local selection, link replacement confirmation, atomic Apply and OK, cancellation, undo and native reopen. Record the observed positions and areas.
4. Verify the whole candidate on a stable tree. Keep source identifiers with results. Investigate interrupted or failing runs before replacing published evidence. The full walkthrough includes a warm-up and five timed W0–W6 sequences. It measures scripted actions. Human timing remains a separate check.
5. Recheck affected external STEP cases only with a normally licensed reference session. Review [clean-machine, dependency and release gaps](docs/VALIDATION.md#acceptance-still-open). Record the decision in [Status](STATUS.md) and the [plan](PLAN.md). Keep drafting deferred until M4 acceptance.

### Commands for a future authorized session

These are reference instructions for the project root in PowerShell. None ran during the holiday documentation pass. The local checks can be repeated before integration.

```powershell
.\run.cmd test tests.detailing.test_extraction tests.detailing.test_extraction_ui tests.exchange.test_trim_exchange
.\run.cmd test tests.mate_options.test_seating tests.mate_options.test_seat_evidence tests.accept_exchange.test_machine
```

The next group requires an integration candidate containing the new prototype test. A successful `verify` replaces the published regression and command reports. Preserve the earlier evidence first.

```powershell
.\run.cmd test tests.integration.test_linked_extraction tests.detailing.test_extraction_ui tests.integration.test_links tests.accept_assembly.test_links
.\run.cmd verify
.\run.cmd walkthrough
```

Only when a new package is requested and the candidate has passed its checks, `.\run.cmd package --verify` builds and checks a new archive on the same host. Preserve the earlier package first. A distinct clean offline Windows installation is still necessary for T14.

**Checkpoint exit.** The lead should be able to identify one candidate by checksum, reproduce the follow, hold and snapshot results, show that invalid operations and cancellation are lossless, reopen the design, and provide a completed regression and walkthrough for that same candidate. Report any unverified operator, transfer or packaging criteria separately. No holiday restart is scheduled.
