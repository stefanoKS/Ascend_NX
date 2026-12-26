# Usability review gates

## C0 · Repository layout

The owner requested a clearer codebase after I0. A change in folder layout must preserve the installed user experience.

- **Source and entry points** — Keep the application launcher and `run.cmd` at the root. Put the application packages under `src`, group large implementation folders by responsibility and keep tests, verification and setup separate. Leave the three Windows setup choices easy to find under `bat`.
- **Examples and documentation** — Keep example launchers with the public models. Consolidate generated reports, remove machine-specific directory names from published paths, group user guides and repair links from documentation and review generators. Keep the dated evidence and original M0 record intact.
- **Verification** — Compare the full discovered suite, continuous workflow, entry points, desktop link, isolated install and native and STEP operations across the move. Check the GitHub installer on a fresh copy. Keep any private models, ignored prototypes and settings in place.
- **Owner input** — Flag any external scripts or shortcuts that still depend on a relocated file. Record the new paths and recovery options in the handover.

## I0 · First installation and desktop identity

The owner added a Windows installation entry point and a letter-free logo on 26 December. This gate follows B1. X3 and T14 govern portability. It does not start a new modeling or release milestone.

- **New PC** — A standard user starts with `Install.bat` alone. It downloads the application from the project. Setup downloads and verifies the pinned runtime, then checks a real workspace before publishing a desktop shortcut. A full checkout can supply all files offline. The user can cancel or change the destination.
- **Existing checkout** — Provide a shortcut to the live source so updates, the profile and private models stay in place. Keep runtime binaries, user profiles, installed copies and private CAD outside the source repository.
- **Verification** — Test paths containing spaces, independent profile, archive errors, cancellation, reinstallation, preservation of an unrelated shortcut, startup through the shortcut, offline use with the original folder unavailable and the Guide workflow. Inspect the icon at small and large sizes. Retest the full suite with the original datum evidence preserved.
- **Owner input** — Review first use and legibility. A separate clean Windows x64 machine without an existing CAD environment is required to close all of T14. Record its status independently of local results.

## Usability and modeling gates

The owner restarted usability work on 25 December 2026 UTC. On 26 December the owner added base command verification, the UR10e assembly benchmark and Windows installation. The lead may publish the integrated Ascend NX source to the requested repository. Drafting, the separate cross-part extraction prototype and distribution of third-party binaries remain outside this work. This sequence takes priority over the older [holiday handover](../../HANDOVER.md). Use the [HTML review](index.html) for evidence and decisions.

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

Use [U0](U0.html) for the original baseline, [U1](U1.html) for windows, [U2](U2.html) for selection, [U3](U3.html) for icons and [U4](U4.html) for the integrated run. Start functional review with [B0](B0.html), then [B1](B1.html). The deliberate **Partial** label identifies open settings and geometry cases. **Review ready** means that operator input is still welcome.

Edit the gate content in [reviews.json](reviews.json). Run the following commands from the project root with a documentation interpreter. Only the first needs [additional documentation libraries](../TECHNOLOGY.md#usability-and-assembly-changes). The generated HTML, images, style and evidence folders travel together. Opening `index.html` from a local copy requires no server.

```powershell
python -IB docs/usability/build_options.py
python -IB docs/usability/build_commands.py
python -IB docs/usability/build_checks.py
python -IB docs/usability/publish.py
```

The [test index](CHECKS.html) reads the [complete case list](evidence/U4-tests.json). The generator checks its digest and counts against [the integrated result](evidence/U4.json). It will reject missing sources and mismatched runs.

Check every page at wide and narrow widths. Verify screenshot buttons and full-size links, icon search, all command filters, each topic, feedback download and copy. Check the [first steps page](../../bat/GettingStarted.html) in an installed build. Restore a script or figure if it fails before publishing the review.
