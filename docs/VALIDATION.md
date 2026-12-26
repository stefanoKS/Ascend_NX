# What the recorded tests establish

## 26 December 2026 · Ascend NX

### I0 · Windows setup

The [I0 measurements](usability/evidence/I0.json) cover a published installer downloaded into an otherwise empty folder on the development PC. It fetched and checked its source and the official 361,281,290-byte archive. Setup took 73.5 seconds. After the temporary source was removed, copies of the resulting Windows shortcut opened a blank design, Guide, an analytic training arm and a STEP file. The working-copy shortcut also passed. A separate wrong-checksum trial stopped before extracting the application.

The [isolated setup checks](../verification/check_installer.ps1) passed 23 assertions using a local archive. The [installed walkthrough](usability/evidence/I0-walkthrough.json) completed all five trials using 288 application modules from the installed build. All 539 staged files matched the snapshot after normalizing line endings. Test inputs came from an isolated copy. The development machine already has NX. T14 remains open.

The [I0 regression](usability/evidence/I0-tests.json) passed 2,038 distinct tests in 1,544.023 seconds with no skips. The test list matched an independent discovery of all 309 test modules in order. It includes seven installation tests. One previous glyph test now checks the new icon and another checks the generated Windows artwork.

### U4 · Integrated usability

The [U4 test record](usability/evidence/U4.json) identifies the source by the hash of the inputs in [snapshot.py](../verification/snapshot.py). This includes the code, tests, launchers and selected evidence and fixtures. Review text and a Git commit ID identify different artifacts. The original [datum record](evidence/m0.json) is unchanged. Tests used a private Windows profile and the [pinned runtime](TECHNOLOGY.md).

| Check | Measured result | Limits |
| --- | --- | --- |
| [Pre-change discovery](usability/evidence/U0.json) | 1,521 passed in 1,081.115 s on the 804-input holiday source. | Establishes the pre-change baseline. |
| [Full regression](usability/CHECKS.html) | 2,030 unique passes in 1,494.151 s on 964 inputs. No skips. All cases matched the independently discovered names in order. | [Every case](usability/evidence/U4-tests.json) is listed. Counts include repeated subjects and cannot be converted to a percentage of NX functionality. |
| [Display scaling](usability/evidence/U4.json) | 141 checks passed at 150% and 141 at 200%. These runs used 2560 × 1440 and 3840 × 2160 simulated displays. | The two suites repeat the same tests. Physical monitor changes, driver behavior and user preference remain open. |
| [Fresh source check](usability/evidence/U4-offline.json) | A fresh working folder with the same source hash installed the pinned runtime offline. Eight hidden Windows launches and 28 selected tests passed on repeat. | An initial Guide launch reported ready but failed the combined exit and output check. The original exit code was not captured. The same sequence and four more Guide launches with new profiles passed. Cause undetermined. Same PC, no independent machine. |
| [Guide W0–W6](usability/evidence/U4-walkthrough.json) | A warm-up followed by five complete passes. The median was 9.157 s. Each pass covered modeling, assembly, save, STEP and direct editing. | Offscreen commands, geometry assertions, screenshot checkpoints and automated file choices. Startup and operator time are excluded. |
| [Part editor benchmark](usability/evidence/B0.json) | 472 catalog entries, 459 distinct ribbon commands, 190 editors opened, 84 operations created and undone, 189 native previews verified after reopen. | The cases overlap. Independent extraction has no parent feature to edit. See [specific options and limits](usability/BASE-OPTIONS.md). |
| [NX surface comparison](usability/evidence/B0-nx.json) | NX 2406.1700 imported the five AP242 children into six native files and returned AP214 with three sheets and two solids. A new fixture run rechecked the actual returned file. | One example per operation. Surface boundaries and numerical options outside these examples need separate checks. |
| [UR10e](guides/UR10E.md) | Native joints, poses, rejection, undo and reopen. The integrated repeat took 337.567 s and matched the earlier trial. A separate AP242 → NX → AP214 exchange retained seven occurrences, 23 solids and the solved flange position. | The [paired measurements](usability/evidence/B1-nx.json) record changes in volume estimates, labels, face partitioning and one native storage correction. No controller or collision checks. |

To repeat the checks, run `.\run.cmd test` and the [base commands](usability/BASE-OPTIONS.md#reproduce-the-checks). Run `.\run.cmd walkthrough --short` for a quick check. The full walkthrough writes into `docs/evidence`, so use a disposable copy. The recorded full run used an isolated source copy, offscreen Qt and five timed trials. [UR10e reproduction](guides/UR10E.md#repeat-privately) needs an authorized download. [Gate criteria](usability/GATES.md) distinguish engineering results from operator decisions.

## Prior evidence

**Holiday checkpoint · 23 December 2026 UTC**

This review uses saved reports, local logs, file metadata and source digests. No CAD process, automated test, benchmark, package build or NX session ran for this documentation update. [Status](../STATUS.md) and the [handover](../HANDOVER.md) distinguish the available copies.

## Which result belongs to which copy

| Evidence | Observations | How to interpret the result |
| --- | --- | --- |
| [M0 G4](evidence/m0.json) | 35 tests, 39 planning rows, T00 | The datum prerequisite passed. |
| [Datum settings revision 2](evidence/datum-settings.json) | 85 tests in 26.781 s, including the [62-method and 12-WCS-mode sweep](guides/DATUM-SETTINGS.md#verification) | Later datum snapshot. Test counts across revisions overlap. |
| [Offline trial](evidence/offline.json) at 18:48:15 | 856 manifest entries, five launch checks and one selected test run, all exit codes zero | Earlier package on the development PC. |
| [Full verification](evidence/regression.json) started 19:47:56 | 1,508 passes in 955.109 s on Windows 11 AMD64, Qt offscreen | Latest completed full run. The [action record](evidence/actions.json) carries the same source digest. |
| Subsequent workspace | 46 checks in 17.763 s and 29 in 11.118 s. Six fully qualified test names occur in both logs, giving 69 distinct tests. | Local [Extract Geometry](guides/EXTRACTION.md), UI and trim changes. The two runs cover different points in development. |
| Interrupted verification | 868 lines end in successful results. The next line begins `test_multiple_support_picks_and_derived_curves` without a result. | Stopped on request. No final pass or failure can be inferred. The last published reports remain the earlier ones. |
| Separate prototype | Six new checks in 2.508 s and nine existing checks in 4.503 s | Only for the [prototype copy](../HANDOVER.md#cross-part-extraction). No integrated result. |

The [local inventory](HANDOVER-FILES.md) identifies the corresponding log names and checksums. The program’s [snapshot procedure](../verification/snapshot.py) uses normalized line endings and relative paths. Its input includes the planning register, selected evidence and fixtures. A fingerprint identifies content. It cannot reconstruct missing files.

| Source set | SHA-256 fingerprint |
| --- | --- |
| Offline trial | `62cb9edea55517c69b37a5d674c97316cec3970d71fd0adc0f9d9673632f8d21` |
| Completed verification | `80f44e2ee5cd9b1473b965ed856cccdb15b7db68060c2b08b90ab9c8f445376a` |
| Workspace at pause, 804 inputs | `4162c71a93c2b3e26b0d21a96ece31f3138c29f1c6dbf7065e06faf86638d0bc` |

## Command evidence

The [register](FEATURES.md), [command index](COVERAGE.md) and [individual examples](ACTIONS.md) answer different questions. The first defines scope. The second classifies evidence for each row. The third records actions, observations, recovery and limits. The [workbook](reports/GPT_NX-feature-evidence-2026-12-23.xlsx) joins them by ID and keeps the original ratings. [M077](guides/EXTRACTION.md) has subsequent evidence and remains Limited in the published index.

| Stage | G4 | Exercised | Limited | Review | Deferred | Total | NX sample matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M0 | 39 | 0 | 0 | 0 | 0 | 39 | 6 |
| M1 | 0 | 33 | 6 | 0 | 0 | 39 | 19 |
| M2 | 0 | 63 | 140 | 0 | 0 | 203 | 128 |
| M3 | 0 | 32 | 27 | 0 | 0 | 59 | 41 |
| M4 | 0 | 0 | 5 | 0 | 0 | 5 | 0 |
| Extended | 0 | 3 | 149 | 0 | 0 | 152 | 115 |
| Review | 0 | 0 | 34 | 2 | 0 | 36 | 20 |
| M5 | 0 | 0 | 0 | 0 | 23 | 23 | 0 |
| **Total** | **39** | **131** | **361** | **2** | **23** | **556** | **329** |

G4 is the accepted datum gate. Exercised means a passing command or surrounding workflow. Limited means partial geometry support, approximation or open verification. No rows were classified Pending. Review ratings cover F018 Parasolid and F019 native NX part exchange. Deferred covers drawing work. The 306 M1–M4 examples include 178 Limited rows. The [local ribbon sample](NX-SOURCES.md) measures correspondence only. None of these counts establishes an NX parity percentage.

## Independent STEP checks

The following reports record GPT_NX exports processed in NX 2406.1700 and remeasured after return. Each row counts transfer cases. The two Guide rows share a first stage. Count the second-stage edits once. Do not add the [earlier AP214 demonstration](evidence/nx2406-roundtrip.json) again.

| Report | Cases | What was checked |
| --- | ---: | --- |
| [Guide](evidence/nx2406-output.json) | 6 | AP203, AP214 and AP242, each in mm and inches. Six definitions, six occurrences and five solids returned per case. |
| [Shapes and curves](evidence/nx2406-shapes.json) | 7 | Linkage, rotor, vane, mixed geometry, paths and paths with stock. Scope varies by case. |
| [Local bodies with child components](evidence/nx2406-local.json) | 3 | Each inch case returned three definitions, six occurrences, nine solids and two sheets. |
| [Hole series](evidence/nx2406-series.json) | 3 | The three solids survived a change in how geometric items were grouped. |
| [Linear stage](evidence/nx2406-stage.json) | 3 | Seven placed occurrences, eight solids and repeated supports and rails at the solved position. |
| [Indexed plates](evidence/nx2406-moves.json) | 6 | Three solids and three sheets, with or without three arcs. |
| [Edited Guide](evidence/nx2406-seat.json) | 6 | Each input traces to a prior Guide return. Recreate four mates locally, edit, reopen, edit again, resend and measure. |
| [Extracted sheets](evidence/nx2406-extract.json) | 3 | Later workspace evidence. Eight returned faces per case, including a trimmed cubic sheet and a fillet. |
| **Returned cases** | **37** | **Eight report families.** |

Separately, the [NX-authored input report](evidence/nx2406-schemas.json) includes nine files. Each of three schema variants supplied a metric block, an inch block and a Guide assembly. The three groups cover AP203 edition 2 and AP242 editions 1 and 2. They are input checks only.

**Edited Guide.** All six first-return digests match the corresponding seating inputs. Each seated pin retained one rotational degree of freedom with a shoulder contact area of 39π mm². The 75 mm spacing survived reopen and the final spacing was 78 mm. The 30 returned solids had zero measured symmetric difference at the test tolerance. Maximum measured centroid error was below 1.08 × 10⁻¹¹ mm. See the [operator steps](guides/SEAT-COMPONENTS.md) and [measurement procedure](EXCHANGE.md#edit-and-return-an-imported-assembly).

**Extracted sheets.** Each return omitted a parameter curve on the planar spline cap. Each read reported one recovery, using the checked 3D trim edges. No outgoing case required recovery. Maximum area error was below 0.000001 mm² per face. The [limited repair](EXCHANGE.md#extracted-sheets) applies to an isolated affine spline sheet and excludes solid faces and general curved spline supports.

Names, colors, representation grouping and surface parameterization may change. Save a native FCStd master for editable features, expressions and mates. STEP transfers supported geometry and structure. It cannot restore the originating NX construction history. The [exchange contract](EXCHANGE.md) gives thresholds and repeat procedures.

## Offline package

The existing `dist/GPT_NX-Windows-x64-offline.zip` is 368,961,631 bytes. Its file SHA-256 is `cf438499a9b2e5ffc2a7094d234429e63c5c28a5cb4c52f526474e6573214f8f`. This digest identifies the ZIP itself. The source and [runtime](../runtime/README.md) digests identify different inputs.

The test used a fresh directory, an isolated process environment and offline setup on the development PC. It launched blank, Guide, Four Bar, Linear Stage and the Guide STEP file, then ran selected tests. The later STEP Guide and Indexed Plates launchers are absent. No separate clean Windows host or network capture was used. T14 remains open.

## Durability and performance

| Recorded trial | Result | Limit |
| --- | --- | --- |
| [Extended endurance](evidence/endurance-extended.json) | 250 Guide and 250 bar cycles in 609.248 s. Maximum volume errors 0 and approximately 7.28 × 10⁻¹² mm³. Zero documents remained open. | Two specific fixtures. The report also records working set, private memory and handles. Startup and final values differ, so a general memory-stability claim would require further measurements. |
| [Assembly benchmark](evidence/performance.json) | 50.95 frames/s orbit for 500 repeated boxes. 95th percentiles were 25.501 ms for hover, 103.353 ms for plate preview and 37.301 ms for the 100-instance commit. | Windows 11, RTX 3090, VTK, 1676 × 869 viewport. These timings belong to the named earlier source and fixture. |

## Acceptance still open

| Tests | Evidence to retain or obtain after an explicit restart |
| --- | --- |
| T00 | Preserve the accepted datum evidence. Rerun affected tests if references, frames or persistence change. |
| T01–T07 and T17 | Recheck the continuous workflow and nested return, direct edits, reference failures, curved geometry, sweeps and sheet cases against the complete [acceptance plan](ACCEPTANCE.md). |
| T08–T10 | Recheck placement, motion, unique and shared definitions, mirrors, patterns and structure changes. Keep prototype cases isolated pending review. |
| T11–T13 | Confirm save, failure recovery, STEP warnings and independent returns for the release candidate. |
| T14–T15 | The [five-run W0–W6 result](usability/evidence/U4-walkthrough.json) is now available. Obtain clean offline Windows installation results and physical operator timings. |
| T16 | Resolve limited cases or document agreed release limits per row, review recovery and record explicit acceptance. |

[Return to the handover](../HANDOVER.md#next-checkpoint) · [Documentation index](INDEX.md)
