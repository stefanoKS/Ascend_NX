# Matching the NX modeling workflow

26 December 2026 · [Current review](U20.html) · [Command index](U20-COMMANDS.html) · [Input browser](SELECTION-REVIEW.html) · [Feedback form](U20.html#feedback-title)

The comparison target is an operator completing the same part and assembly tasks in the same order with predictable picks, previews, errors and recovery. Keep one modeling session. Use NX 2406.1700 as the reference release and record the actual role, screen, units, language and customizations. [U20](U20.html) measures the current part workflow. [U17](U17.html) records the external STEP returns on the earlier U16 program. The [private solver check](evidence/U20-robot.json) was repeated on U20. No percentage of NX parity has been established.

## What we can reproduce today

[Regions and saved sides](U13.html) · [Joined sections](U14.html) · [Face and edge rules](U15.html) · [Tool controls](U16.html) · [Assembly and exchange](U17.html) · [Curve members](U18.html) · [Surface starts](U19.html) · [Command access](U20.html) · [Click-by-click guide](SELECTION-GUIDE.md)

- [History and visibility](U9.html) — Two bores on a plate distinguish an actual change of model history from a moved bar. Verify the sketch can be restored and edited. In Siemens help the [Current Feature column](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654296/id654261/partnav_stnd_col_names.html) changes the current feature. The additional Ctrl gestures in Ascend NX are operator shortcuts. Protect Ctrl multi-select on names. Compare [Show Parents](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654296/id654326/partnav_mb3_popup_selection.html) with the narrower Show Sketch action.
- [Curve and edge intent](U10.html) — Start with [Extrude](SELECTION-REVIEW.html#extrude/section), [Composite Curve](SELECTION-REVIEW.html#composite/sections), [Swept](SELECTION-REVIEW.html#swept/sections) and [Through Curves](SELECTION-REVIEW.html#through_curves/sections). Compare [rule choices](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654176/xid930484.html), [section construction](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654176/feat_sel_intent_egsection.html), [collection edits](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/modeling/id654176/feat_sel_intent_modify.html) and [scene controls](https://docs.sw.siemens.com/documentation/external/PL20231101866122454/en-US/nx_help/nx/2406/nx_help/en-US/selecting_objects/xid1852418/uiu_selection_intent_ov.html). Document which reference is saved when the input changes.
- [Compare one open path](CURVE-INTERACTION.md#compare-six-commands-on-one-path) — Five choices on six tools produced 30 verified results. Repeat with a branching path, split owners and a tangent gap. Use [the two bores](SELECTION-REVIEW.html?rule=Equal%20radius#move_face/face) to check which faces move, then repeat with split STEP faces.
- [Symbols and layout](U11.html) — Compare the construction described by every method, edge rule and filter. The [current gallery](U20.html#tools) uses original artwork. Visibility, legibility at actual command size and recognition by an experienced user are separate tests.
- [Integrated checks](U20.html) — On the base part, 441 pick rows opened at startup. Alternate inputs exposed another 197 after changes. See [Thicken → Add chain](SELECTION-REVIEW.html#thicken/chain) and [Extract Geometry → faces](SELECTION-REVIEW.html#extract_geometry/face). Two internal rows were never exposed, `extrude.plane` and `resize_blend.end_plane`. The first command has dedicated direction and limit inputs. The second offers Selected and Connected with no mirror-plane mode. Treat these as dormant implementation fields. The input audit measures menu availability and cancellation. It gives no automatic credit for geometry or authoring behavior.

### Keep these boundary cases in the comparison

- The [two-bore plate](evidence/U9-plate.json) verifies real rollback. During a Through Curves pick with an initial Solid Bodies filter, hold Ctrl and press a Time Stamp. Cancel with Esc before releasing the mouse. Verify the filter returns and a new Ctrl-click is required to move history.
- [Three cutter layouts](evidence/U10-span.json) verify that a deleted cutter does not retarget an extrusion. Also replay [the spline example](CURVE-INTERACTION.md) keyed to the order of its three crossings. Equal area alone cannot prove that the reference is correct.
- [Twelve icon pairs](ICON-REVIEW.html) let an operator inspect actual command drawings and save a local response. Try Move Face and Move Edge at 16 px in both palettes, then compare their native popups on a physical monitor. Browser rendering and Qt can differ.

## Order for the next comparisons

U13–U20 now have measured [gate reviews](GATES.md). A reported failure in an existing command takes priority. Use the same part and selection order in both applications. Keep a list of confirmed differences, unresolved items and what the comparison did not cover.

The first three comparisons below carry forward the unresolved parts of U18–U20. [U18](U18.html) covered a fork over a split cylinder, immediate and delayed picks and exact curve members. [U19](U19.html) measured a reversed rail and sweep seam. [U20](U20.html) covered display scale on virtual screens and actual control hits. Each comparison still needs an operator and less regular imported geometry.

| Review | Reproduce first | Evidence needed | Operator input |
| --- | --- | --- | --- |
| U21 · Imported boundaries | Put a trimmed spline beside a split imported face and a branching path. Start with the [recorded rail](evidence/U18-composite.json). Compare selection-first with feature-first, filters, click delay, cycle, removal, partial spans and profile ambiguity. | Logged pointer target, tool row and actual owner and members at each step. Block stale picks and silent extra curves. Measure the selected side after an edit and a reopen. | First wrong highlight and intended member. |
| U22 · Surface control | Mix open paths with a periodic seam. Compare a reversed section, alignment, guide interaction, law direction, G0/G1/G2 support and thickness at sharp bends. | Sample the surface and inspect derivative continuity, edge order, wall direction, tolerance and saved references. Separate unsupported combinations from geometric failure. | A representative problem surface, expected seam and boundary behavior. |
| U23 · Visual and keyboard review | Compare each control with its NX 2406 role. Exercise window resizing, themes, Japanese text, Tab order and moving a popup between monitors. | Record actual role, scale and physical input. Repeat prior automated cases and review confused icon pairs at command size. | Role and display settings plus one ambiguous command or menu. |
| U24 · Assembly follow-up | Edit a shared subassembly in context, change its arrangement, remap a constrained mirror, and repeat STEP transfer with names and colors under review. | Occurrence paths, orientation, remaining freedom, mate references, undo and reopen. Compare appearance separately from B-rep and hierarchy. Run the robot second. | Required mate and downstream data contract. |

Create an HTML review with each implemented check. A proposed packet does not authorize a new milestone. Drafting remains outside these comparisons until M4.

## Record each option once

1. Record the command ID, ribbon tab, group, caller, Work Part, units, document state, role and an official source. Use [Siemens help](../NX-SOURCES.md) first, then public NXOpen metadata for types and properties. Verify visual details on a licensed reference when available. Keep private files and vendor assets out of the repository.
2. Capture the same starting selection and view. Record entry, hover, left click, Ctrl or Shift, middle click, right click, keyboard acceptance, error handling and Escape. Count actions only where both starting states match. Distinguish an extension from a documented gesture.
3. For each input, identify possible objects, filter changes, scope, priority, propagation, stop conditions, reversal, references and admissible modifiers. Record a successful and rejected pick and the exact state after cancellation.
4. Confirm a visible geometric change through measured B-rep results, displayed dimensions, parent edits, native save/reopen, undo and redo. Repeat the selection with the result hiding its parent, an overlapping occurrence and a changed parent. Check rebuilt references before applying an edit.
5. Retain separate verdicts for **identified in help**, **observed in NX**, **opened in Ascend NX**, **interaction verified**, **geometry verified**, **exchange compared** and **operator accepted**. A passing menu test cannot establish the later verdicts. Report any mismatch with reproducible steps and a test ID.

## Coordination and exit criteria

The [lead](../ORCHESTRATION.md#u16-assignments-and-follow-up) assigns one owner per file. A UI owner handles the active selection and focus, a geometry owner verifies the references and exact shape, and a visual reviewer checks icons and scale independently. The lead resolves shared contracts, verifies the pinned installer and runs the [continuous workflow](../WORKFLOWS.md) before publishing. A specialist sends any proposed permission request to the lead first.

For a review to close, provide the tested source fingerprint, scenario and verdict, remaining limitations, next action and user input. Keep the named failing example if a check fails. T14 still needs a separate clean Windows machine. Only the operator can approve the subjective match to their working environment.
