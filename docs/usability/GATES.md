# Usability review gates

## U13–U21 · Input behavior and measured results

27 December 2026 UTC. [Current review](index.html) · [Selection guide](SELECTION-GUIDE.md) · [310 tools and methods](SELECTION-REVIEW.html) · [Proof and limits](../VALIDATION.md) · [Next comparisons](PARITY-PLAN.md)

**Holiday handover · 28 December 2026 UTC.** The [U21 results](../../HANDOVER.md#u21-results) are available for use. Development and acceptance are paused. The [next comparison](../../HANDOVER.md#next-checkpoint) awaits an explicit restart.
| Gate | Implemented and verified | Check next with an operator |
| --- | --- | --- |
| [U13 · Regions and members](U13.html) | Highlight an interior area with a hole, accept the selected owner, edit an individual set and refuse a side change. | Identify the first wrong member or contour in a crowded profile. |
| [U14 · Sections and guides](U14.html) | Join four independent curves into two sections. Reject duplicate replacement and reopen the accepted result. | Compare direction, middle-click, order and alignment on a representative path. |
| [U15 · Faces and edges](U15.html) | Inspect tangent patches, inner and outer rims, mixed edge intent, sheet boundaries and extraction. | Record which neighbor should be included, excluded or regenerated. |
| [U16 · Tools and feedback](U16.html) | Exercise input dialogs, command art, high-DPI hover, timeline jumps, consumed sketch editing and the installed program. | Compare icons and input placement in the actual role and on physical displays. |
| [U17 · Assembly and STEP](U17.html) | Move, seat and mirror a pin. Check all four mates and three displayed occurrences. Compare fresh NX returns. Repeat the UR10e benchmark after the part checks. | Identify a critical mate or exchanged property to qualify on production data. |
| [U18 · Edit a curve](U18.html) | Choose one of three overlapping candidates. Change its rule. Remove a segment. Reopen the two retained edges in a new process. | Compare a trimmed spline at a split imported seam. Try delayed Shift and immediate Shift separately. |
| [U19 · Mesh and sweep](U19.html) | Pick the original crossing rail. Reopen and change it. Preserve the seam when a section moves. | Inspect periodic profiles, split guides and the visibility of the chosen start. |
| [U20 · Selection and layout](U20.html) | Test QuickPick filters, floating controls, the Distance editor and rim picks. Repeat the installation and robot benchmark. | Try a physical two-monitor setup and an imported part. Check the first visual or input difference. |
| [U21 · Datum to sheet](U21.html) | Pick a CSYS plane, enter Sketch, verify both tangent proposals and Finish, snap a spline, extrude the open path and redisplay the sketch. Compare trimmed STEP references and [324 spline cases](U21-SPLINES.html). | Check the first different gesture in the working NX role. Use a periodic profile and a split guide for U22. |

Each page includes current behavior, next steps, user input and recorded evidence. The feedback form saves a local response. The [source and verdict](evidence/U21.json) apply to the measured build. User acceptance and formal release approval remain separate decisions.

### U21 acceptance sequence

1. Follow the [part steps](U21-WALK.html) at 100%, 150% and 200%. Verify the recipient of every press, active field, hover, attachment and drawing transition. Capture before and after Finish. Reopen in another process and change the support, then make a deliberately ambiguous change.
2. Check the affirmative and rejected inputs for each default. Inspect the [builder reference](evidence/U21-nx2406.json), [spline comparisons](U21-SPLINES.html), [part return](evidence/U21-exchange.json) and [limits](../VALIDATION.md). They answer different questions.
3. [Repeat the nine retained examples](SELECTION-GUIDE.md#repeat-the-examples) on the same source. Keep the two display paths and the actual screen sizes. The new [part](check_part_flow.py) and [spline](check_spline_reference.py) replays are separate from these nine. Use the [robot](evidence/U21-robot.json) as a second check.
4. Start again from **New → Model** with the default camera. Repeat the [fresh-part check](check_new_model.py) with the normal hidden ABS reference. Check both tangent sides in the new model. Run the separate [tangent](../../tests/sketch_workflow/test_tangent_snap.py) and [spline](../../tests/curve_inputs/test_spline_snaps.py) tests for Shift-click, Shift+Enter, changing Snap under a stationary pointer and moving from Frame to Degree and back to point input.
5. Compare the same section [with and without thickness](U21-PATHS.html#wall). Test the explicit open Solid rejection, Cancel, the next command, the 1 mm wall and native reopen. Switch language while entering an angle and while fixing an invalid thickness. Recheck the [saved sheet edit](../../tests/extents/test_wall_output.py).
6. Reproduce the [signed offsets](check_offset_reference.py) and compare the new wall with a saved signed wall. Use **Reverse offset direction** and distinguish it from the extrusion arrow. Verify the [two exceptions](evidence/U21-offsets.json) and a live language switch.
7. Run [installed input](check_installed_picks.py) in the matching staged application. Compare the same physical pixel on move, press and release at fractional display scale. Check that a free rim pick, tangent contact and spline snap keep the indicated point.
8. Sign off the source fingerprint and installer pin only after the test index agrees with discovery. A source-level success or scripted click is insufficient for operator, T14 or distribution approval.

## U9–U12 · Selection and feedback

The owner resumed development on 26 December 2026 after U8. Use the [U8 comparison](U8.html) as the comparison point. See [U9](U9.html), [U10](U10.html), [U11](U11.html) and [U12](U12.html) or the [next plan](PARITY-PLAN.md). Each new review records the actual outcome, evidence, remaining differences, next action and requested operator feedback. Record a setting only when it has an observable effect on a pick, preview or result.

| Gate and owner | User action | Checks for the lead and operator |
| --- | --- | --- |
| U9 · Navigator and visibility | Click Current Feature or Ctrl-click a timeline position. Return to the latest feature. Show an extruded sketch and pick it again. | Check the displayed geometry, undo, save and reopen, suppression, repeated uses, ordinary multiple selection and Show Parents. Identify the exact column and modifier used in the target role. |
| U10 · Curve selection | Start with Extrude or Revolve. Select an edge, a connected or tangent run, a whole sketch, face edges or a bounded region. Adjust selection from the active row or graphics area. | Verify the actual edges, direction, tangent limit and restrictions. Include reversed chains, invalid branches, hidden sources, cancellation, undo, edits and reopen. Check each supported curve consumer separately and report gaps. |
| U11 · Artwork and controls | Find a command by icon. Open a method, rule, filter and detailed options menu. Switch appearance and scale the window. | Check distinct artwork, labels, large and small sizes, dark and light themes, English and Japanese, inactive controls and keyboard access. Identify remaining ambiguous symbols. |
| U12 · Integrated review | Trace each tool to its inputs. Exercise a continuous modeling session, then the assembly fixture. | Compare command entry, click order, selection restrictions, visible feedback, preview, commit and escape paths against official references. Run the baseline and candidate suites, verify Windows setup, refresh handover and publish the verified revision. Keep unmeasured behaviors open. |

Use [Siemens’ Part Navigator columns](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654296/id654261/partnav_stnd_col_names.html) and [selection intent reference](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/selecting_objects/xid1852418/uiu_selection_intent_ov.html) for the first comparisons. Preserve the distinction between a documented gesture and an additional operator shortcut.

## U5–U8 · Operator feedback from 26 December

The operator identified a mixed-color New dialog, method menus without icons and missing in-context controls while trying the UR10e example. Use official Siemens guidance first, then public NXOpen descriptions from the installed release. Keep observed behavior, supported scope and gaps separate. Each gate has its own HTML review, next action and operator prompt.

| Gate | User action | Verification and requested input |
| --- | --- | --- |
| U5 · Window and navigators | Resize the sidebar. Change language and appearance. Inspect Part, Assembly and Constraint navigators, history, suppression, selectable headers and viewport menus. | Check the New dialog and popups in both themes and languages, persistence, shared parts, resume and undo. Ask whether controls and column choices match the operator’s role. |
| U6 · Sketch | Double-click an existing sketch, inspect constraints, create arcs by different methods and enter a dimension before pressing Enter. | Verify sketch grid, draft values, constraint effects, cancellation and return to the original feature. Ask which arc and dimension gestures feel unfamiliar. |
| U7 · Curves and datums | Start Spline or Studio Spline without generated points. Pick continuity and section intent. Use a curve and station or reference point for a datum. Inspect the method icons. | Verify selected geometry, path direction, distance units, associative edits, preview, cancellation, undo and native persistence. Ask for any important missing boundary case. |
| U8 · Command comparison | Review each command and the individual settings checked against Siemens guidance or the installed public reference. | Tie claims to the exact release, actions and evidence. Distinguish automated checks from desktop comparisons. Rerun the shared workflow, installed build and regression suite. Request the first remaining mismatch. |

## C0 · Repository layout

The owner requested a clearer codebase after I0. A change in folder layout must preserve the installed user experience.

- **Source and entry points** — Keep the application launcher and `run.cmd` at the root. Put the application packages under `src`, group large implementation folders by responsibility and keep tests, verification and setup separate. Leave the three Windows setup choices easy to find under `bat`.
- **Examples and documentation** — Keep example launchers with the public models. Consolidate generated reports, remove machine-specific directory names from published paths, group user guides and repair links from documentation and review generators. Keep the dated evidence and original M0 record intact.
- **Verification** — Compare the full discovered suite, continuous workflow, entry points, desktop link, isolated install and native and STEP operations across the move. Check the GitHub installer on a fresh copy. Keep any private models, ignored prototypes and settings in place.
- **Owner input** — Flag any external scripts or shortcuts that still depend on a relocated file. Record the new paths and recovery options in the handover.

## I0 · First installation and desktop identity

The owner added a Windows installation entry point and a letter-free logo on 26 December. This gate follows B1. X3 and T14 govern portability. It does not start a new modeling or release milestone.

- **New PC** — A standard user starts with `Install.bat` alone. It downloads the application from the project. Setup downloads and verifies the pinned runtime, then checks a real workspace before publishing a desktop shortcut. Offline setup needs both the application source and the verified FreeCAD 26.3 runtime archive in `.runtime` or beside `bat/Install Offline.bat`. The private offline ZIP supplies both. The user can cancel or change the destination.
- **Existing checkout** — Provide a shortcut to the live source so updates, the profile and private models stay in place. Keep runtime binaries, user profiles, installed copies and private CAD outside the source repository.
- **Verification** — Test paths containing spaces, independent profile, archive errors, cancellation, reinstallation, preservation of an unrelated shortcut, startup through the shortcut, offline use with the original folder unavailable and the Guide workflow. Inspect the icon at small and large sizes. Retest the full suite with the original datum evidence preserved.
- **Owner input** — Review first use and legibility. A separate clean Windows x64 machine without an existing CAD environment is required to close all of T14. Record its status independently of local results.

## Usability and modeling gates

The owner resumed usability work on 25 December 2026 UTC. The next day added part verification, a robot benchmark, installation, source reorganization and further usability work before the holiday pause. The role and task descriptions below record those earlier assignments. The [agent guide](../../AGENTS.md) and [orchestration notes](../ORCHESTRATION.md) cover the next cycle.

The U numbers here identify usability review gates. The [product requirements](../REQUIREMENTS.md) and [acceptance tests](../ACCEPTANCE.md) retain their own IDs. The lead owns verification, integration and this review. Every gate records the current implementation, the next action, and any input needed from the owner. An engineering result does not record operator approval.

| Gate | Owner and scope | Reproducible checks before accepting a change | Owner input |
| --- | --- | --- | --- |
| U0 · Baseline | Lead records the source, datum evidence, current UI and three work packets. | Check the handover inventory. Preserve a private source copy. Run `.\run.cmd test` in its isolated profile before implementation. Record actual test results and starting icon coverage. | Identify a higher-priority workflow if desired. Start with Extract Geometry, Edge Blend and in-context assembly picks. |
| U1 · Command windows | Front end owns a reusable modeless window. Lead connects it to the command lifecycle. | Create or edit from the ribbon and search. Move, resize, dock, dismiss and recover a window. Keep the viewport selectable and confirmation controls reachable. Test nested Sketch return, Esc, close, two Apply operations and rollback. Include datum and assembly commands. | Review the starting position and floating versus pinned behavior. |
| U2 · Selection rules | Geometry specialist owns rule resolution. Lead owns visible selection fields and viewport feedback. | Distinguish seed, stop faces and result. On a 30 × 20 × 10 mm block, bound a face region by Top and Bottom. Expect four faces and 1,000 mm², increasing to 1,120 mm² at 36 mm length. Compare connected, adjacent and tangent faces, connected and tangent edges and loops. Reject ambiguity, reject stale or incompatible references, preserve undo and reopen. | Try a difficult selection and identify any unexpected included or skipped geometry. |
| U3 · Icons and discovery | Visual specialist owns original artwork. Lead integrates search, ribbon and context menu presentation. | Audit the active catalog and tab inventory, including the contextual Sketch tab. Check for missing, fallback, empty or duplicated tool artwork. Compare rendered sizes, palette contrast and close visual pairs. Verify the same ID from every entry point. | Identify any visually confusing tools with their names or a screenshot. |
| U4 · Integrated review | Lead verifies the combined build with a stable fingerprint. | Repeat T00.7 and T02, run W0–W4 without a workspace switch, follow through W5–W6, save and reopen. Exercise high DPI and a narrow window. Run the full regression. Report any remaining limits, failures and operator checks separately. | Run the short operator trial. Accept the workflow or describe the first correction with the action, expected result and actual result. |
| B0 · First verification | Verify the base commands before signing off the robot. Lead owns command coverage, direct interaction, and end-to-end tests. | Use the [Discover NX part workflow](https://docs.sw.siemens.com/en-US/doc/209349590/PL20231101866122454.exnx/tnx_modeling1). Create and edit datum geometry, a constrained sketch, extrusions, revolutions, Boolean tools, walls, draft, holes, mirrors, patterns, blends, chamfers, curves and surfaces. Exercise history, dimensions, selections, view controls, undo, save, reopen and STEP. Record basic behavior separately from variants or remaining limits. | Try the base part first. Identify the first missing operation or unexpected interaction if any. |
| B1 · Second verification · Robot assembly | Requested on 26 December 2026. Lead owns the official UR10e model, native assembly and integrated benchmark. Geometry owns inverse kinematics. Front end owns the tool target. Visual design owns the tool icons. | Fix the base, constrain all six moving links with bounded revolute joints, and move the tip in the Assembly tab. Check the actual solved component transforms against independent forward kinematics. Require ≤ 0.01 mm tip error and ≤ 0.001° orientation error in pose mode. Exercise position only, a tool offset, an unreachable goal, a singular pose, joint limits, preview, cancel, undo and native reopen. Record repeatable timings and provenance. | Try a target or give a fixture coordinate and desired tool orientation. This is a CAD benchmark with nominal dimensions. Hardware control, calibration and collision-free path planning are outside the test. |

U1, U2 and U3 can proceed concurrently on separate files once U0 is recorded. Only integrate changes that pass the relevant checks. If a check fails, keep the gate open, retain the failing case and repeat it after repair. Do not infer operator acceptance from silence. The owner may redirect the team at any time.

## Additional checks requested during integration

- **U1 and U2**. From a floating command, open F1 help, hide folded groups, recover Limits and continue the same edit. On the model, try Select from List, Orient View and Display Style. Check Full Screen, the resource bar flyout, recent native projects and Show and Hide by type. Confirm that a right-click alone does not select an object.
- **B0**. Distinguish opening a window, committing one measured case, reopening an editable feature and checking the individual options. A course example, one automatic initial preview or a matching toolbar caption cannot demonstrate full product equivalence.

- **U2**. Filter the same scene by feature, solid, sheet, face, curve, edge, construction geometry and component. Check subtypes, combined types, layer, appearance, priority and assembly scope before picking. Repeat in QuickPick and restore a user filter after a command borrows it. Check rectangular, circular, lasso and polygon boundaries against inside, outside and crossing objects. Check 3D box bounds, additive picks, inversion, removal and cancellation. Show where multi-selection is unavailable for a command.
- **U2**. Check Region Boundary Curves on a closed planar section with a crossing divider. Distinguish an interior cell from a click on its boundary. Verify association on edit and reopen. Check datum and assembly collectors alongside the face and edge collectors.
- **U3**. Show and hide commands and whole tabs from Display Ribbon Options at the lower right. Reopen the active role, recover hidden commands via search, and reset without changing the CAD document. Retain Home and contextual Sketch access.
- **U3**. Check the controls along the top of the view at working width and in overflow. Test full screen and return, rotation, pan, drag zoom, window zoom, standard and previous views, projection, clipping, display modes, Studio lighting, physical material assignment, appearance and image capture. Ensure navigation works with an unfinished edit and distinguish a visual finish from a saved engineering material.
- **U3**. Check the Render tab and a separate progressive Ray Traced Studio window using the same visible model. Verify genuine ray intersections, a cast shadow, material changes, iteration count, camera framing, cancellation and PNG export. Recheck dialog values and model history after closing the renderer. Report quality and performance limits separately from viewport shading.
- **U4**. Record the result for each of these checks. Keep native Windows interaction, workstation graphics, and any NX comparison that still needs an operator visible in the review.

## Coordination

The following assignments describe U0–U4. See the [specialist returns](../ORCHESTRATION.md#earlier-assignments-and-staffing) for U5–U8.

All three specialists confirmed the [lead review rule](../ORCHESTRATION.md#lead-confirmation-before-escalation). A specialist reports the exact command and expected effects to the lead before requesting escalation. Only the lead coordinates necessary owner approvals or repository publication.

For B1 use the [official UR10e/UR12e STEP assembly](https://www.universal-robots.com/download/mechanical-e-series/ur10eur12e/robot-step-file-ur10eur12e-e-series/) and compare with the [manufacturer’s nominal DH parameters](https://www.universal-robots.com/developer/hardware-and-motion/robot-motion-dh-parameters/). Use the seven original CAD occurrences. Preserve the imported exact solids and keep every constraint in the native project. Expose the tool frame in the UR base coordinate system. Retain attribution and make the check reproducible offline. Record the exact geometry type, operating limits and unsolved cases. The owner provided the signed-in download. Keep the vendor STEP, native derivative and any screen captures of it local. Publish only the recipe, original tests and measurements.

- The lead owns `src/ui/window.py`, `src/ui/workspace.py`, `src/ui/part.py`, viewport and selection integration, catalog dispatch, tests under `tests/integration`, the UX reports, and shared types. Keep the displayed assembly, Work Part, camera, transaction and live section owner in one session.
- Front end owns the new command window host and its dedicated tests. Preserve the existing editor instance. Delegate close and cancel back to the owner. No second document or event loop.
- Geometry owns the new non-UI rule resolver and its tests. Use exact topology in the Work Part, handle disconnected and ambiguous inputs, and distinguish a bounded face region from a perimeter and a free curve boundary.
- Visual design owns the icon registry, drawing routines and visual coverage tests. Recognizable shape, direction and operation cues should match each tool’s purpose. Use original linework. No Siemens assets enter the project.
- Any shared-path change needs one named writer. Each return includes paths, exact commands, results, fixtures and observed limits. When the sources differ between hosts, use a reviewed patch and repeat checks locally. No work on the separate prototype.

## Comparison sources

The installed NX 2406.1700 public API descriptions for BlockDialog, FaceCollector, CurveCollector and ScRuleFactory inform the interaction vocabulary. Siemens’ [face selection example](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-select-similar-faces/) and [selection filters overview](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-general-selection-filtering-ui/) explain graphics feedback, filtering and use inside a command. Version-specific operator preferences and timing require separate observation. See the [workflow contract](../WORKFLOWS.md) and [architecture](../ARCHITECTURE.md).

## Review package

Start with [U21](U21.html). The [command comparison](U21-COMMANDS.html) combines earlier observations with the [U21 option notes](evidence/U21-options.json). The [topic map](evidence/U8-links.json) records the earlier route research. The [current Finder and menu results](evidence/U21-actions.json) and [base trial](evidence/U21-base.json) distinguish command queries, subcommands, authoring and native edit checks. The command index includes 476 catalog commands and 100 datum and WCS choices. The 20 assembly relation and three Boolean choices use menus. Keep prior evidence with its own build.

The [input browser](SELECTION-REVIEW.html) shows how to expose alternate rows and which input owns the next pick. It links to the [worked examples](SELECTION-GUIDE.md). The [named tests](U21-CHECKS.html) use the [recorded discovery list](evidence/U21-tests.json). A comparison entry, dialog visit and independent geometry check are different units of evidence.

Use [U0](U0.html) for the original baseline, [U1](U1.html) for windows, [U2](U2.html) for selection, [U3](U3.html) for icons and [U4](U4.html) for the integrated run. Start functional review with [B0](B0.html), then [B1](B1.html). The deliberate **Partial** label identifies open settings and geometry cases. **Review ready** means that operator input is still welcome.

Use a disposable checkout with the [verified measurements](../../verification/README.md). First use the pinned interpreter and a disposable Qt profile for `docs/usability/build_selection_review.py --art --u21` and `docs/usability/build_gallery.py --u21`. The [gallery](evidence/U21-gallery.json) and [earlier U11 comparison](evidence/U11-gallery.json) retain separate source identifiers. With the matching U21 captures and evidence present, rebuild the local review in this order.

```powershell
python -IB -X utf8 docs/usability/build_command_review.py --u21
python -IB -X utf8 docs/usability/build_selection_review.py --u21
python -IB -X utf8 docs/usability/build_icon_review.py --u21
python -IB -X utf8 docs/usability/build_checks.py --u21
python -IB -X utf8 docs/usability/build_spline_review.py
python -IB -X utf8 docs/usability/build_click_guide.py
python -IB -X utf8 docs/usability/build_profile_guide.py
python -IB -X utf8 docs/usability/publish.py
```

The [two-leg guide](U21-PATHS.html) reads [measured frames](evidence/U21-paths.json) from the [New Model procedure](check_new_model.py). Its image hashes and focus points belong to the named runs. The [contact panel](U21-WALK.html#contacts) reads [the five saved positions](evidence/U21-contacts.json). The [signed wall panel](U21-PATHS.html#nx-compare) compares the two 14-case records. Keep the measured direction and the two explicit differences visible. Both guides embed [their shared stylesheet](procedure.css) on generation. Compare the label-on and label-off captures on the same projection and profile.

The [recognition trial](ICON-REVIEW.html) checks two command symbols at a time using the light and dark vectors from the matching checkout. It shuffles twelve pairs. An operator can download a local text record of the first choice, palette, size and language. A browser check of the score and labels confirms the page works. Only an operator can assess which icons are recognizable.

### Earlier reviews

Use a checkout of the relevant historical build to regenerate earlier sources, artwork or counts. Avoid writing older results into current evidence.

Edit the gate content in [reviews.json](reviews.json). Run the following commands from the project root with a documentation interpreter. Use Python 3.10 or newer. Only the first needs [additional documentation libraries](../TECHNOLOGY.md#command-translation-and-review-services). The generated HTML, images, style and evidence folders travel together. Opening `index.html` from a local copy requires no server.

```powershell
python -IB docs/usability/build_options.py
python -IB docs/usability/build_commands.py
python -IB docs/usability/build_checks.py
python -IB docs/usability/build_checks.py --u8
python -IB docs/usability/build_command_review.py
python -IB docs/usability/publish.py
```

The [historical U4 test index](CHECKS.html) reads the [complete case list](evidence/U4-tests.json). The generator checks its digest and counts against [the integrated result](evidence/U4.json). It will reject missing sources and mismatched runs.

The [U8 test browser](U8-CHECKS.html) reads the [U8 case list](evidence/U8-tests.json) and [U8 result](evidence/U8.json) using the same checks. The [one-page overview](HANDOVER.html) is a dated, standalone HTML page. If the tested build changes, update its links, counts and source prefix, and verify its print layout separately.

Keep `reviews.json`, the page generator and the generated pages synchronized. `focus` selects the page copied to `index.html`. The service-free comparison does not load data over the network. The linked Siemens references require internet access. Check every page at wide and narrow widths. Verify screenshot buttons and full-size links, icon search, all command filters, each topic, feedback download and copy. Check the [first steps page](../../bat/GettingStarted.html) in an installed build. Restore a script or figure if it fails before publishing the review.
