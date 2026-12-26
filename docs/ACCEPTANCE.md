# Verification plan

**Windows setup.** See the [I0 installation checks](usability/I0.html) for the published single-file installer, the local runtime and the desktop shortcut. The [five installed workflows](usability/evidence/I0-walkthrough.json) use a private profile on the development PC. A separate clean Windows x64 system with networking off remains necessary for T14. The historical timings below describe earlier snapshots.

**T00 passed.** See [measured results and the 39-row check](M0.md). The [integrated workflow](guides/INTEGRATED.md) and [command verification index](COVERAGE.md) describe later tests. The tables below give independent analytical expectations.

**T16 evidence.** The [individual command log](ACTIONS.md) covers all 306 M1–M4 rows with a specific example, expected and observed outcomes and recovery information. The [structured record](evidence/actions.json) identifies the test and source fingerprint. Read each row's limits, especially read-only operations and checks performed on this machine. For M0, retain the original G4 results. Full release sign-off remains open.

**T11 to T15 evidence.** See the [project lifecycle](../tests/accept_exchange/test_projects.py) and [transfer tests](../tests/accept_exchange/test_transfer.py), the [external NX returns](EXCHANGE.md#external-results), the [local offline ZIP trial](evidence/offline.json), the [working-set trial](evidence/endurance-extended.json) and [measured timings](evidence/performance.json). The isolated local test leaves T14 open. This PC already has NX installed. A clean machine and a directly observed operator comparison remain outstanding.

**Datum settings regression** · The [revision 2 checks](guides/DATUM-SETTINGS.md) extend T00 with offset series, ordered motions, pivot and normal checks, 74 methods, interactive handles, grid drawing and legacy project migration.

## Holiday checkpoint

The [validation record](VALIDATION.md) connects the published 1,508-test run to its source and lists later work separately. The subsequent run was interrupted after 868 successful test lines. Coverage and action reports remain attached to the completed run.

- T06 and T08 include [on-model dimensions](guides/DRIVING.md) and [new constraints on imported geometry](guides/SEAT-COMPONENTS.md). The [second transfer](evidence/nx2406-seat.json) checks geometry after the native edit and reopen.
- T05, T12 and T13 have additional focused checks for [extracted sheets](guides/EXTRACTION.md), explicit trim curves and an omitted-curve repair. The [surface returns](evidence/nx2406-extract.json) are later than the published discovery.
- T14 needs a separate clean Windows installation. T15 has earlier timing and endurance runs. A complete timed W0–W6 report and a human comparison with NX remain outstanding.

## T00 · Datum and CSYS prerequisite

This gate is standalone and precedes all sketches. The lead and independent verifier use a blank part. No sketch, extrusion, component, surface or STEP file is needed to complete the test. Record the host build, expected and observed coordinates, persistent reference IDs and undo depth. Check every M0 row of the [register](FEATURES.md).

| Case | Action | Expected result |
| --- | --- | --- |
| T00.1 | Start a millimetre part. Make CSYS A at (100, 20, 5) with +90° about absolute Z. | Local X points along absolute +Y, Y along −X, Z along +Z. Its basis is orthonormal and right handed. |
| T00.2 | Express local point (10, 4, 2) and direction (1, 0, 0) in absolute coordinates and convert back. | Point (96, 30, 7), direction (0, 1, 0). Translation affects the point only. Inverse conversion restores the inputs. |
| T00.3 | Offset A's XY plane by +12 mm. Place a point at local (10, 4, 12). Reflect that point in A's YZ plane. | Plane z = 17. Point (96, 30, 17). Reflected point (96, 10, 17). The normal of the support remains +Z. |
| T00.4 | Set WCS to A, capture a nonassociative copy, then translate, rotate and reset WCS. | Absolute basis, A, copy, point and existing plane remain fixed. Displayed coordinates follow the selected reporting frame. |
| T00.5 | Change A's absolute X from 100 to 125 mm. | Linked point moves to (121, 30, 17). The snapshot stays put. Stable child IDs survive. Undo and redo restore each respective result. |
| T00.6 | Define an axis by two points and a plane by three. Try equal points, collinear triples, near-parallel directions, a zero vector, a circular reference and an invalid unit. | Reject each invalid construction with the relevant input identified. No half-created objects or silent direction flips. |
| T00.7 | Browse Modeling, Curve, Surface and Assembly during preview. Cancel, Apply once, cancel again, undo, redo, save and reopen in a fresh process. | Preserve owner, values, active references and camera across tabs. One accepted change gives one undo entry. Reopen preserves the feature graph and coordinates. |
| T00.8 | Repeat a 25.4 mm offset in a one-inch display context. Hide and reveal the construction geometry, then resize the visible plane. | Exact same model-space support, selectable orientation and stable references. Display size and visibility do not change geometry. |

Proposed limits for these analytic reference tests are 0.000001 mm point error and 0.000000001 absolute error in unit-vector components and determinant. Validate near-degenerate cases using a documented scale-aware threshold. These limits do not authorize healing imported bodies. After G4, W0 uses the aligned fixture CSYS instead of the rotated numerical test.

## Reference design

The [guide fixture data](fixtures/guide-fixture.json) defines the reference configuration in millimetres. Follow [W0 through W4](WORKFLOWS.md) in the same session. M1 uses the plate and both pins through W4 step 2. M3 and M4 add a rotated subassembly with two handed stops. The subassembly rotation is deliberately canceled by local child rotations so a double transform is easy to detect.

| Reference | Quantity | Construction and expected result |
| --- | --- | --- |
| Plate | 1 | 120 × 60 × 10 block, two Ø10 through-holes at x = ±35. Volume 72,000 − 500π mm³. |
| Pin | 2 uses of 1 definition | Ø10 × 10 shaft, Ø16 × 4 head. Each volume 506π mm³. Undersides at z = 10. |
| StopL and StopR | 1 each | 24 × 16 × 8 blocks with an off-center Ø4 blind hole 3 deep. Each volume 3,072 − 12π mm³. Top openings at (−47, 16, 18) and (47, 16, 18). |
| Complete fixture | 5 solid instances | Four distinct part definitions, two assembly definitions including the root, six non-root occurrences. Bounds from (−60, −30, 0) to (60, 30, 18). Summed volume 78,144 + 488π = 79,677.097215 mm³. No positive-volume overlap. |

At the reference pose all leaf axes are world aligned. The Stops parent rotates +90° around Z and translates by (0, 12, 10). Its children rotate −90° and translate in that parent by (0, 52, 0) and (0, −52, 0). Calibrated spin is zero for both pins. Keep an optional rendering-only wrapper or synthetic root separate when counting imported products.

**Comparison limits for these synthetic cases only.** Position, bounds and dimensions within 0.001 mm. Orientation within 0.001°. Volume error at most the larger of 0.001 mm³ and one part per million of the expected value. Compare each leaf and the total. Count entities and shared uses exactly. Compare principal axes, actual features and blind-hole direction as well as mass. A match in volume cannot establish the correct hand. Do not use these test limits to mutate incoming geometry or set global healing tolerance.

## Continuous Modeling test

Record the entire W0 to W4 core sequence without resetting the document, reopening the fixture or switching workbenches. A temporary sketch edit, choosing a command and explicitly setting the Work Part are normal interactions. A mandatory category selection, lost section, second viewport for authoring, manual geometry transfer or discarded command inputs fails T01 or T02 even if the final model looks correct.

1. Start Extrude with a 10 mm limit. Cancel the internal sketch and check that the dialog retains the previous section and limit. Finish the sketch on the second attempt. Confirm the same dialog resumes with the preview. Cancel the outer command and verify no orphan geometry. Commit on the next attempt and check that one undo removes the feature and its internal sketch. Redo.
2. Use the standalone line in W2. Cancel its consuming Extrude and verify the line survives. Repeat and commit the sheet. Trim the same plate. Inspect the blank and trimmed volumes before drilling. Keep the construction sheet editable in the native model and exclude it from the default STEP scope.
3. Continue to place and mirror the pin. Edit Plate with Guide still displayed and verify the response of both pins. Undo across placement and feature edits in the order they were committed. Restore the fixture before export.
4. In a regression run, repeat the nested and standalone cases with Revolve. For a valid closed section, preview both body types from the same command. Confirm that selection, edit ownership and undo work identically from Home, Command Finder and a context menu.

## Required tests

| ID | Requirements | Exercise | Pass condition |
| --- | --- | --- | --- |
| T01 | U1, U2, U7, A06 | Run the continuous case above. Alternate between root, plate and one nested occurrence. Make a part own a body and a child. | One viewport, correct owner, correct local coordinates, no lost assembly or category switch. |
| T02 | U3-U7 | Check nested sketch return and cancellation as above. In a separate test preselect and postselect, filter overlapping faces, flip preview, Apply twice, Cancel and undo twice. | Nested inputs survive. A stale preview never commits. Two Apply actions produce exactly two transactions. Undo restores the initial state. |
| T03 | P01-P03 | W1 plus a constrained slot, spline and construction axis. Add a redundant dimension and then a contradictory one. Enter a cyclic expression. | Degrees of freedom and conflicting inputs shown. Failed changes leave prior values. One inch evaluates to 25.4 mm. |
| T04 | P04, P05 | Inspect the reduced fixture at W4 step 2 after undo. On a copy, extrude a second solid. Unite, intersect, subtract and pattern a hole. Change depth and spacing. | Valid solids and correct material side. Base plate and pins before extra changes equal the reduced analytical total of 72,000 + 512π mm³. |
| T05 | P06 | Check W1 and W2. For curved sections, use Through Curves, reverse a section, sew a swept patch and widen a gap past tolerance. Sew six square faces of a 10 mm cube and repeat with a missing face. | Plate goes from 76,800 to 72,000 mm³ before drilling. Flag the open seam. Closed cube is 1,000 mm³. Missing face gives an open shell with four boundary edges. |
| T06 | P07, P08 | W6 on the reference plate. Offset the top by +2 mm while keeping both holes through. Enlarge one hole to Ø12. Measure before blending. | Expected volume (7,200 − 61π) × 12 mm³. Undo and native reopen preserve the import and subsequent edits. Invalid healing leaves the solid intact. |
| T07 | P07, A06 | Edit a parent sketch, reorder independent features, suppress a supporting feature, then repair a lost reference. | Valid references survive. A missing or ambiguous reference is reported by feature and occurrence. Never attach automatically to a merely similar face. |
| T08 | A02, A03 | W3 sequence from a free pin to coaxial, seated and rotation-locked. Try contradictory offsets, cancel a move and unfix in a separate test. | Remaining freedoms 6 → 2 → 1 → 0. Suppression restores motion. Fixed items stay put. Conflict names the relations and restores the last solved pose. |
| T09 | A01, A04, A06 | W4 reuse, shared edit, make unique, mirror asymmetric stops and test a linked and independent hand. | Both pins track their own holes. Shared edits propagate only where intended. Opening positions, direction, rigid rotations and definition counts match. |
| T10 | A01, A03, A05 | Nest, regroup, replace, relink and pattern components. Move them in parent and absolute frames. Deliberately overlap the stops. | World poses preserved on regroup, valid mate remapping or a repair prompt, correct quantities and exclusions. Original fixture reports contact only. Overlap is detected. |
| T11 | X1 | Save and reopen native data in another process and folder. Simulate interrupted save, missing link and unknown schema. | Relations solve and parameters edit. Last good file survives. Recovery, unresolved references and unsupported schemas are explicit. |
| T12 | X2 | Run every [exchange direction](EXCHANGE.md). Test one solid, two sheets, the full fixture and a 1 × 2 × 3 inch reference block. | Geometry, orientation, separate sheets, hierarchy, shared definitions, units and placements pass. Inch block measures 25.4 × 50.8 × 76.2 mm. Compare provided names and color mappings. |
| T13 | X2 | Truncated file, absent units, damaged shape, hidden and suppressed items, duplicate labels, canceled transfer and locked destination. | Explicit diagnostics and scope report. No silent scaling or deletion. Source, active document and previous destination remain intact. |
| T14 | X3 | Install in a clean Windows x64 environment with networking off and no NX, CAD server or pre-installed FreeCAD. Run W0 to W5 and reopen. | Runs as standard user without network requests for entitlement, missing components or a change to another application's profile. Notices included. |
| T15 | X4 | Measure W0 to W6 and patterned models. Repeat edit, save, reopen and undoable changes for 50 cycles. | Report actual medians, instability and resource use. No crashes, unexplained growth, lost references or geometry drift. Check the budgets below. |
| T16 | All 3D | Build one small example and one recovery case for every M0 to M4 item in the [register](FEATURES.md) and [requirements](REQUIREMENTS.md). | Track command, input, expected geometry, actual output, undo and persisted state. An untested required command keeps R4 open. |

Additional T08 and T12 evidence covers the [driven linear stage](guides/LINEAR-STAGE.md), [three NX returns](evidence/nx2406-stage.json) and [three through-stack hole trials](evidence/nx2406-series.json). Reproduce the local checks with `.\run.cmd test tests.motion.test_screw tests.accept_exchange.test_machine`. Follow [the external procedure](EXCHANGE.md#machined-assemblies) to repeat independent STEP translation.

T12 also covers [six mixed-object scopes](evidence/nx2406-moves.json) with [reproduction instructions](EXCHANGE.md#mixed-object-copies). Use [Indexed Plates](guides/MOVE-OBJECT.md) to check the placement and optional paths before transfer. NX may split a grouped copy into independent items in one product.

## T17 · Curves, sweeps and surface integration

The [integrated Qt cases](../tests/sweep_options/test_t17.py) exercise the following cases. The [sweep guide](guides/SWEEP-OPTIONS.md) records analytical targets, solver scope and reproduction steps, including the three extended examples.

After T00, construct a guide using explicit datum references and test these M2 cases. Repeat with a preselected section and with an active section collector. Changing a tab must not interrupt the command.

| Case | Required result |
| --- | --- |
| Sweep a 10 × 4 mm rectangle along a normal straight path 80 mm long | Valid solid, volume 3,200 mm³. An open 10 mm segment on the same path yields an 800 mm² sheet. |
| Sweep a straight tube with outside diameter 12, bore diameter 8 and length 80 mm | Material volume 1,600π mm³. Preserve the hollow section on a tangent bend with adequate radius. |
| Sweep an asymmetric section around a quarter-circle | Preview alignment and end orientation. Inspect the asymmetric corner for unintended twist. Reverse the path and test the chosen orientation rule. |
| Build a two-guide transition and a through-curve mesh | Check input ordering, preserved cross sections and boundaries. Reject a guide missing its required crossing and identify the offending pair. |
| Project and bridge curves, sew neighboring patches, then move the parent CSYS | Verify positional and requested tangent or curvature continuity, update the dependent features and retain references after reopening. |
| Break a chain or force a self-intersection | Identify the failing segment, preserve the prior result and permit repair or cancel. |

For the extended wave, additionally inspect the section dimensions at three stations on a variational sweep, highlight flow across a styled sweep and the analytic envelope of a translated block. Record separate evidence for each. A passing straight sweep cannot close those rows.

## Responsiveness and evidence

Provisional local targets on the reference PC at 1920 × 1080 are at least 30 frames/s during orbit of 500 reused simple components, 95th-percentile hover feedback below 100 ms, simple plate preview below 250 ms and a 100-component simple assembly update below one second. Use fixed tessellation, repeatable viewpoints, warm-up and at least 30 samples per latency. Report cold startup separately. Calibrate basic navigation at M0. Measure plate previews and assembly workloads after M1. Record any target changes with reasons.

For every run log the build, dependency versions, machine, units, fixture revision, operation, expected and actual measurements, elapsed time and artifact paths. Store failures with a minimal reproducer. Use pass, fail, blocked or not run. The lead verifies independently authored incoming data as well as outgoing files read elsewhere.

**M4 requires T00 through T17.** Run the [workflow comparison](WORKFLOWS.md) when a normal reference session is available. Absent NX access, demonstrate independent exchange and run the application measurements, then explicitly mark NX-specific compatibility and speed as unverified. Do not drop a failed comparison result from the report. Drafting does not start while mandatory tests fail.
