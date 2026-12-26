# Ascend NX handover

**26 December 2026 · Start here.** The owner resumed development after the holiday handover. Use the [review](docs/usability/index.html), [gate definitions](docs/usability/GATES.md) and [verification record](docs/VALIDATION.md) for current decisions. The December 23 material below preserves the older evidence and recovery steps.

## Where the code moved

The [source map](src/README.md) lists the new entry points. All application packages now live in `src`. Tests and verification remain at the root. Run `.\run.cmd test` from the project directory. Use the pinned interpreter and the new [runtime entry point](runtime/entry.py) for custom source-tree commands. The installed launcher and icon retain their paths under `bat`.

The [examples](examples/README.md) contain all seven sample launchers. Old shortcuts or scripts pointing to `Open Guide.cmd` at the root must point to `examples\Open Guide.cmd`. The same applies to the six other sample commands. The main launcher, developer launcher and desktop shortcut still use their original paths. Imported internal modules that moved to subpackages require updated import paths.

User guides moved to `docs/guides`. The two PDF reports and two spreadsheets moved to `docs/reports`. The dated inventory uses its original paths. The unmerged prototype and user data stay in their local folders. If a comparison requires the original layout, use commit `7195ca3` in a separate checkout. Avoid replacing the working folder or its local data.

## Installation and updates

Use the [Windows setup guide](bat/README.md) and [I0 review](docs/usability/I0.html). A new user needs only **Install.bat** from the repository. It checks the downloaded source and opens setup. The normal installation copies public application files into an independent folder, uses its own settings and keeps existing application versions. A development shortcut follows the working folder in place, including its private models. Both use the [letter-free Windows icon](bat/AscendNX.ico).

The lead owns the installer revision. For a new build, commit the reviewed application files first, then run `python -IB verification/installer_pin.py HEAD --write` and commit the updated batch file as a second change. Publish both together. The download points to the immutable first commit so it can verify itself without a circular dependency. A fresh copy of the installer is required to select a new revision. A complete checkout uses the adjacent local source.

Before publication, run `.\run.cmd test` and the [offline installer checks](verification/check_installer.ps1) with `-Full`. After publication, fetch the raw file from GitHub into an empty folder. Verify the checksum, an unattended install into new paths and the shortcut after the temporary source has gone. Save results in the current review. A local test leaves T14 open until an independent offline system completes the same workflow.

## Working copy

1. Use [Ascend NX.cmd](Ascend%20NX.cmd) or [Open Guide.cmd](examples/Open%20Guide.cmd) with the [pinned Windows runtime](runtime/README.md). No paid CAD software is needed. Keep the old offline ZIP separate.
2. Start with [base features](docs/usability/B0.html). Check the five illustrated tools and their [detailed limits](docs/usability/OPTIONS.html). The [catalog](docs/usability/BASE-COMMANDS.html) distinguishes editor opening, valid creation and undo, and native edit checks. It retains the older requirements as a separate filter.
3. Follow the [Guide review](docs/usability/U4.html) from datums to a nested sketch, solid and sheet operations, components, STEP and a direct edit. Review the physical desktop before signing off positions, timing and pointer feel.
4. Then open [the robot](examples/Open%20UR10e.cmd). The private `local-models` directory on the benchmark machine contains `UR10e.FCStd`, `UR10e-target.FCStd`, `UR10e-target.step` and `benchmark.json`. Keep them outside Git. A clean checkout opens an analytic arm. Use the [preparation steps](docs/guides/UR10E.md#move-the-tool) with an authorized copy of the source to reproduce the detailed arm.
5. Report the first unexpected action, the expected behavior and a small reproducible part through the relevant review. The feedback buttons save or copy text locally. They do not send it.

## Team and next work

The lead owns integration and publication. The front end, geometry and visual specialists completed their current packets. All three acknowledged [lead review before permission requests](docs/ORCHESTRATION.md#lead-confirmation-before-escalation). Keep ownership explicit and send the exact proposed action to the lead first. Each new gate needs a browser-readable report with current behavior, next test and requested input.

Prioritize model changes that produce unexpected geometry or lose picks. Record each tool's settings, required picks and limitations in the [option sheets](docs/usability/BASE-OPTIONS.md). Review the [separate STEP measurements](docs/guides/UR10E.md#independent-nx-import-and-return) before accepting mass-property claims. Keep the cross-part prototype isolated. Drafting, live robot control and operator sign-off remain outside this checkpoint.

## Historical holiday record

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

## Next checkpoint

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
