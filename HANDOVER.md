# Ascend NX handover

**26 December 2026 UTC · U16 integrated build and U17 assembly verification.** The owner resumed the project after U8. Use `main` and check the measured source before continuing. M0 remains accepted. The next review is U18.

[One-page overview](docs/usability/HANDOVER.html) · [Current status](STATUS.md) · [HTML review](docs/usability/index.html) · [Command comparison](docs/usability/U16-COMMANDS.html) · [Verification](docs/VALIDATION.md) · [Agent instructions](AGENTS.md) · [Technology](docs/TECHNOLOGY.md)

## U16 baseline

| Identifier | What it controls |
| --- | --- |
| `4f7d6ff8c1c645c513a637808239b434bd0ef279` | Reviewed program, test sources and installation content used by the one-file download. |
| `5d8f0b2102f31ffbde7fc5ce5c2538249923a58a` | Installer pinned to that program. Later commits publish the guides and measured results. |
| `a642007c9c03936459de6e9c4978b00ec6ee816e32271dfd1f906d229f97e76b` | Normalized source fingerprint over 1,128 files. Check the [integrated record](docs/usability/evidence/U16.json) and the [installation receipt](docs/usability/evidence/U16-install.json). |
| `ba1f6bc4f9f3d909` | Staged application directory. All 622 application modules were imported from the installed copy and all 630 staged files matched. |

All [2,469 tests in 358 modules](docs/usability/U16-CHECKS.html) passed with no skips. At both 150% and 200%, all 506 repeated tests passed. The first two display runs failed on a real obstruction. The previous Start field was still intercepting the pointer. The fix removes preview dimensions and the handle during a pending pick, retaining the checkbox and values for the next valid preview. Never release the earlier `0decd9c5e578` candidate.

### Where to start

1. Read the [selection guide](docs/usability/SELECTION-GUIDE.md) and [open the current review](docs/usability/index.html). On a two-bore plate, verify the timeline changes the solid, restore the sketch and enter sketch editing. Check the [four-feature trial at positions 2–4](docs/usability/evidence/U16-history.json).
2. Check [region and member edits](docs/usability/U13.html), [feature-spanning stations](docs/usability/U14.html), [face and edge intent](docs/usability/U15.html) and [small controls](docs/usability/U16.html). The click target must agree with the saved source. Use a valid edit, an invalid edit, cancellation or undo, and a native reopen.
3. Check the [assembly trial](docs/usability/U17.html) after the part. Repeating one definition across two occurrences retains four mates. Change the plate’s HalfSpacing and inspect both pins. Read [what the STEP files proved](docs/EXCHANGE.md) before interpreting any round trip.
4. Keep private models and all vendor installation data outside Git. [U17 robot measurements](docs/usability/evidence/U17-robot.json) contain numerical results only. Do not overwrite the local start pose. Use a fresh destination for a new benchmark.

## Next checkpoint

Start [U18](docs/usability/PARITY-PLAN.md) from a reproducible user action on a representative part. Recheck the first surprising result against official NX 2406 help and the selected role. A good first case is a branched profile next to a split imported cylinder. Measure actual membership and command feedback. An existing menu or a passing analytic example cannot establish full equivalence. Physical display testing, production interchange, T14 and the release gates are still open. No drafting work is authorized before M4.

[Team procedure](docs/ORCHESTRATION.md) · [Acceptance checks](docs/ACCEPTANCE.md) · [Full validation and replay](docs/VALIDATION.md) · [Previous review](docs/usability/U12.html)

## Where the code moved

The [source map](src/README.md) lists the new entry points. All application packages now live in `src`. Tests and verification remain at the root. Run `.\run.cmd test` from the project directory. Use the pinned interpreter and the new [runtime entry point](runtime/entry.py) for custom source-tree commands. The installed launcher and icon retain their paths under `bat`.

The [examples](examples/README.md) contain all seven sample launchers. Old shortcuts or scripts pointing to `Open Guide.cmd` at the root must point to `examples\Open Guide.cmd`. The same applies to the six other sample commands. The main launcher, developer launcher and desktop shortcut still use their original paths. Imported internal modules that moved to subpackages require updated import paths.

User guides moved to `docs/guides`. The two PDF reports and two spreadsheets moved to `docs/reports`. The dated inventory uses its original paths. The unmerged prototype and user data stay in their local folders. If a comparison requires the original layout, use commit `7195ca3` in a separate checkout. Avoid replacing the working folder or its local data.

## Installation and updates

Use the [Windows setup guide](bat/README.md) and [I0 review](docs/usability/I0.html). A new user needs only the current **Install.bat** from the repository. It checks the downloaded source and opens setup. The installed application includes First steps. The full engineering reviews are in the repository and private offline package. The normal installation copies public application files into an independent folder, uses its own settings and keeps existing application versions. A development shortcut follows the working folder in place, including its private models. Both use the [letter-free Windows icon](bat/AscendNX.ico).

The lead owns the installer revision. For a new build, commit the reviewed application files first, then run `python -IB verification/installer_pin.py HEAD --write` and commit the updated batch file as a second change. Publish both together. The download points to the immutable first commit so it can verify itself without a circular dependency. A fresh copy of the installer is required to select a new revision. A complete checkout uses the adjacent local source.

Before publication, run `.\run.cmd test` and the [offline installer checks](verification/check_installer.ps1) with `-Full`. After publication, fetch the raw file from GitHub into an empty folder. Verify the checksum, an unattended install into new paths and the shortcut after the temporary source has gone. Keep the post-publication result with the handover. A local test leaves T14 open until an independent offline system completes the same workflow.

### Local offline handover

On the development PC, look in `dist/U16` for `Ascend_NX-Windows-x64-offline.zip`, its `.zip.sha256` checksum and the separate `Ascend_NX-U16-verification.json` receipt. They are local artifacts. A clone omits them. The receipt associates the archive and published installer checks with a Git revision. It is separate so verification can run against the exact archive after it is sealed.

The separate `Ascend_NX-U16-examples.zip` contains 14 synthetic, editable practice projects and an illustrated guide. Extract it and open `Read me.html`. Use Ascend NX to open a copy of the chosen native project. The assembly example is the paired pins. The private robot stays outside both archives.

Compare the ZIP with its checksum before extracting to a new directory. Use **bat → Install Offline.bat** in the extracted `Ascend_NX` folder. Retain the earlier GPT_NX ZIP separately. The package contains the pinned runtime archive and synthetic examples. Keep it private pending the distribution review.

## Working copy

1. Use [Ascend NX.cmd](Ascend%20NX.cmd) or [Open Guide.cmd](examples/Open%20Guide.cmd) with the [pinned Windows runtime](runtime/README.md). No paid CAD software is needed. Keep the old offline ZIP separate.
2. Start with [base features](docs/usability/B0.html). Check the five illustrated tools and their [detailed limits](docs/usability/OPTIONS.html). The [B0 catalog](docs/usability/BASE-COMMANDS.html) distinguishes editor opening, valid creation and undo, and native edit checks. It retains the older requirements as a separate filter.
3. Follow the [original Guide review](docs/usability/U4.html) from datums to a nested sketch, solid and sheet operations, components, STEP and a direct edit. Review the physical desktop before signing off positions, timing and pointer feel.
4. Then open [the robot](examples/Open%20UR10e.cmd). The private `local-models` directory on the benchmark machine contains `UR10e.FCStd`, `UR10e-target.FCStd`, `UR10e-target.step` and `benchmark.json`. Keep them outside Git. A clean checkout opens an analytic arm. Use the [preparation steps](docs/guides/UR10E.md#move-the-tool) with an authorized copy of the source to reproduce the detailed arm.
5. Report the first unexpected action, the expected behavior and a small reproducible part through the relevant review. The feedback buttons save or copy text locally. They do not send it.

## Team and next work

The lead and three specialists returned their work. No active packet or escalation remains. The [role guide](docs/ORCHESTRATION.md#u16-assignments-and-follow-up) records the handoff and the front-end, geometry and visual responsibilities for a future team. A single lead can handle a small correction. A specialist must give the lead the exact proposed action before raising any permission request. Only the lead coordinates Git publication. The lead and three specialists were sufficient for U16. Always check availability before assigning the next packet.

## Historical holiday record

Everything below records the 23 December snapshot and its former recovery plan. The [26 December baseline](#u16-baseline) and [next checkpoint](#next-checkpoint) above supersede its working paths, priority and counts. Historical measurements remain intact.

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
