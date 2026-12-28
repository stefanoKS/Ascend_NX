# File and exchange contract

## U21 · A pair of open sheets

The [part replay](usability/check_part_flow.py) extrudes a spline and a 20 mm line 5 mm along Z, saves the native project and exports AP242. A separate native reopen checks a datum edit from 5 to 11 mm and its undo. The [new comparison](usability/evidence/U21-exchange.json) starts with AP242 in millimeters and returns through an independent Siemens NX 2406.1700 AP214 export. The flat sheet measures 100 mm² and the curved one about 121.315232 mm². Both span 5–10 mm along Z. They touch along one line. Keep them as two unsewn sheets. Check validity on each shell separately. Do not infer a solid from their contact.

The transfer recovers the boundaries. The native project carries the datum, automatic tangent, linked spline points, selection intent, explicit visibility and feature edits. The geometric STEP return does not reconstruct these. The [trimmed edge case](../tests/curve_inputs/test_trimmed_import.py) is a separate local test of a STEP sheet beside a fork. It verifies a selected interval under re-trimming and rejects ambiguous replacements.

Use the [sheet checker](usability/check_sheet_exchange.py) to repeat the measurement. Start with the AP242 file under `en-light-100` in the new part replay folder. Import that file into the reference system without sewing. Save the result as a separate AP214 file in millimeters, with surfaces enabled. Supply the two full paths in this order.

```powershell
python -IB -X utf8 docs/usability/check_sheet_exchange.py "<part-walk-folder>\en-light-100\U21.step" "<return-folder>\Returned.step"
```

The checker writes a fresh local report and two native saves. It checks units, independent shells, STEP import reports, the reopened scene and 1,156 sampled points. It does not launch the other CAD system or certify who wrote the returned file. Record that provenance during the external test.

## Earlier U17 and U20 exchange results

**26 December 2026 · U17 verification.** The U17 [assembly report](usability/evidence/U17-exchange.json) and [five-feature report](usability/evidence/U17-surfaces.json) use source `a642007c9c03`. Earlier exchange records below remain specific to their own revisions.

U20 repeated the [mirrored native example](usability/evidence/U20-pins.json), [Guide workflow](usability/evidence/U20-walkthrough.json) and [private UR10e check](usability/evidence/U20-robot.json) on source `a3ec0e67a385`. The independent Siemens read and return evidence remains tied to U17. The local round trip cannot extend it to this revision or to untested customer parts.

- Exported six synthetic Guides. Independent NX 2406.1700 imports covered AP203, AP214 and AP242 in millimeters and inches. Each fully loaded assembly returned as AP214 in the corresponding units. The importer recovered six definitions and six occurrences, including two nested occurrences and a shared definition used twice. Each return had five solid placements. Across all 30 placements the largest center error was below 1.4 × 10⁻¹¹ mm. The measured symmetric volume difference was zero.
- Sent a separate AP242 millimeter fixture with Swept, Through Curves, Through Curve Mesh, Law Extension and Thicken. After the AP214 return, the largest absolute differences were below 1.1 × 10⁻⁷ mm² for area, 2.8 × 10⁻⁷ mm³ for solid volume and 1.3 × 10⁻⁹ mm for centroid.
- A missing occurrence name was synthesized. Some colors can be defaults and overrides can be lost. This run covers these fixtures and settings only. It does not qualify semantic PMI, all STEP entity classes, external files, appearance fidelity or arbitrary part tolerances.
- In U17 the [native mirror example](usability/evidence/U17-pins.json) preserved both uses, the four mates and the new placements. The separate [UR10e solver test](usability/evidence/U17-robot.json) used the original private model locally. Only synthetic fixtures went through NX during U17.

Keep an [FCStd master](guides/INTEGRATED.md) for editing and a separate STEP copy for exchange. The [historical trials](VALIDATION.md#independent-step-checks) include 37 returns across eight families and nine separate NX-authored inputs. The [original AP214 trial](evidence/nx2406-roundtrip.json) provides earlier context. The [UR10e check](#separate-ur10e-transfer) is a separate secondary benchmark. Each result applies to the recorded files, translator versions and settings.

## Choose the right file for the job

| Purpose | First target | Expected result |
| --- | --- | --- |
| Continue authoring | Native project, FCStd with versioned project metadata | Editable features, sketches, expressions, assembly links, placements, relations, appearance and persistent IDs after restart. |
| Send a complete editable design to another installation | Self-contained native copy with checked references | Same native behavior with the matching application and extensions installed. No hidden dependency on the originating path. |
| Exchange with NX or another CAD tool | Single-file STEP, .step or .stp, default AP214 | Exact boundary representation of supported solids and sheets, nested product structure, repeated uses, poses and supported metadata. |
| Choose a tested combination | AP203, AP214 and AP242 in inches and millimetres | Report the tested subset per exporter and reader. Do not advertise a protocol based on its presence in a settings list. |
| Optional future investigation | Parasolid XT, .x_t or .x_b | Evaluate independently only if a suitable no-fee implementation and distribution terms are confirmed. |

STEP is a neutral ISO exchange standard. The implementation can be open source. [Siemens describes XT as a published format](https://blogs.sw.siemens.com/plm-components/parasolid-data-exchange/), while the [OCCT Parasolid importer](https://occt3d.com/components/parasolid-import/) is a separately purchased component. Choose STEP for the required route. Native NX .prt translation is outside this plan.

## Tested STEP settings

Choose **File → Export STEP**. Start with **Displayed assembly** and leave the visibility filter off to include hidden but active components. Select a **Work part** or **Selection** scope to exchange only that subset. Use **Save report** to write the transfer results next to the STEP file. Every save writes to a staging file and checks structure, name, scale, body properties and occurrence transforms before replacing a destination.

| Protocol | Geometry and structure | Appearance and losses |
| --- | --- | --- |
| AP214, default | The OCCT AP214IS writer transfers the supported B-reps and product structure. | Whole-body colors. NX can change identifiers, occurrence labels and color assignments. |
| AP242 | The AP242DIS writer transfers precise shapes, placements and shared products. | Whole-body colors. No semantic PMI, tolerances or joint semantics. |
| AP203 | The CONFIG_CONTROL_DESIGN writer transfers geometry and product structure. The reader also recognizes the trial edition 2 inputs. | The writer omits colors and reports that omission. |

Each writer accepts mm or inches. The translator uses [OCCT's STEP options](https://occt3d.com/dev/doc/overview/html/occt_user_guides__step.html) through the bundled Part extension. The adapter serializes access to the writer and restores AP214IS and mm, including after an exception. The selected protocol is checked against the actual file schema and the declared length units. Reads normalize lengths to mm. A missing unit or conflicting length scale blocks import.

### Progress, cancellation and file ownership

The [File commands](../src/ui/transfer.py) handle small transfers directly. The [progress window](../src/ui/transfer_progress.py) starts a [disposable worker](../src/ui/transfer_worker.py) for imports of at least 1 MiB. On export, any one threshold in the resolved graph is sufficient for that route. The thresholds are 32 combined body and component records, 200 faces, 800 edges or 1 MiB of retained STEP payload.

Review the staged import before replacing the open model. An accepted import needs **Save As** for its native file. For large exports the worker uses a snapshot including unsaved edits. The main application checks the report, staged output, cancellation, document and destination before replacing the destination on the same volume. A changed destination blocks the operation. This check cannot lock out a concurrent writer. Cancellation may be delayed during synchronous stages. See [STEP transfer windows](usability/STEP-WINDOWS.md) for the exact boundaries.

### Save the transfer report

The import preview offers **Save report…** before accepting or cancelling the import. For export, select **Save report next to the STEP file** or use **Save report…** in the results. The UTF-8 JSON report can be shared separately after checking the product and component names for sensitive data. Exclusions count items for each occurrence in scope, so a suppressed feature in two uses contributes two to its total. The first 100 examples include the reason and the item and product names. Full totals are retained. Reports are staged separately. A failure writing an optional report does not discard an already validated STEP export.

See the [transfer cases](../tests/accept_exchange/test_transfer.py) and the [project lifecycle cases](../tests/accept_exchange/test_projects.py). Run `.\run.cmd test tests.accept_exchange.test_transfer tests.accept_exchange.test_projects`. These tests check saved independent measurements and do not require NX to be installed.

### Parts with multiple bodies and curves

A leaf part with several solids or open sheets uses multiple representation items in one STEP product. This keeps a shared multi-body part reusable without introducing additional components. The reader recognizes separate untransformed solid, sheet and curve representations as geometry of the same part. A malformed grouping or unresolved link stops the transfer. An assembly node may contain its own geometry and child components. The writer attaches local solids and sheets to the owning STEP product. It does not add body occurrences. The importer still accepts the earlier explicitly marked auxiliary body products. AP203 exports use anonymous creator and organization fields to avoid transferring the workstation login.

**Include model curves and sketch outlines** is an opt-in export setting. Use **Selection** to send a specific path or a sketch already used in a feature. Construction objects stay excluded. STEP retains exact edge geometry. Wire grouping, colors, line styles and sketch constraints can change. When a translator merges separate curves into one set, the importer separates paths by endpoint incidence at 0.0000001 mm, stopping at branches. This leaves the original edge geometry intact. Read the report for edge count, total length and regrouping warnings.

### External results

The [three nested, mixed assembly checks](evidence/nx2406-local.json) exercise a base plate, two rotated uses of one housing with two local solids and a sheet, and two uses of the same pin in each housing. Each AP203, AP214 and AP242 file in inches returned from NX in AP214 inches. All nine placed solids per case had zero measured symmetric difference at the 0.00001 mm Boolean tolerance. All six transforms, both sheet orientations and all local body names ignoring case passed. The maximum translation error was below 0.000000000016 mm. The largest observed RGB channel delta and each returned occurrence name are recorded. The AP203 source had no assigned colors.

An earlier AP242 trial was rejected. NX 2406 read the child uses but omitted all local bodies when an assembly linked a generic representation with a separate geometric context. This preserved only the four placed pin solids. The current AP214 and AP242 writers emit separate typed solid and surface representations sharing the parent context. The importer also supports geometry in the primary shape representation or a second shape definition binding. [The local product tests](../tests/exchange/test_local_products.py) check these forms and direct STEP record counts. A successful local readback alone did not expose the AP242 failure.

The [six outgoing checks](evidence/nx2406-output.json) used an independent NX 2406.1700 STEP importer for each protocol and both file units. Each imported model created six native files. NX re-exported the displayed assembly in AP214 in the corresponding unit. Each returned assembly contained six definitions, six occurrences, two nested stops and two uses of one pin. All 30 placed-solid comparisons returned 0 mm³ symmetric difference at the tested kernel tolerance. Maximum center-of-mass displacement was below 1.4 × 10⁻¹¹ mm. This is the Guide fixture, with no color or label guarantee. [An earlier AP214 run](evidence/nx2406-roundtrip.json) recorded the NX solid validation counts.

[Nine additional NX exports](evidence/nx2406-schemas.json) test the input side with two NX-authored blocks and one assembly for AP203 edition 2 and AP242 editions 1 and 2. Local [unit, sheet and hierarchy checks](../tests/exchange/test_step_output.py) use the same OCCT build on both sides. Only the external trials test NX interoperability.

[Seven further returns](evidence/nx2406-shapes.json) exercise a linkage at 53°, a twisted shaft, an open twisted sheet in inches, a three-body part and three curve transfers. The linkage kept eight occurrences, shared arms and four shared pins. All analytic solids returned zero symmetric difference at the 0.00001 mm Boolean tolerance. For one upper pin the tighter default Boolean returned an inconsistent result at coincident faces. The checker also tests each pin at 120 boundary points, with maximum error below 0.000000001 mm. Twist checks at 17 stations differed from the specified section coordinates by less than 0.000009 mm. NX opened Base, Pin and Vane as one part with three individually named bodies. All three curve sets returned seven edges in four recovered paths. The returned rectangles each extruded to 1,000 mm³ within 0.0001 mm³.

### Reproduce the comparison

The product runs offline. The optional middle step below needs a normally licensed reference system and does not run as part of discovery or package setup.

1. From the repository root run `.\run.cmd check-step-output .runtime\trial --prepare` with a new directory. Six subdirectories receive distinct files named `Guide.step`.
2. In each subdirectory separately, import that file through the matching NX STEP importer into a new part named `Guide-NX.prt`, with surfaces and solids enabled and flattening disabled. Use separate NX sessions to prevent cross-trial reuse. Load all children, then export the display part as AP214 to `Returned.step` in the original file units. Retain the six generated parts in that subdirectory for the count check.
3. Run `.\run.cmd check-step-output .runtime\trial`. The [external-return checker](../verification/outgoing.py) verifies the sent and returned products against a fresh native Guide and writes the report only after all six pass. Only measurements, hashes and counts belong in versioned evidence. Keep the trial files private.
4. For the separate authored inputs run `.\run.cmd check-nx-exports <blocks-folder> <assembly-folder>` with the file names from the [input report](evidence/nx2406-schemas.json).

5. Run `.\run.cmd check-shapes .runtime\shape-trial --prepare` to generate seven synthetic cases. As in step 2, use the matching protocol for each folder, retain the file units and enable curves as well as solids and sheets in both directions. Keep all five generated parts for the linkage and one per other case. Run `.\run.cmd check-shapes .runtime\shape-trial` to [measure all seven returns](../verification/shape_trials.py). This test compares fresh geometry, source and return with no dependency on NX during measurement.
6. Run `.\run.cmd check-products .runtime\products --prepare` in a fresh location, transfer each file through NX as in step 2 with inches in both directions, then run `.\run.cmd check-products .runtime\products` to measure [local geometry and child components](../verification/local_trials.py). Each case must retain three native files.

### Edit and return an imported assembly

The [second Guide transfer](evidence/nx2406-seat.json) checks the entire edit between independent exchanges. Start with the six **Returned.step** files and the matching output report from steps 1–3 above. The checker verifies the SHA-256 digest of each input. Use fresh folders for the second transfer.

1. Run `.\run.cmd check-seats .runtime\trial .runtime\trial-seats --prepare`. For every combination the program reads the first NX export, uses [Seat Components](guides/SEAT-COMPONENTS.md), [drives the two bores](guides/DRIVING.md), raises the plate and the independent stops, saves and reopens a native project and adjusts the spacing. It rejects overlapping bores before writing the revised product to **Guide.step**.
2. Repeat step 2 of the first comparison inside each new folder. Import each revised assembly as its own schema and units. Fully load all components, keep the six native files and export the displayed product as **Returned.step** in AP214 and the same units.
3. Run `.\run.cmd check-seats .runtime\trial .runtime\trial-seats`. The [checker](../verification/seat_trials.py) repeats the edit on the first inputs, verifies the geometry and placements, then compares the revised outputs and the second NX returns against that reconstruction. Use a disposable checkout to reproduce the measurements if you need to keep an earlier set of hashes.

All six retained six definitions, six occurrences, two uses of the shared pin and five placed solids. The 30 returned solids had zero measured symmetric difference at the test tolerance. The maximum centre displacement was below 1.1 × 10⁻¹¹ mm. The native trial also checked the four newly inferred constraints and final positions before export. STEP contains the resulting assembly, with no inference settings or constraint history.

### Separate UR10e transfer

The [B1 review](usability/B1.html) covers an offline assembly with six editable hinges. The [AP242 export](usability/evidence/B1-step.json) and [NX AP214 return](usability/evidence/B1-nx.json) retained eight definitions, seven occurrences and 23 solids. The flange target was recovered. Labels and face partitions changed. OCCT measured a −0.01790% change in summed solid volume, with a larger local difference on Wrist 1. The separate NX mass-properties comparison yielded a different result. [The benchmark guide](guides/UR10E.md) explains the measurements and unresolved discrepancy. This trial does not establish mass-property equivalence, test a Cylindrical joint or exercise a physical robot.

The STEP reader reported zero repairs. During conversion to a native project, one straight edge on a planar face needed a tolerance adjustment. The [storage check](../src/exchange/native_storage.py) applies only to fresh STEP imports. It bounds the adjustment by four floating-point parameter steps and 10⁻⁹ mm, checks the remaining bytes, reruns validation and reports the change. Opening an existing native file never invokes this recovery.

## Other exchange paths

**Package Project** writes a manifest, native project and portable definition records into a new folder. **Insert Project Package** checks identity, revision and dependencies before accepting replacements. Native data preserves supported history and mates. Reusing a package remaps internal identities. Inserting a product omits standalone project views and study history.

IGES is available for unstructured parts with optional sewing. DXF reads and writes supported ASCII model curves. STL requires explicit units, and 3MF supports shared rigid component placements for its tested subset. Faceted imports remain marked as meshes. A checked mesh conversion is an explicit modeling step. These tools have [local subset tests](../tests/neutral_io), with no NX compatibility claim.

## Reference geometry in exchange

The product frames define placement. Moving the WCS changes the input frame. It must leave exported products in place. A displaced WCS and rotated subassembly are useful checks for a double transform.

| Input | Native authoring | STEP result |
| --- | --- | --- |
| Datum CSYS and points along curves | Retain construction features, their references, direction, distance or parameter and applicable expressions. | Export the resulting part or occurrence geometry in its defined frame. Construction references stay in FCStd. |
| [Sketch](usability/SKETCH-INTERACTION.md) and [curve picks](usability/CURVE-INTERACTION.md) | Retain accepted dimensions, relations, supported spline end conditions and ordered Composite Curve sources with their directions. A selection menu or an unfinished edit is temporary. | The optional outlines and curves setting transfers eligible geometry. Sketch equations, selection rules and parent references stay in FCStd. |
| [History and suppression](usability/NAVIGATOR-INTERACTION.md) | Retain the feature tree and suppression choices. | Only evaluated geometry in scope transfers. An active hidden component is included unless visible-only export excludes it. |
| [Cylindrical joint](usability/CYLINDRICAL-JOINT.md) | Store the two axis references, optional centers and independent travel and angular drives and limits. An absent drive leaves its coordinate free within any limits. | Transfer the solved placement. Reopening STEP cannot reconstruct drives, limits or permitted motion. |
| See-Thru, selection highlighting and the sketch grid | These display aids leave saved object opacity and geometry intact. | Visible-only export checks actual body visibility for each occurrence. Dimming and temporary previews do not change that choice. |

## Native lifecycle

The [native reader and writer](../src/core/model.py) use `GPT_NX/Design/1` for a nonempty design graph and `GPT_NX/M0/2` for the datum-only format. The reader accepts `GPT_NX/M0/1` with defaults for added settings. Opening leaves the source file untouched. Save As to another name to retain the original. Older readers may reject newer features such as Cylindrical even when the schema name is unchanged. See [datum settings and migration](guides/DATUM-SETTINGS.md).

Save writes a temporary sibling copy, reads it back to check metadata and nodes, flushes the file and replaces the destination. Open rebuilds the verified model with fresh undo history. The following lifecycle and STEP criteria describe the broader release target. Check the recorded evidence before relying on any individual recovery or interoperability path.

1. Open into a staging document. Validate schema, units, identities, references and paths before replacing an active session. Never execute project-supplied scripts automatically.
2. Preserve original geometry for imported objects and local feature history for subsequent edits. Retain shared part definitions, opposite-hand links and constraint definitions. Validate after a restart in a fresh process. Undo history need not persist across restarts.
3. Save to a sibling temporary file, close, reopen for validation and replace the destination atomically where supported. Keep the prior file intact on failure. Report a locked destination or insufficient space. Provide recovery snapshots distinct from intentional saves.
4. Begin with embedded definitions. For external links, store portable relative paths and stable IDs. Treat missing or mismatched sources as unresolved. Offer locate, relink or suitable cached read-only review. Never bind by filename alone. A self-contained copy must close over all dependencies or explain what is missing.

## STEP import

- Read the declared units, schema and product structure into staging. Report absent or conflicting units and require a choice before committing ambiguous scale. Preserve local coordinate frames and apply each placement exactly once.
- Map source product identities to definitions and uses to occurrences. Distinguish separate coincident products from repeated uses. A compound of solids alone cannot establish an assembly hierarchy.
- Preserve provided names and supported colors. Report synthesized names, overrides, missing metadata and unsupported constructs. Preserve supported open sheets as sheets.
- Check shape validity, free boundaries and transfer messages. Preview repairs and record tolerance changes and affected items. If data is dropped or structure is uncertain, offer explicit partial import or cancel. Never silently repair beyond the stated tolerance.
- Imported STEP bodies are editable base geometry. Permit local features, direct edits and new assembly constraints. Original NX history, expression graphs and driving mates are outside this exchange profile.

## STEP export

- Offer displayed assembly, work part or selection. Preview the structure and units, including only requested items. Default to active unsuppressed product geometry, including hidden components. Exclude construction objects and previews. Provide an explicit option for visible-only export. Explain each exclusion.
- Emit each shared definition once with occurrence placements relative to the parent. Keep opposite-hand parts distinct. Preserve product names, colors where supported, and separate solid and sheet objects. Never fuse or flatten without an explicit alternate export selection.
- The [adapter](../src/exchange/step.py) uses FreeCAD’s structured `Import.export` path and checks the resulting product tree. A compound alone cannot establish that placements and shared definitions survived. See [OCCT XDE](https://occt3d.com/dev/doc/overview/html/occt_user_guides__xde.html) and the [STEP translator](https://occt3d.com/dev/doc/overview/html/occt_user_guides__step.html) for the underlying exchange concepts.
- Validate output by reopening before replacing the destination. Compare the model against the requested scope. A missing solid, flattened hierarchy, changed handedness, wrong dimensions or unexplained pose mismatch blocks success. A metadata loss requires a visible report.
- Report schema, exporter version, unit conversion, definition and occurrence counts, solids and sheets, bounding boxes, failed entities, repairs, warnings and known losses. Allow saving the report alongside the file without embedding private source paths or usernames.

## Interoperability evidence

| Direction | Input | Proof |
| --- | --- | --- |
| Application to application | Native save, then independent process reload | Edit a dimension and solve the existing mates. Check shared identity. |
| Application to application | STEP output reopened in a fresh process | Check the [fixture](fixtures/guide-fixture.json), including opposite hands and repeated definitions. |
| Application to independent CAD system | Application STEP | Inspect the product tree, measure known sizes and centers, confirm orientation, then export again and compare. |
| Independent CAD system to application | Separately authored STEP in mm and inches | Check imported solids and sheets, base-body edits, nesting, units and loss report. |

Use the installed NX 2406 as the preferred independent system during ordinary licensed use when available. Otherwise record the independent CAD system actually used and keep the NX-specific result pending. Two frontends using the same translator are useful regression checks but do not establish independent compatibility. Record exact translator versions, schema, options and read/write diagnostics. Do not promise AP242 PMI, semantic tolerances, drawings or original mate recovery.

## Machined assemblies

Three [hole-series trials](evidence/nx2406-series.json) sent a stack with two counterbores, two intermediate clearances and two blind pilot holes to NX 2406.1700. AP242 mm, AP214 inches and AP203 mm returned as AP214 in the same units. NX produced three items in one part from the original single multi-solid output. Each placed solid matched the independent box-and-cylinder construction. Symbolic thread detail stayed in the native model.

Three [linear stage trials](evidence/nx2406-stage.json) used AP242 inches, AP214 mm and AP203 mm with the [editable assembly](guides/LINEAR-STAGE.md) at 4.25 turns. Each return had six product definitions, seven component occurrences and eight solids. The rail and support pairs retained shared definitions. The maximum origin difference was less than 0.000001 mm. Both Boolean differences measured zero volume for all 24 returned solids at a 0.00001 mm fuzzy tolerance. NX can change instance labels and colors.

To regenerate the trials, choose fresh local folders and use a normally licensed independent NX session. These optional trials do not run during normal builds.

```powershell
.\run.cmd check-machine .runtime\trial-series --prepare
.\run.cmd check-machine .runtime\trial-stage --prepare --stage
```

Import each generated Guide.step in NX as a new part, retaining the assembly structure. Fully load all components and save the root part and its children in that case's own folder. Export the displayed assembly or part as Returned.step in AP214 in the same units. Keep the original STEP and NX root and child files. The checker requires one native file for the stack and six for the stage. Keep the local inputs outside source control. The following commands regenerate only the two measurement reports.

```powershell
.\run.cmd check-machine .runtime\trial-series
.\run.cmd check-machine .runtime\trial-stage --stage
```

The checks use schema, units, occurrence membership, origin, rotated basis, shared definition identity, counted solids, volume, centroid and geometric difference where applicable. The stack check also uses closed-form volumes. Thresholds are in [machine_trials.py](../verification/machine_trials.py). The comparison is independent of STEP item order and vendor-assigned names.


## Mixed object copies

[Indexed Plates](guides/MOVE-OBJECT.md) sends three drilled plates and three sheets in a single part. With model curves enabled it also sends three arcs. In [six NX 2406.1700 trials](evidence/nx2406-moves.json), AP242 mm, AP214 inches and AP203 mm each traveled both ways with each curve setting. The return format was AP214 in the original units. Each copy advances 90 mm and rotates 35° about X.

The source has one combined copy feature plus three original items, or two originals if paths are excluded. NX returned nine or six separate geometric items in one product. All 18 returned solids gave zero measured symmetric difference at 0.00001 mm Boolean tolerance. Maximum sheet corner and arc endpoint error was below 0.000001 mm. The comparison checks expected positions, areas and arc lengths as well. Names, feature identity and history do not survive this route reliably.

Use `.\run.cmd check-machine .runtime\trial-moves --prepare --moves` to populate a fresh directory. Repeat the independent [machined assembly procedure](#machined-assemblies) in each of the six folders. In NX keep sheets and enable curve exchange so the two scopes are distinguishable. Each case needs the original Guide.step, a single saved NX part and Returned.step. Use `.\run.cmd check-machine .runtime\trial-moves --moves` to measure the returns. The [shipped AP242 file](../examples/IndexSet.step) matches the recorded input digest for the first case.

## Extracted sheets

[Three independent sheet returns](evidence/nx2406-extract.json) cover AP242 in mm, AP214 in inches and AP203 in mm. [Extract Geometry](guides/EXTRACTION.md) produced four side walls, a planar polynomial cubic face with a 6 mm hole and three faces meeting across an R2 fillet. Each assembly-free file opened in one native NX 2406 part. All eight faces per file returned as sheets. The maximum measured area difference per returned face was below 0.000001 mm².

Use `.\run.cmd check-machine .runtime\sheet-trial --extract --prepare`. For each directory import **Guide.step** into a new NX part with surfaces enabled. Export the fully loaded part to **Returned.step** in AP214 with matching units, retaining the native part. Run `.\run.cmd check-machine .runtime\sheet-trial --extract`. The [measurement code](../verification/extract_trials.py) checks each centre, area, loop count, hole circumference and cylinder radius.

The first cap export missed the area tolerance when the reader reconstructed the circle on a spline. The writer now includes explicit parameter curves on spline surfaces with interior loops. All three NX returns represented the circle exactly in 3D and omitted its parameter curve. On read, the two raw geometry paths must first agree. For an isolated sheet on a rectangular, affine spline support the importer can re-trim that surface using the original 3D wires. The checks include surface control points, area, centroid, loop correspondence, perimeter and sampled edge distances. A recovery appears in the import warnings and the external measurement report. This repair does not apply to solid faces or general curved spline surfaces.

