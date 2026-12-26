# What the recorded tests establish

## U20 integrated build

26 December 2026 UTC · [Review the interface](usability/index.html) · [Named checks](usability/U20-CHECKS.html) · [Machine-readable results](usability/evidence/U20.json) · [Run the comparisons](../verification/README.md)

The program commit is `0ace87790f5cb7889d650325a13493a07edc3e7d`. The installer pin is `6504ccc4e33d230fb251760996652d2c60386ead`. The normalized source digest is `a3ec0e67a38586dfef958601562e7a731cdb3e59359731ef5d44f819de6ae7da` over 1,136 inputs. The [installer record](usability/evidence/U20-install.json) contains the application manifest and bootstrap hashes. The M0 record is unchanged.

| What was exercised | Measured result |
| --- | --- |
| Discovery | `.\run.cmd test` passed all 2,501 cases from 364 modules in 2,366.219 s with no skips. The log matched the independent discovery order. All 2,469 earlier names remain. The [test list](usability/evidence/U20-tests.json) contains 32 additions from six new modules. |
| Display scale | The same 538 cases from 66 modules passed separately at 150% in 827.550 s and 200% in 855.921 s. Both runs included all 32 additions. The [scale instructions](../verification/README.md#repeat-the-display-checks) use virtual screens. |
| Part first | [476 catalog commands](usability/evidence/U20-actions.json) were found. [190 panels opened](usability/evidence/U20-base.json). The part benchmark recorded 82 immediate creations with undo, 189 native editor cases and a separate independent copy. These checks overlap. An opened panel does not qualify every option. |
| Selection coverage | [441 startup rows](usability/evidence/U20-picks.json), [197 additional rows](usability/evidence/U20-optional.json), [172 datum and WCS inputs](usability/evidence/U20-datums.json) and [77 assembly inputs](usability/evidence/U20-assembly.json) give 887 visits. The two dormant rows were `extrude.plane` and `resize_blend.end_plane`. [300 rule changes](usability/evidence/U20-switches.json) reopened across 34 menus, with 32 changes to the active target. |
| Navigator and sketch | [Plate replay](usability/evidence/U20-history.json) measured 9,000.000, 8,745.531 and 8,491.062 mm³ at positions 2, 3 and 4. Ctrl-click on names retained multiple selection. Show Sketch on the extrusion survived undo, redo and reopen. Double-click entered sketch editing and Cancel restored the prior state. |
| U18 | [Rail selections](usability/evidence/U18-composite.json) went from 6 to 20 to 14 mm. The native file reopened with two explicit edge references in a separate process. A valid parent change reached 15 mm. A lost edge was rejected without a history change. [QuickPick](usability/evidence/U20-feedback.json) reduced 13 candidates to two bore rims and found a name containing an ampersand in both languages. |
| U19 | [Wrapped mesh and Swept](usability/evidence/U19-network.json) checked seven states. The first patch center changed from southwest to northwest and northeast at constant 6,283.185 mm³. A 25% seam stayed with its section at 4,188.790 mm³ after reopening and reordering. |
| U20 | [24 layouts](usability/evidence/U20-extend.json) used two languages, two themes, two command widths and three display scales. An additional 288 view samples covered pan, zoom and rotation. With a moved panel the four input targets remained reachable on 920–1,400 px windows. The [Windows](usability/evidence/U20-windows.json) and [offscreen](usability/evidence/U20-art.json) checks each measured 156 available dialogs and 128 layouts with no horizontal overflow. The [671 entries](usability/U20.html#tools) include shared icons. |
| Setup and Guide | The local setup passed 23 checks and eight launchers. The installed directory matched all 632 files. A separate process imported 624 application modules. The Guide passed W0–W6 in five measured runs from each copy. Medians were 13.478 s [from source](usability/evidence/U20-walkthrough.json) and 9.595 s [installed](usability/evidence/U20-installed-walkthrough.json). These warm runs overlapped other checks. They do not measure comparative performance. |
| Assembly second | [Mirrored pins](usability/evidence/U20-pins.json) retained one definition, two uses and four mates. [Private UR10e](usability/evidence/U20-robot.json) reopened both poses with 23 solids and verified six joints, six individual movements and three targets. The 345.375 s run also rejected the out-of-reach and joint-limit examples. These are CAD model results only. |
| Independent return | The U20 Guide used the local STEP importer and exporter. The independent [assembly](usability/evidence/U17-exchange.json) and [surface](usability/evidence/U17-surfaces.json) returns used the U16 program during U17. No separate NX exchange or live operator comparison is attributed to U20. |

The [example runner](usability/replay_selection.py) matched nine reports on this source. Its initial standalone invocation exposed a test harness import-order problem. Loading FreeCAD before path utilities fixed the harness. Retesting included [a second process](usability/check_rail.py), [surface identity](usability/check_network.py), [actual click recipients](usability/check_pick_feedback.py) and the prior six cases. The installed application opened all 18 projects through File → Open in a single session, with the file chooser automated. All files remained unchanged. All 18 guide links returned the intended project on desktop and phone-sized browser layouts. The practice archive stays separate from Git and the application installer.

Remaining issues include a single-edge limit on wrapped rails, shared viewport highlighting for selected rails, possible navigator coverage by floating controls, and the existing FreeCAD `Part.Conic.Center` deprecation warning. Check real monitors, clean-PC setup, production transfer and operator acceptance separately. No milestone beyond M0 or full NX equivalence follows from these results.

## U16 integrated build and U17 assembly verification

26 December 2026 UTC. [Earlier U13–U17 reviews](usability/GATES.md) · [Named tests](usability/U16-CHECKS.html) · [Recorded results](usability/evidence/U16.json) · [Repeat the examples](../verification/README.md)

The program commit is `4f7d6ff8c1c645c513a637808239b434bd0ef279`. The standalone installer in `5d8f0b2102f31ffbde7fc5ce5c2538249923a58a` pins that program. The [normalized snapshot](../verification/snapshot.py) contains 1,128 files and hashes to `a642007c9c03936459de6e9c4978b00ec6ee816e32271dfd1f906d229f97e76b`. A later documentation commit can have the same tested input hash. Keep the installer manifest and the Git IDs distinct from this fingerprint.

### What was measured

| Question | Evidence and result |
| --- | --- |
| Does normal discovery still pass? | All 2,469 tests from 358 modules passed in 2,345.253 s with no skips. The log order matches separate discovery. All 2,302 U12 names are present with 167 additional cases. See the [test list](usability/evidence/U16-tests.json). |
| Can an old overlay block an edge? | At 150% and 200% a previous Start field received mouse motion over a short tangent edge. After the fix, the viewport received the move and displayed both seed and related highlights. Each [configured display run](../verification/README.md#repeat-the-display-checks) passed 506 tests in 60 modules. These are repeated cases. |
| Does the model follow the timeline? | [Two-bore trial](usability/evidence/U16-history.json). Measured 9,000, 8,745.531 and 8,491.062 mm³ at positions 2, 3 and 4. The reopened sketch could be selected through the result. Double-click entered sketch editing. Cancel left state and depth unchanged. |
| Are commands reachable? | [476 registered commands](usability/evidence/U16-actions.json). Finder reached all, 472 had menu paths and 120 were opened and cancelled. [190 part panels](usability/evidence/U16-base.json) opened. 82 default creations were undone, 189 saved edits previewed and one independent copy was checked. These sets overlap. Thicken deliberately waits for a source on the mixed fixture. |
| What happens after the three dots? | [441 initial](usability/evidence/U16-picks.json) and [197 alternate](usability/evidence/U16-optional.json) part rows opened. Two dormant fields remained, `extrude.plane` and `resize_blend.end_plane`. Add [172 datum and WCS inputs](usability/evidence/U16-datums.json) and [77 constraint inputs](usability/evidence/U16-assembly.json) for 887 visits. [All 300 rule changes](usability/evidence/U16-switches.json) reopened, including 32 target changes. |
| What shape was actually saved? | [30 path choices](usability/evidence/U16-curves.json), [six bore edits](usability/evidence/U16-direct.json), [five section cases](usability/evidence/U16-sections.json) and [six face and edge cases](usability/evidence/U16-surfaces.json). Use the [selection guide](usability/SELECTION-GUIDE.md) to compare the measured output with the intended geometry. |
| Are icons and controls usable? | [Offscreen](usability/evidence/U16-art.json) and [hidden Windows widgets](usability/evidence/U16-windows.json). Sixteen commands × four language and theme combinations × two widths gave 128 layouts per platform with zero horizontal overflow. Each platform exercised 156 available selection inputs. Labels can still elide in narrow fields. The [671 gallery entries](usability/U16.html#tools) include shared actions. Recognition needs a human trial. |
| Can one session finish the Guide? | W0–W6 ran five times after a warmup on each copy. Median elapsed times were 12.143 s [from source](usability/evidence/U16-walkthrough.json) and 10.262 s [installed](usability/evidence/U16-installed-walkthrough.json). Concurrent load varied. These timings are unsuitable for a speed comparison. |
| Is the local install complete? | [Windows setup](usability/evidence/U16-install.json). All 23 checks and eight launcher runs passed. All 630 staged file hashes matched. All 622 installed modules imported. The installed Guide loaded 353 application modules from the installed folder. No production desktop link was required. T14 remains open. |
| Do mates follow shared parts? | [Mirrored Guide](usability/evidence/U17-pins.json). The test selected the cylindrical face by geometry, used actual panel buttons, rejected a constrained move and incomplete mapping, then checked four rows in Constraint Navigator. After an edit the pin origins moved to X = ±40 mm. Undo, redo and native reopen preserved the intended poses. |
| Did NX read the output? | [Six assembly returns](usability/evidence/U17-exchange.json) and [five features](usability/evidence/U17-surfaces.json) went through the independent NX 2406.1700 import and export path. The measured properties, transfer warnings and limitations are in the [exchange contract](EXCHANGE.md). |
| Does the robot solver follow the imported links? | [UR10e result](usability/evidence/U17-robot.json). The part benchmark completed first. All six joint motions and three target solves were checked. Native reopen retained 23 solids in seven links. The unreachable goal and joint-limit trial were refused. No physical motion or safety validation was attempted. |

### Why the earlier candidate was superseded

The first combined build, `0decd9c5e578`, passed 2,468 default-scale tests in 2,472.345 s. One of 505 tests failed in each configured display run. A pointer trace showed a hidden-result callout still receiving the hover at the intended point. The underlying edge hit test was valid. The correction clears prior callouts and handles while a section selection is pending or an existing edge row is rearmed. It preserves the operator's dimension preference. A new test controls both checkbox states, a face pick and a pending chain. The earlier logs and both corrected scale orders are distinguished in [the integrated record](usability/evidence/U16.json).

Only the configured screens represent the intended scale checks. At 150% an unconfigured 800 px offscreen display is only 533 logical pixels wide. The test point was outside it in one diagnostic trial. The two reviewed displays use 2,560 × 1,440 at 150% and 3,840 × 2,160 at 200%. Qt reported 1,707 × 960 and 1,920 × 1,080 logical pixels respectively.

### Boundaries of this evidence

The pinned runtime emits a deprecation warning for `Part.Conic.Center` in `src/core/cad_values.py`. Keep the current runtime pinned. Verify the `Location` accessor on the same curve fixtures before a future runtime upgrade.

The [synthetic replay](usability/replay_selection.py) uses real Qt events, field setters and native file checks as specified per example. The assembly replay supplies occurrence selections directly and widens its capture panels. The STEP reader was independent. No live side-by-side interaction, monitor handoff, fresh physical PC or general NX equivalence is asserted. The licensed NX installation is unnecessary to launch, build or test the application. Private models and raw logs remain local.

## Earlier 26 December 2026 results

### U12 · Selection, icons and modeling continuity

**26 December 2026 UTC.** The owner resumed work after U8. Start with the [interactive review](usability/index.html), [operator guide](usability/HANDOVER.html), [next comparisons](usability/PARITY-PLAN.md) or [technical handover](../HANDOVER.md). The results below cover one Windows 11 x64 development PC. M0 remains accepted at G4. Operator acceptance and M1–M4 remain open.

The [record](usability/evidence/U12.json) identifies 1,093 inputs to the [normalized fingerprint](../verification/snapshot.py), `45a35a2acda509f212a487b7dfd03f7a28bfa3bf3f44c82d19d0eefd5fb8423c`. Installation uses program `c80d70ed77437058ec9ce374243dd3ef6f14e349`. Git `58166e30007d704c4547c1e3a84cf1457f2e5d03` pins that program in the one-file installer. Later handover changes do not alter the fingerprint. These inputs include the regression tests. The program tree, installer download digest, runtime archive, private ZIP and individual records each have a separate identity.

The interpreter is Python 3.13.18 with FreeCAD 26.3.0 from the 20261203 Windows build, OCCT 8.0.2, Qt and PySide6 6.11.3, NumPy 2.5.3 and SciPy 1.18.1. See [versions and notices](TECHNOLOGY.md). All trials used temporary profiles. These measurements overlap and must not be summed as independent tests.

| Verification | Observed result | Scope and limitations |
| --- | --- | --- |
| [Regression browser](usability/U12-CHECKS.html) · [ordered IDs](usability/evidence/U12-tests.json) | All 2,302 tests in 340 modules passed in 2,039.216 s with no skips. The ordered names matched independent discovery. The run retained every U8 test and added 110. | The U8 baseline reran first, 2,192 cases in 1,757.038 s. The dated [M0 evidence](evidence/m0.json) retains its 40 test names and 17 independent measurements. |
| [U9 plate](usability/evidence/U9-plate.json) | At history positions 2/4, 3/4 and 4/4 the plate measured 9,000, 8,745.5310 and 8,491.0620 mm³. Open, hide, show and edit the sketch. Restore a saved rollback. Six sketch actions and four history steps were recorded. | Synthetic geometry and Qt input. The Ctrl shortcut is an Ascend extension. Only direct sketch parents are exposed. The separate [history tests](../tests/integration/test_history_pointer.py) cover a held Ctrl-click during selection and Esc recovery. |
| [U10 intersection span](usability/evidence/U10-span.json) | Extrude accepted the picked 5 mm interval on a 12 mm line. Removing its right cutter was rejected in all three sketch arrangements, before and after native reopening. Each retained the 10 mm² sheet and previous undo depth. A repeated-crossing spline test checks actual end positions. | The panel used the graphical pick, options and OK. The test supplied the 2 mm depth through the form and changed the parent through the model API. See [the exact cases and restrictions](usability/CURVE-INTERACTION.md). |
| [Five curve choices](usability/evidence/U12-curves.json) | 30 previews, commits, undo/redo cycles and native reopens. Single selected 16 mm of the path. Tangent or a two-pick Chain Between stopped at 32 mm. Connected or Feature used all 44 mm. A 2 mm sheet measured 32, 64 or 88 mm². Sweep Along Guide rejected the open solid and kept its picks on changing to Sheet. | One open sketch per section, with 16, 16 and 12 mm segments. The [comparison](usability/CURVE-INTERACTION.md#compare-six-commands-on-one-path) includes a 90° revolution. An initial Swept check used On Guide, which centered the path. The final coordinate comparison uses In Place. Non-selection parameters and the guide were supplied through panel setters. |
| [Rule replay](usability/evidence/U12-switches.json) | All 297 choices across 34 inputs and 25 commands survived OK and reopening the active input from the viewport bar. Parent cancellation restored the filters, document and history. | In Extrude and Revolve, 32 choices moved between Select Curve and Select Section Edges. Choosing the original row again can start a different operation. The replay checks which rule stays active before picking. |
| [Two-bore direct edits](usability/evidence/U12-direct.json) | Six trials of Move Face, Pull Face and Offset Region. The same click grew one cylindrical wall with Coaxial Faces and both with Equal Radius. All six passed preview, commit, undo, redo and native reopen. | The stock is 100 × 60 × 10 mm with two 5 mm radius bores. Translation changed x from −25 to −23 mm or from both −25 and 25 to −23 and 27 mm. Offset reduced one or both radii to 3 mm. Parameters used panel setters, selections used Qt mouse events. Damaged imported faces remain untested. |
| [Part selection](usability/evidence/U12-picks.json) · [conditional inputs](usability/evidence/U12-optional.json) | Among 190 panels, 441 inputs opened at startup. Changing command settings made 197 of the 199 remaining rows available. All 49 additional command sessions cancelled cleanly. There are 34 multi-rule inputs across 25 tools. | Use command ID, input ID and control class to identify a row. Two controls use the same Replace Blend field. `extrude.plane` and `resize_blend.end_plane` stayed inactive. Their presence in implementation code gives no credit for UI access. |
| [Datum and WCS](usability/evidence/U12-datums.json) · [assembly](usability/evidence/U12-assembly.json) | All 97 construction methods opened. There were 160 initial and 12 additional option visits. All 20 constraint types previewed on compatible inputs. The fixture exposed 58 initial and 19 later rows. Locked Align excluded point references. | A total of 887 visits including the part inputs. Cancelling an option or preview verifies recovery. A saved relation needs a separate geometry and reopen test. These checks use a plate, a repeated occurrence and a cylindrical sleeve. |
| [Artwork](usability/evidence/U11-art.json) · [icon gallery](usability/U11.html#tools) | 658 distinct Finder routes with 1,515 lookup terms. Each construction menu had distinct 23 px method images in both themes and languages. Each language pass measured 393 visible named checkboxes across 190 panels. All centers were inside the Qt click rectangle and widths met the check within 3 px. | The 671 gallery entries include shared routes. The 380 additional symbols are samples by family. Checking the center is distinct from clicking the control. The [12-pair trial](usability/ICON-REVIEW.html) lets an operator compare recognition at 16, 24 and 32 px. |
| [Windows input](usability/evidence/U12-windows.json) · [scaling](usability/evidence/U12.json) | Hidden Windows Qt widgets ran 16 commands in English/light and Japanese/dark. 90 option windows opened and escaped. The dimensions switch toggled twice on every visit. The 44-module subset passed 364 tests at 150% in 446.769 s and at 200% in 465.640 s. | Logical screen sizes 1707 × 960 and 1920 × 1080 were simulated. The [repeat instructions](../verification/README.md#repeat-the-display-checks) preserve the desktop settings. Real monitor switching and physical pointer timing remain unverified. |
| [Command routes](usability/evidence/U12-actions.json) · [part authoring](usability/evidence/U12-base.json) | Finder reached all 476 IDs. Menu and File exposed 641 entries mapping to 472 IDs. 120 choices opened and cancelled. Six shortcut contexts, 22 toolbar routes and 463 ribbon IDs were checked. 83 immediate creates with undo, 189 native edit previews and one independent copy passed. | The toolbar check intercepted dispatch. Editing a stored feature to obtain the same preview does not prove all parameter values. The [639-entry comparison](usability/U12-COMMANDS.html) retains earlier option notes and 500 Siemens source pages with the latest route and input records. |
| [W0–W6 from source](usability/evidence/U12-walkthrough.json) · [after installation](usability/evidence/U12-installed-walkthrough.json) | One warm-up plus five complete trials on each copy. Medians 11.411 s and 10.592 s respectively. These include native save, internal STEP transfer, rejection, recovery and undo. All 345 application modules loaded in the installed workflow came from the staged directory. | Both copies used the same isolated synthetic verification harness and fixtures. Trials ran during other checks. Timings do not measure operator speed or establish a performance difference. |
| [Windows setup](usability/evidence/U12-install.json) | 23 setup assertions and all eight launcher checks passed. All 613 installed files matched their source bytes. The private interpreter imported all 605 installed application modules. | A disposable desktop and a separate destination were used. The [local receipt](../HANDOVER.md#local-offline-handover) records the ZIP and the separate post-publication check. Independent clean Windows qualification T14 remains open. |
| [Surface exchange](usability/evidence/U12-surface.json) | Recreated Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken. The AP242 measures matched the prior results. The exact archived AP214 return was checked again. | The independent STEP file came from an earlier NX 2406 trial. No fresh translation through NX took place. STEP does not reconstruct the native feature tree or mate definitions. |
| [UR10e second verification](usability/evidence/U12-robot.json) | The private STEP fixture retained seven links, six independently driven hinges and 23 solids after reopening. Three tip targets solved. Unreachable and out-of-travel inputs were rejected. Reopening the final pose retained the model-specific solution within 10⁻⁸ mm. | The reference model differs from nominal catalog dimensions by about 0.00453 mm. This is a software check without hardware, collision testing or independent robot calibration. See the [earlier NX return limits](guides/UR10E.md#independent-nx-import-and-return). |

#### Defects found during this cycle

- An early test import overlapped a change to shared UI code. Further complete runs used separate, unchanged checkouts. Several preflight runs then reproduced a Through Curves checkbox that appeared wider than its clickable area. Recalculating the caption width restored center clicks.
- A 2,290-case build passed before the method-switch and locked-alignment review exposed a missing Point XY icon and ineligible point choices. Four regression cases now exercise the rebuild and stale-popup paths.
- The next 2,294-case run passed, yet independent inspection found that deleting one cutting line could substitute another edge in the same sketch. A three-cutter check reproduced a 10 to 14 mm² change. A cubic Bézier also offered consecutive 3.6 mm intervals with different endpoints. The final implementation records edge witnesses and crossing order. Both failure cases now reject an unsafe substitution. Only the final case list is the U12 regression claim.
- The next candidate passed 2,300 tests. Applying every rule exposed six additional failures. Move Face, Pull Face and Offset Region used the suggested top face as a seed for Coaxial Faces or Equal Radius. The command now clears that suggestion and waits for a pick. For incompatible explicit picks, Selection Options stays open and preserves the previous rule. [Two regressions](../tests/selection_rules/test_active_selection.py) cover these cases. The [direct edit trial](usability/check_direct_picks.py) also measures both bore centers because volume alone cannot reveal which hole moved.

### U8 · Earlier holiday close

The U8 handover paused development before the owner resumed it for U9–U12. The following counts and source IDs refer only to U8. No fresh Siemens NX interaction or translation session ran for U5–U8.

The [test inputs](../verification/snapshot.py) include 1,066 files in the final snapshot. The normalized SHA-256 is `333f9100be3d7aa359e7447bcee27b0131640601dea9d993a23cfb4c7cd7bd79`. The application tree is Git `ad38c555b14a24ed6148868280de6ac591a6c2e5`. Git `cfc386b7716cd19b54ffe919faf4d8e2cb15839f` adds the download pin. Later documentation changes do not change that verification digest. The source digest, the application archive manifest, the private ZIP checksum and individual evidence hashes identify different things.

| Check on the integrated source | Result | Limit |
| --- | --- | --- |
| [Regression record](usability/evidence/U8.json) · [case search](usability/U8-CHECKS.html) | 2,192 passed in 1,741.138 seconds across 329 test modules. Zero skips or errors. All names matched independent discovery in order. | Names overlap by feature. The suite cannot certify every setting or all of NX. |
| [Interaction check](usability/evidence/U8-actions.json) | All 476 command IDs found through Finder. 641 Menu and File entries map to 472 IDs. Six captured menu contexts and 22 toolbar routes. 120 open and cancel cases include 97 reference methods, 20 constraint choices and three Boolean operations. | Toolbar dispatch was intercepted. An enabled action indicates the state of the fixture. It does not prove geometry. |
| [Part trial](usability/evidence/U8-base.json) | 463 ribbon IDs and 190 part editors. The initial fixture enabled 83 commits with undo. 189 saved features reopened with equivalent edit previews and clean cancellation. One independent copy survived save and reopen. | The numbers overlap. This trial compares previews without changing a parameter. Refer to each linked case for parameter and solver tests. Studio Spline now waits for picks, explaining the one fewer initial creation than B0. |
| [Continuous W0–W6](usability/evidence/U8-walkthrough.json) | One warm-up and five uninterrupted trials on a frozen copy. Median 10.612 s. W5 covers save, reopen and internal STEP transfer. W6 includes a rejected offset, repair, edits, undo and reopen. | Automated timing under concurrent test load. Human interaction speed, independent translation and real monitor behavior remain separate. |
| [Five surface rechecks](usability/evidence/U8-surface.json) | Rebuilt Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken. All five fixtures passed. AP242 measurements match B0. Rereading the archived independent AP214 return reproduced B0’s measurements and file hash. | A new export has different bytes. The AP214 input was retained from [B0](usability/evidence/B0-nx.json). No new NX conversion. |
| [Installed Guide](usability/evidence/U8-installed-walkthrough.json) | Five more W0–W6 trials after warm-up, with a median of 10.359 s. All 599 staged files matched the frozen build. All 337 application modules used by this workflow came from the installed program. A separate process successfully imported all 591 installed modules across 29 packages. | The isolated verification harness and fixtures came from the same frozen source. Timing under concurrent load is descriptive only. |
| [Display scaling](usability/evidence/U8.json) | 238 cases across 31 modules passed at 150% in 256.859 s and at 200% in 276.645 s. The simulated 2560 × 1440 and 3840 × 2160 screens reported 1707 × 960 and 1920 × 1080 logical pixels. | These tests repeat a subset of discovery. See the [repeat instructions](../verification/README.md#repeat-the-display-checks). No physical monitor assessment. |
| [Windows appearance](usability/evidence/U8-windows.json) | The native Qt Windows platform at 100% preserved zoom, preview, typed name and undo depth through four switches at each of three window sizes. New accepted Japanese text in every state. | Hidden windows with the desktop style. The [U5 captures](usability/U5.html) show remaining English technical labels. |
| [Installation](usability/evidence/U8-install.json) | All eight Windows launchers opened. The offline PowerShell check passed 23 assertions. It covered first use, cancellation, refusal of a bad archive, repair, protected settings, Windows shortcuts, an example training arm and STEP startup. | Temporary profile and desktop on the same PC. T14 stays open. |

The [local package and post-publication receipt](../HANDOVER.md#local-offline-handover) use separate checksums. Keep those files out of the Git repository. The packaged application and first-use download are different delivery methods.

The [U8 command comparison](usability/COMMAND-REVIEW.html) combines 650 observations about 639 unique entries, using 500 distinct Siemens pages. A command with two records can reflect two contexts. Reference coverage differs from case coverage. The [click notes](usability/NX-CLICK-AUDIT.md) distinguish product help, public NXOpen interfaces and checks in Ascend. The review captures use synthetic fixtures from this cycle. They illustrate behavior and are not a live NX comparison.

### What changed after failed checks

The first 2,190-case candidate recorded 18 failures and two errors. QuickPick controls had displaced geometry actions. Moving the title and filters outside the action list restored the candidate order. A separate 2,191-case run still caught a tangent-hover failure and the menu artwork check. An 810-pixel window could place the panel and dimension labels across the target. The placement change keeps a central area clear and preserves a user-dragged position. A further check caught snapping to the previous position. The default and drag targets now agree.

Menu creation assumed every host exposed the main window’s tabs. The artwork test expected the same icon on every relation. A host without tabs now uses the light appearance. Both the menu and Finder use the relation artwork. The test verifies the appropriate individual icon. All 20 cases from the first candidate ran in a focused 55-case pass in 68.451 seconds. The [U8 record](usability/evidence/U8.json) separates earlier failures and final integrated results. It also distinguishes the intentional dimension-on-Enter behavior from the earlier live-update expectation.

The first 150% and 200% runs each exposed the same problem. Japanese text needed six additional pixels across the tab row, selection bar and status bar. The reduced viewport caused Fit to change zoom during a preview. The bars now reserve room for the taller text in either language. The [regression](../tests/command_windows/test_appearance.py) uses a wide view to exercise the height limit even when the simulated screen defaults to a small square.

### C0 · Source layout

The [C0 record](usability/evidence/C0.json) and [case list](usability/evidence/C0-tests.json) cover the move from 37 tracked top-level folders to seven. All 29 application packages moved under `src`. The UI, modeling and assembly folders had 20, 13 and 13 direct Python files after the move. All 555 application modules imported on the C0 build. The root application and seven example launchers opened. 2,038 tests passed in 1,497.271 seconds. The older [file inventory](HANDOVER-FILES.md) preserves its original paths and hashes.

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

The 23 December review used saved reports, local logs, file metadata and source digests. No CAD process, automated test, benchmark, package build or NX session ran during that earlier documentation update. [Status](../STATUS.md) and the [handover](../HANDOVER.md) distinguish the available copies.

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

The U12 package and checksum are local to `dist/U12`. Read [the local handover](../HANDOVER.md#local-offline-handover) for the receipt, archive checks and first-use limits. The earlier U8 package remains at `dist/Ascend_NX-Windows-x64-offline.zip` with its adjacent `.sha256` file. Read the embedded `OFFLINE-MANIFEST.json` for the exact source hash and included files. The manifest covers the packaged source and documentation. The runtime archive has a separate digest. The same-host test cannot close T14.

### Earlier GPT_NX snapshot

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
| T14–T15 | The [U8 W0–W6 trials](usability/evidence/U8-walkthrough.json) cover the automated workflow. Obtain clean offline Windows installation results and physical operator timings. |
| T16 | Resolve limited cases or document agreed release limits per row, review recovery and record explicit acceptance. |

[Return to the handover](../HANDOVER.md#next-checkpoint) · [Documentation index](INDEX.md)
