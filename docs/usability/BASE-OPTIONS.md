# Part commands and option checks

**Current behavior.** The [U21 part trials](evidence/U21-base.json) cover 190 opened panels, 82 immediate creations with undo, 189 saved edit checks and one independent copy. Thicken now waits for an explicit choice when the mixed part is ambiguous. The B0 figures below describe the earlier build.

[Design review](B0.html) · [Search all commands](BASE-COMMANDS.html) · [Five requested surface tools](BASE-COMMANDS.html#five) · [Search tests](CHECKS.html) · [Native trials](evidence/B0.json) · [NX 2406 return](evidence/B0-nx.json)

**B0 snapshot.** The [current comparison](COMMAND-REVIEW.html) covers 476 commands. Its initial fixture produces 83 immediate creations because Studio Spline now waits for user points. The B0 counts below describe the earlier build.

## Read the evidence

**472** is the number of distinct command IDs at B0. **459** have a route on the ribbon. File actions, examples, undo and other commands have additional ways in. The [older register](../COVERAGE.md) uses product requirements as its rows. A requirement can involve several commands and a single command can cover several requirements. Comparing these totals as percentages would be misleading.

| Question | Measured answer | Boundary |
| --- | --- | --- |
| Can I reach the command? | The audit found 472 named commands and opened 190 part editors in a real Qt window. | Catalog-only rows have no opening trial here. Look for separate checks for assembly, view, selection and file commands. |
| Can I create something? | 84 editors accepted the prepared starting input and reversed the result with one undo. | This input does not suit every tool. A tool that needs several picks can still have a successful reopen case. |
| Can I edit an existing result? | 149 passing source tests supplied 182 features. The benchmark's own fixture supplied seven more. Save, reopen, edit preview and Cancel were checked for all 189. | Isolate Geometry intentionally creates an independent copy. The native edit rule does not apply to that copy. |
| Which options are working? | The detailed sheets below connect controls with examples, errors and limits. Search the command index by field as well as by name. | The field list includes conditional controls and keys used by an editor. A registered key alone provides no evidence of behavior. |
| Does NX read the result? | The five surface outputs below were imported and returned by NX 2406.1700. | STEP transfers the final shape and placement. Independent import does not establish identical authoring tools, solvers, defaults or histories. |

The categories overlap. The [audit](../../verification/base_trials.py) constructs editable inputs from [specific synthetic tests](../../verification/base_sources.py). It checks the geometry of each edit preview against its own saved result and verifies that cancellation leaves the project intact. Native editing and initial creation exercise different paths. Run time was **161.052 seconds** for source `6d79615871d0`.

## Start a part

1. In **File → New**, choose a part template. On **Home → Construction**, try **Datum CSYS → Automatic**. Translate the origin and rotate its handles. Enter dimensions directly. Select an existing plane for an offset or a reference plus axis for an angled plane. Review the [datum controls](../guides/DATUM-SETTINGS.md).
2. Start **Home → Base → Extrude**. Enter an end distance, use **Sketch Section** and create the profile. **Finish Sketch** returns to Extrude with the end distance intact. A preselected sketch can start the same command. Changing tabs keeps the work in the same window.
3. For a partitioned sketch choose **Region Boundary Curves** and click inside the first cell. Select **Add or Remove Region** on the selection bar to toggle another cell. Use the region list to replace a particular interior point. A point on an edge, a duplicate witness or a lost region is rejected. Verify the highlighted area and preview before committing.
4. Use a dimension next to the model to enter a number, unit or named value. Example `Height = 1.2 cm` gives 12 mm. Edit an existing named parameter through Expressions. Open the feature from Part Navigator, rename or group it, and inspect the parents before changing an earlier feature.
5. Switch to **Surface** while the part stays displayed. The five requested tools are in **Base**. Keep a native FCStd project for revisions. Use **File → Export STEP** for the exchange copy.

## Five surface commands

| Tool and checked options | What to try | Boundary to review |
| --- | --- | --- |
| [Swept](SELECTION-OPTIONS.md) | Select ordered sections and up to three guides. Try attachment, direction, alignment, the spine, orientation by vector, normal, point or angle law, scaling, section rebuild, sheet output and Boolean placement. | Attached rails must produce an ordered correspondence. A missing or ambiguous spine intersection stops the preview. Sweep Along Guide has a separate section and guide workflow. |
| [Through Curves](WINDOWS-OPTIONS.md) | Reorder and reverse sections. Set the seam, alignment or point ends. Try ruled and fitted output, end support, continuity, flow, rebuild and Preserve Shape. | The developable check evaluates the given rulings. It does not find every possible alternative ruling. Spline samples do not recreate an imported curve's original control history. |
| [Through Curve Mesh](WINDOWS-OPTIONS.md) | Fill the primary and cross lists, check crossings and direction, then choose boundary constraints, U and V rebuild, patch type, emphasis, fit and spacing. | Crossings must be unambiguous. Support type, construction and degree restrict the available boundary conditions. A measured boundary result does not establish general high-order continuity. |
| [Law Extension](LAW-OPTIONS.md) | Select an edge or string, Faces or Vector, side and length and angle laws. Pick transition points and drag the station handles. Try a free end, linked ends and an independent reverse law. | The construction fits ruled patches. General concave corners, singular supports and self-crossing strings have restrictions. |
| [Thicken](ICONS-OPTIONS.md) | Pick sheets or faces, try adjacent, tangent or connected expansion, reverse either signed limit, switch to symmetric total, and add local pierce and thickness sets. Check the failure overlay before extending a gap. | Each local boundary must form a supported closed wire within one face. The gap checks and explicit repair cover limited cases. A highlighted edge does not guarantee that it can be repaired. |

The five screenshots in [B0](B0.html) show separate interactive examples. The table below records the actual synthetic shapes used for exchange. Geometry was read back by Ascend NX after an independent pass through Siemens NX. The [official NX 2406 reference](NX-REFERENCE.md) and the local public API descriptions establish what to compare. The individual verification cases establish what this build does.

## Independent surface exchange

The lead exported AP242 in millimetres with each result in its own component. A normally licensed NX 2406.1700 session imported the assembly without flattening. It created a root and five part files, read two solid bodies and three sheets, and returned the display assembly as AP214. All five origin and basis checks passed. NX changed product labels. The verifier pairs parts using their distinct positions and rejects duplicate placements.

| X position | Result | Body and face count | Source measurement |
| ---: | --- | --- | ---: |
| 0 mm | Swept | Sheet, 1 face | 508.911598 mm² |
| 80 mm | Through Curves | Solid, 4 faces | 932.005821 mm³ |
| 160 mm | Through Curve Mesh | Sheet, 4 faces | 1,308.650096 mm² |
| 240 mm | Law Extension | Sheet, 1 face | 80 mm² |
| 320 mm | Thicken | Solid, 6 faces | 160 mm³ |

The largest measured return differences were **1.09 × 10⁻⁷ mm²** in area, **2.74 × 10⁻⁷ mm³** in solid volume and **1.30 × 10⁻⁹ mm** between centers of mass, rounded upward. The reader warns that AP242 metadata needs review. No repair or failed entity was reported. The [comparison](../../verification/surface_exchange.py) requires the correct product graph, body type, face count, frame and dimensions. The [report](evidence/B0-nx.json) contains input and return hashes.

## Other base operations

| Area | Evidence and limits |
| --- | --- |
| Sketch | [Profile, trim, extend, corners, offsets and editing](WINDOWS-OPTIONS.md) |
| Extrude and Revolve | [Signed limits, closed cells, edge intent, taper, offsets, Boolean targets and native edit](EXTENT-OPTIONS.md) |
| Boolean | [Region tests](../../tests/modeling/test_boolean_regions.py) cover multiple tool bodies, disjoint targets, selected common or exclusive regions, retention of inputs, reverse-side material removal and edit recovery. Region witnesses must remain unique. |
| Hole and thread | [Steps, countersinks, chamfers, drilling, cylindrical and radial entry](HOLE-OPTIONS.md) |
| Edge Blend and Chamfer | [Rules, radii, setbacks, two distances and angle direction](SELECTION-OPTIONS.md) |
| Pattern | [Feature, geometry and body layouts, orientation and fill limits](PATTERN-OPTIONS.md) |
| Mirror | [Feature, geometry and body selection, handedness and inherited attributes](MIRROR-OPTIONS.md) |
| Shell and Draft | [Open faces, thickness sets, angles, supporting references and variable stations](WALL-OPTIONS.md) |
| STEP | [Exchange choices, progress, cancellation and safe replacement](STEP-WINDOWS.md) |

## Reproduce the checks

Use fresh output paths. The tests use the pinned offline runtime. The independent middle step is optional and requires your own licensed reference. No Siemens installation is needed for the application or the normal tests.

```powershell
.\run.cmd benchmark-base .runtime\base-check.json
.\run.cmd check-surfaces .runtime\five-tools --prepare
```

For an independent return, open `Guide.step` from that new folder in the reference system with assemblies, solids and surfaces enabled. Keep the five children, fully load the model and export the displayed assembly to `Returned.step` in the same folder as AP214 in mm. Run the following command once per new folder.

```powershell
.\run.cmd check-surfaces .runtime\five-tools
```

The checker saves `measurements.json` after successful verification. It cannot determine who produced a file from the geometry alone. Record the reference build and native-file count alongside those measurements. Keep the converted native files and logs private.
