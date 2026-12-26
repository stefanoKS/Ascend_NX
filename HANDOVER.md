# Ascend NX handover

**Holiday pause · U21 queued.** U20 is the last verified build. The owner requested a handover only. Resume implementation when the owner asks after the break. M0 remains the only accepted milestone.

[One-page overview](docs/usability/HANDOVER.html) · [Current status](STATUS.md) · [HTML review](docs/usability/index.html) · [Command comparison](docs/usability/U20-COMMANDS.html) · [Verification](docs/VALIDATION.md) · [Agent instructions](AGENTS.md) · [Technology](docs/TECHNOLOGY.md)

## Next checkpoint

### U21 · From a datum plane to an open sheet

**Seven owner reports, all open.** The five images document the reported behavior in Ascend NX. Reproduction, comparison with Siemens NX and fixes are pending. The U20 results below do not verify these cases.

After the break, use one part to follow the sequence below. Start with the visible Datum CSYS. Record item 7 at each command entry, before changing a rule or filter. Check official NX 2406 help first, then compare with the intended role in the installed NX 2406.1700 if needed. Record the actual default and any remembered setting separately.

#### U21.1 · Pick the datum in the viewport · Image 1

Start Datum Plane with nothing selected. The screenshot shows Principal plane, Relative to → Absolute CSYS, YZ orientation and a separate Infer button. The owner could not use the displayed datum directly during creation.

**Acceptance check** — Compare the initial method and the location of Inferred in NX. With the appropriate reference input active, hover and click an existing datum plane or a plane of the displayed CSYS. The intended plane should highlight, fill the input and drive the preview. Check both selection orders and distinguish the reference from the new plane’s preview.

#### U21.2 · Close placement when sketching starts

Start Sketch, choose its attachment plane or planar face and press OK. The placement window should only be needed to set up the sketch.

**Acceptance check** — Close the placement window and enter sketch mode on the chosen support. Keep sketch geometry, dimensions, constraints and Finish Sketch available. Double-click an existing sketch to edit directly. When launched by a feature, Finish Sketch should return to that feature with its inputs intact.

#### U21.3 · Snap a line to the intended circle tangent · Image 2

Draw a circle. Start a line outside it and approach the circle from each side. Repeat with the circle as the start of the line. The tangent should follow the pointer’s intended side.

**Acceptance check** — Show the proposed point and relation before the click. Check both tangent solutions, deliberate non-tangent contact and free placement away from the circle. With automatic constraints enabled, verify the accepted tangent survives a radius edit. A visual snap alone does not prove a saved relation.

#### U21.4 · Keep visible geometry after Finish Sketch · Image 3

Finish a sketch containing a circle, lines and a small closed profile on a visible datum. The owner reported that geometry disappeared. The screenshot still shows faint curves and visible-state icons in the Part Navigator.

**Acceptance check** — Capture the view and visibility states immediately before and after Finish Sketch, before using Fit. Compare model contents, camera, scale, clipping and display contrast. Previously shown objects should remain visible and selectable. Respect intentionally hidden items. Check standalone Finish separately from later consumption by Extrude.

#### U21.5 · Acquire points from curves in Studio Spline · Image 4

Open Studio Spline → Through points over the finished sketch. Try the circle center, a point on its circumference, an endpoint, a midpoint and a point on another curve. The owner could not pick the center or circle.

**Acceptance check** — Check the first and subsequent clicks in an oblique view. Show the snap type and location. Each click should add exactly one intended XYZ row. For the center, compare with the circle’s actual center. For a point on a curve, verify that it lies on the curve in the active frame.

#### U21.6 · Extrude open curves as sheets · Image 5

Try a single line, a connected open polyline and an open Studio Spline. The screenshot shows Studio Spline 1 selected, a solid-closure warning and disabled OK. It also offers Sheet as an alternative.

**Acceptance check** — Compare NX’s automatic body choice and explicit Sheet. With valid limits and direction, an open section should preview and commit a sheet without artificial closure. A 20 mm line extruded 5 mm perpendicular to it gives 100 mm². Check a closed loop as a solid and preserve explicit Solid validation on an open chain.

#### U21.7 · Verify the default inferred selection

The owner expects automatic selection on entry. Compare Datum Plane, Sketch placement, Line, Studio Spline and Extrude in the intended NX role, first with no selection and then with a valid preselection.

**Acceptance check** — Record the initial method, active input, menu position, hover cue, first accepted object and next input for each command. Separate inference of a method, point snapping, section selection and body output. Preserve an explicit choice. If several objects qualify, let the user choose.

### Evidence and handoff

- On the owner's PC, `dist/handovers/U21.html` contains the five original screenshots in the order supplied. It is a local, self-contained reference. The written cases above travel with the repository. Items 2 and 7 came from the written request.
- After resumption, record the first differing click and the expected and actual result. Retest Cancel, undo and native save/reopen where applicable. Include the before and after views, affected references and remaining gaps in the next HTML review.
- The command-dialog specialist follows the active input and the Sketch transition. Geometry selection checks tangent choice, spline points and sheet output. Visual consistency compares the position of Inferred, hover cues and sketch visibility. The lead follows the complete sequence and checks the defaults in item 7.
- Then return to the [imported-boundary comparison](docs/usability/PARITY-PLAN.md#order-for-the-next-comparisons). Keep the existing surface, monitor, assembly and exchange follow-ups in the queue. Drafting stays last.

[Team procedure](docs/ORCHESTRATION.md) · [Acceptance checks](docs/ACCEPTANCE.md) · [Full validation and replay](docs/VALIDATION.md) · [Previous review](docs/usability/U17.html)

## U20 baseline

| Identifier | What it controls |
| --- | --- |
| `0ace87790f5cb7889d650325a13493a07edc3e7d` | Reviewed program, test sources and installation content used by the one-file download. |
| `6504ccc4e33d230fb251760996652d2c60386ead` | Installer pinned to that program. Later commits publish the guides and measured results. |
| `a3ec0e67a38586dfef958601562e7a731cdb3e59359731ef5d44f819de6ae7da` | Normalized source fingerprint over 1,136 files. Check the [integrated record](docs/usability/evidence/U20.json) and the [installation receipt](docs/usability/evidence/U20-install.json). |
| `eb2c42dd312c35e2` | Staged application directory. All 624 application modules were imported from the installed copy and all 632 staged files matched. |

All [2,501 tests in 364 modules](docs/usability/U20-CHECKS.html) passed without skips. The same 538 cases passed on simulated screens at 150% and 200%. Five Guide runs passed from source and five from the installed build. [Nine reports](docs/usability/replay_selection.py) matched with `--display`. The [prior display failure and correction](docs/VALIDATION.md) remain attached to U16.

The documentation commit follows the program and installer commits. The installer targets program `0ace87790f5c`. Compare the complete [installation receipt](docs/usability/evidence/U20-install.json) before replacing an existing installation. The [U16 archive](docs/usability/evidence/U16.json) remains available for a controlled comparison.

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

Use the [Windows setup guide](bat/README.md) and [I0 review](docs/usability/I0.html). A new user needs only the current **Install.bat** from the repository. It checks the downloaded source and opens setup. The installed application includes First steps. The full engineering reviews are in the repository and private offline package. The normal installation copies public application files into an independent folder, uses its own settings and keeps existing application versions. A development shortcut follows the working folder in place, including its private models. Both use the [letter-free Windows icon](bat/AscendNX.ico).

The lead owns the installer revision. For a new build, commit the reviewed application files first, then run `python -IB verification/installer_pin.py HEAD --write` and commit the updated batch file as a second change. Publish both together. The download points to the immutable first commit so it can verify itself without a circular dependency. A fresh copy of the installer is required to select a new revision. A complete checkout uses the adjacent local source.

Before publication, run `.\run.cmd test` and the [offline installer checks](verification/check_installer.ps1) with `-Full`. After publication, fetch the raw file from GitHub into an empty folder. Verify the checksum, an unattended install into new paths and the shortcut after the temporary source has gone. Keep the post-publication result with the handover. A local test leaves T14 open until an independent offline system completes the same workflow.

### Local offline handover

On the development PC, look in `dist/U20` for `Ascend_NX-Windows-x64-offline.zip`, its `.zip.sha256` checksum and the separate `Ascend_NX-U20-verification.json` receipt. They are local artifacts. A clone omits them. The receipt associates the archive and published installer checks with a Git revision. It is separate so verification can run against the exact archive after it is sealed.

The separate `Ascend_NX-U20-examples.zip` contains 18 synthetic, editable practice projects and an illustrated guide. Extract it and open `Read me.html`. Use Ascend NX to open a copy of the chosen native project. The assembly example is the paired pins. The private robot stays outside both archives. Projects 15–18 cover two bore rims, a retained 14 mm Composite Curve, the original mesh rail and a 25% Swept seam. Open the copies after extraction and cancel each edit to return to the starting state. The installed program opened all 18 files through File → Open in one session with automated path choices. Copies of the originals were byte-identical after closing.

Compare the ZIP with its checksum before extracting to a new directory. Use **bat → Install Offline.bat** in the extracted `Ascend_NX` folder. Retain the earlier GPT_NX ZIP separately. The package contains the pinned runtime archive and synthetic examples. Keep it private pending the distribution review.

## Working copy

1. Use [Ascend NX.cmd](Ascend%20NX.cmd) or [Open Guide.cmd](examples/Open%20Guide.cmd) with the [pinned Windows runtime](runtime/README.md). No paid CAD software is needed. Keep the old offline ZIP separate.
2. Start with [base features](docs/usability/B0.html). Check the five illustrated tools and their [detailed limits](docs/usability/OPTIONS.html). The [B0 catalog](docs/usability/BASE-COMMANDS.html) distinguishes editor opening, valid creation and undo, and native edit checks. It retains the older requirements as a separate filter.
3. Follow the [original Guide review](docs/usability/U4.html) from datums to a nested sketch, solid and sheet operations, components, STEP and a direct edit. Review the physical desktop before signing off positions, timing and pointer feel.
4. Then open [the robot](examples/Open%20UR10e.cmd). The private `local-models` directory on the benchmark machine contains `UR10e.FCStd`, `UR10e-target.FCStd`, `UR10e-target.step` and `benchmark.json`. Keep them outside Git. A clean checkout opens an analytic arm. Use the [preparation steps](docs/guides/UR10E.md#move-the-tool) with an authorized copy of the source to reproduce the detailed arm.
5. Report the first unexpected action, the expected behavior and a small reproducible part through the relevant review. The feedback buttons save or copy text locally. They do not send it.

## Team and next work

The lead and three specialists returned their work. No active packet or escalation remains. The [role guide](docs/ORCHESTRATION.md#u20-assignments-and-follow-up) records the handoff and the front-end, geometry and visual responsibilities for a future team. A single lead can handle a small correction. A specialist must give the lead the exact proposed action before raising any permission request. Only the lead coordinates Git publication. The lead and three specialists were sufficient for U20. Always check availability before assigning the next packet.

## Historical holiday record

Everything below records the 23 December snapshot and its former recovery plan. The [26 December baseline](#u20-baseline) and [next checkpoint](#next-checkpoint) above supersede its working paths, priority and counts. Historical measurements remain intact.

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
