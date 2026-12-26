# Ascend NX handover

**26 December 2026 UTC · U12 handover.** The owner resumed development after the U8 break. U9–U12 address picking, command artwork, history and consumed sketches. M0 remains accepted at G4. Operator acceptance, M1–M4 and distribution review remain open. Drafting follows M4.

[One-page overview](docs/usability/HANDOVER.html) · [Current status](STATUS.md) · [HTML review](docs/usability/index.html) · [Command comparison](docs/usability/U12-COMMANDS.html) · [Verification](docs/VALIDATION.md) · [Agent instructions](AGENTS.md) · [Technology](docs/TECHNOLOGY.md)

## U12 baseline

| Item | How to identify or recover it |
| --- | --- |
| Repository | [Ascend_NX](https://github.com/stefanoKS/Ascend_NX) on `main`. Start with the latest documentation on that branch. Treat the next two IDs as code history. |
| Program | Git `c80d70ed77437058ec9ce374243dd3ef6f14e349`. The [Windows download](bat/Install.bat) uses this immutable tree. It includes the selection, history, sketch visibility, artwork and checkbox corrections. |
| Program and bootstrap | Git `58166e30007d704c4547c1e3a84cf1457f2e5d03`. [Verification inputs](verification/snapshot.py) hash to `45a35a2acda509f212a487b7dfd03f7a28bfa3bf3f44c82d19d0eefd5fb8423c`. The later handover changes are outside those inputs. |
| Runtime | Windows x64, FreeCAD 26.3.0 build 20261203, OCCT 8.0.2, Python 3.13.18, Qt and PySide6 6.11.3, NumPy 2.5.3 and SciPy 1.18.1. See [versions and notices](docs/TECHNOLOGY.md). Ascend NX can run offline without a commercial CAD seat. |
| Evidence | [U12 record](docs/usability/evidence/U12.json), [test browser](docs/usability/U12-CHECKS.html), [UI captures](docs/usability/evidence/U12-actions.json), [part trials](docs/usability/evidence/U12-base.json), [W0–W6](docs/usability/evidence/U12-walkthrough.json) and [installation checks](docs/usability/evidence/U12-install.json). The [installed Guide](docs/usability/evidence/U12-installed-walkthrough.json) uses the same application files as the tested source. Each record identifies its own input. |
| Private data | Preserve `local-models`, settings, the offline runtime archive, the separate `.runtime/expand20` prototype and local evidence. A Git clone cannot recover these. Keep real vendor CAD and converted robot projects out of commits and public packages. |

### What was completed

1. [I0](docs/usability/I0.html) and [C0](docs/usability/C0.html) delivered setup, the letter-free logo, examples beside their launchers, consolidated guides and the seven-folder project layout.
2. [U5](docs/usability/U5.html) added sidebar resizing, timeline and suppression controls, navigator columns and constraint inspection. It also covers click menus, view controls, the New dialog, English and Japanese, and light and dark themes. Language switching preserves the fitted preview at both simulated display scales.
3. [U6](docs/usability/U6.html) added direct sketch reentry, a grid, constraint access, arc methods, spline end conditions and dimension updates on Enter. Esc discards the unaccepted dimension. Finish Sketch returns to the caller.
4. [U7](docs/usability/U7.html) added empty spline input, eight Composite Curve rules and illustrated reference methods. A datum station can be measured from a curve end or tied to a point. The [curve guide](docs/usability/CURVE-INTERACTION.md) identifies the limits of each selection type.
5. [U8](docs/usability/U8.html) covers the compact Align window, active row, ellipsis, target, advanced selection, QuickPick and per-relation artwork. Auto Align accepts a drag or two picks. Cylindrical Joint separates translation and rotation. Small-window placement protects the center while picking and supports snapping back to the default.
6. [U9](docs/usability/U9.html) makes the timeline clickable and supports Ctrl jumps from the bar, Now and Time Stamp. Ctrl-click on a name retains multiple selection. Right-click the consuming feature and choose **Show Sketch**, or use the sketch's Show cell. Undo, native reopen and double-click editing preserve the selected model context. See [conditions that can still hide a sketch](docs/usability/NAVIGATOR-INTERACTION.md#show-a-section-after-extrude-or-revolve).
7. [U10](docs/usability/U10.html) exposes section, chain, tangent and sub-selection controls on supported command inputs. Exact cut positions use the pick point. A station can retain ordered edges through editing. Incomplete chain and stale popup guards prevent unintended changes. [Per-tool details](docs/usability/SELECTION-REVIEW.html) show the observed startup controls and the [curve guide](docs/usability/CURVE-INTERACTION.md) covers geometric limits.
8. [U11](docs/usability/U11.html) documents the original illustrations, command aliases, type filters, option icons, construction methods and popup sizing. Checkboxes adapt to the current caption when panels or languages change.
9. [U12](docs/usability/U12.html) ties the new controls to native and STEP exercises, the [robot verification](docs/usability/evidence/U12-robot.json) and a private Windows installation. The [rule replay](docs/usability/evidence/U12-switches.json) covers 297 choices and 32 input changes. [Six direct edits](docs/usability/evidence/U12-direct.json) distinguish one selected bore from two. Preserve [U8](docs/usability/evidence/U8.json) as the previous baseline.

### How to read the results

All [2,302 tests in 340 modules](docs/usability/U12-CHECKS.html) passed in 2,039.216 seconds with no skips. The [ordered test names](docs/usability/evidence/U12-tests.json) matched independent discovery and included 110 new cases. Display checks repeated 364 of these tests at both 150% and 200% simulated scaling. The [Guide workflow](docs/usability/evidence/U12-walkthrough.json) completed five times from source and [five times after installation](docs/usability/evidence/U12-installed-walkthrough.json), including STEP exchange, undo and reopen. All 23 [setup checks](docs/usability/evidence/U12-install.json) passed here. All 613 staged files matched the expected contents, and the installed interpreter imported all 605 application modules.

The [command review](docs/usability/U12-COMMANDS.html) contains 476 catalog commands, 120 choices and 43 other controls. It includes 500 distinct Siemens references and the captured states of six shortcut menus. The route and command checks use U12. Per-command notes and the set of Siemens links come from U8. Open the [selection review](docs/usability/SELECTION-REVIEW.html) for U12 input labels, types and rules. At command start, 441 option dialogs opened. Of the 199 remaining rows, 197 became available after changing modes. The internal `extrude.plane` and `resize_blend.end_plane` fields remain inactive. Another 172 checks cover datum and WCS methods, and 77 cover assembly constraints. The [gallery](docs/usability/U11.html#tools) contains 671 examples across seven groups. Try the [12 icon pairs](docs/usability/ICON-REVIEW.html) with both palettes. Some Siemens topics are related references. The presence of a type in NXOpen cannot confirm its visual layout.

The 190 part panels opened on the base fixture. Of these, 83 supported immediate creation and undo. Studio Spline now starts empty, accounting for the difference from B0’s 84. Separately, 189 saved examples reopened, restored the expected edit preview and cancelled without changing the model. The independent copy example retained no editable source. Counts overlap. Use an individual test to establish a changed parameter, preserved mate or invalid-input guarantee.

### Why saved boundaries matter

For a [bounded extrusion](docs/usability/evidence/U10-span.json), a 12 mm rail crosses three lines at X = 3, 8 and 10 mm. A click between 3 and 8 makes a 5 × 2 mm sheet. A preflight found that deleting the 8 mm line could silently use 10 mm. New selections store the cutting edges on each side. Removing the 8 mm line now rejects the parent edit and leaves the sheet at 10 mm². The separate spline regression checks ordered crossings and coordinates because adjacent spans can have identical lengths.

U8 had no saved Stop at Intersection rows. Unpublished development files made with incomplete rows before `bc4a7df` can fail to regenerate. For those files, preserve the original and use the exact earlier build on a copy to remove the dependent feature. Recreate the span with the current software. Do not edit native references by hand. This change leaves ordinary U8 feature records alone.

The development PC also has six local demonstration projects under `dist/U12/Examples`. Open the numbered files in Ascend NX. The first three exercise the plate. The fourth has a shared sketch with three cutters. In the fifth, use **Move Face** with a 2 mm X translation. Pick the wall of the left bore using **Coaxial Faces**, undo, then repeat using **Equal Radius**. Compare [both results](docs/usability/SELECTION-REVIEW.html?rule=Equal%20radius#move_face/face). The sixth example is an open three-segment sketch. Choose **Extrude → Sheet** with a 2 mm depth. Compare [Single](docs/usability/SELECTION-REVIEW.html?rule=Single#extrude/section), [Tangent](docs/usability/SELECTION-REVIEW.html?rule=Tangent#extrude/section) and [Connected](docs/usability/SELECTION-REVIEW.html?rule=Connected#extrude/section) at the same point. Expected areas are 32, 64 and 88 mm². The projects and the local `Ascend_NX-U12-examples.zip` under `dist/U12` stay outside the repository and installer.

### Outstanding work

- Physical comparison of a real user’s NX role, menus, pointer timing, viewport rendering and monitor scaling. English remains in some annotations and diagnostics. No live side-by-side NX interaction comparison was recorded in this cycle.
- Individual command coverage, including multi-segment selection, remaining Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken settings, and restrictions on free-form contact and joint controls. Consult the [surface audit](docs/usability/NX-SURFACE-AUDIT.md) and [assembly audit](docs/usability/ASSEMBLY-OPTIONS.md).
- Independent clean Windows qualification, operator sign-off and distribution review. The [UR10e return](docs/guides/UR10E.md#independent-nx-import-and-return) retained structure and pose but has a mass-property discrepancy, changed face partitions and labels, and one native storage correction. These are earlier results. The benchmark does not control hardware.
- Cross-part extraction remains a separate unmerged experiment. Preserve old native files before enabling new sketch records or joint types. Older readers may reject them. FCStd retains native authoring history. STEP exchanges supported geometry and product structure without restoring feature history or assembly mates.

## Next checkpoint

Use the [per-command plan](docs/usability/PARITY-PLAN.md). Begin with a reproducible part, the active input, the first unexpected action and a measured result. Keep the robot check second. A different explicit priority supersedes this order.

1. Inspect `git status --short --branch`, `git log -1` and local work before edits. Compare the [source record](docs/usability/evidence/U12.json) and the pinned runtime. Read [AGENTS.md](AGENTS.md), [the plan](PLAN.md) and [orchestration](docs/ORCHESTRATION.md).
2. Start an authorized implementation session with `.\run.cmd test` using an isolated profile. Preserve M0 and dated reports. Reproduce the requested issue against the [operator checks](docs/ACCEPTANCE.md#operator-review-checks). Record the NX version, role, starting selection, keys and visible result. Use official help first.
3. Retest the original failing case, an invalid input, cancel, undo, save and reopen. Then repeat the [verification procedure](verification/README.md) on the integrated candidate, including the uninterrupted Guide session. Only affected external transfers require a new authorized reference session.
4. Record verified scope, remaining questions and owner input in a new HTML review. Keep the current records available for comparison. No additional milestone follows automatically.

## Where the code moved

The [source map](src/README.md) lists the new entry points. All application packages now live in `src`. Tests and verification remain at the root. Run `.\run.cmd test` from the project directory. Use the pinned interpreter and the new [runtime entry point](runtime/entry.py) for custom source-tree commands. The installed launcher and icon retain their paths under `bat`.

The [examples](examples/README.md) contain all seven sample launchers. Old shortcuts or scripts pointing to `Open Guide.cmd` at the root must point to `examples\Open Guide.cmd`. The same applies to the six other sample commands. The main launcher, developer launcher and desktop shortcut still use their original paths. Imported internal modules that moved to subpackages require updated import paths.

User guides moved to `docs/guides`. The two PDF reports and two spreadsheets moved to `docs/reports`. The dated inventory uses its original paths. The unmerged prototype and user data stay in their local folders. If a comparison requires the original layout, use commit `7195ca3` in a separate checkout. Avoid replacing the working folder or its local data.

## Installation and updates

Use the [Windows setup guide](bat/README.md) and [I0 review](docs/usability/I0.html). A new user needs only the current **Install.bat** from the repository. It checks the downloaded source and opens setup. The installed application includes First steps. The full engineering reviews are in the repository and private offline package. The normal installation copies public application files into an independent folder, uses its own settings and keeps existing application versions. A development shortcut follows the working folder in place, including its private models. Both use the [letter-free Windows icon](bat/AscendNX.ico).

The lead owns the installer revision. For a new build, commit the reviewed application files first, then run `python -IB verification/installer_pin.py HEAD --write` and commit the updated batch file as a second change. Publish both together. The download points to the immutable first commit so it can verify itself without a circular dependency. A fresh copy of the installer is required to select a new revision. A complete checkout uses the adjacent local source.

Before publication, run `.\run.cmd test` and the [offline installer checks](verification/check_installer.ps1) with `-Full`. After publication, fetch the raw file from GitHub into an empty folder. Verify the checksum, an unattended install into new paths and the shortcut after the temporary source has gone. Keep the post-publication result with the handover. A local test leaves T14 open until an independent offline system completes the same workflow.

### Local offline handover

On the development PC, look in `dist/U12` for `Ascend_NX-Windows-x64-offline.zip`, its `.zip.sha256` checksum and the separate `Ascend_NX-U12-verification.json` receipt. They are local artifacts. A clone omits them. The receipt associates the archive and published installer checks with a Git revision. It is separate so verification can run against the exact archive after it is sealed.

Compare the ZIP with its checksum before extracting to a new directory. Use **bat → Install Offline.bat** in the extracted `Ascend_NX` folder. Retain the earlier GPT_NX ZIP separately. The package contains the pinned runtime archive and synthetic examples. Keep it private pending the distribution review.

## Working copy

1. Use [Ascend NX.cmd](Ascend%20NX.cmd) or [Open Guide.cmd](examples/Open%20Guide.cmd) with the [pinned Windows runtime](runtime/README.md). No paid CAD software is needed. Keep the old offline ZIP separate.
2. Start with [base features](docs/usability/B0.html). Check the five illustrated tools and their [detailed limits](docs/usability/OPTIONS.html). The [B0 catalog](docs/usability/BASE-COMMANDS.html) distinguishes editor opening, valid creation and undo, and native edit checks. It retains the older requirements as a separate filter.
3. Follow the [original Guide review](docs/usability/U4.html) from datums to a nested sketch, solid and sheet operations, components, STEP and a direct edit. Review the physical desktop before signing off positions, timing and pointer feel.
4. Then open [the robot](examples/Open%20UR10e.cmd). The private `local-models` directory on the benchmark machine contains `UR10e.FCStd`, `UR10e-target.FCStd`, `UR10e-target.step` and `benchmark.json`. Keep them outside Git. A clean checkout opens an analytic arm. Use the [preparation steps](docs/guides/UR10E.md#move-the-tool) with an authorized copy of the source to reproduce the detailed arm.
5. Report the first unexpected action, the expected behavior and a small reproducible part through the relevant review. The feedback buttons save or copy text locally. They do not send it.

## Team and next work

The lead and three specialists returned their work. No active packet or escalation remains. The [role guide](docs/ORCHESTRATION.md#u12-assignments-and-follow-up) records the handoff and the front-end, geometry and visual responsibilities for a future team. A single lead can handle a small correction. A specialist must give the lead the exact proposed action before raising any permission request. Only the lead coordinates Git publication. The lead and three specialists were sufficient for U12. Always check availability before assigning the next packet.

## Historical holiday record

Everything below records the 23 December snapshot and its former recovery plan. The [26 December baseline](#u12-baseline) and [next checkpoint](#next-checkpoint) above supersede its working paths, priority and counts. Historical measurements remain intact.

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
