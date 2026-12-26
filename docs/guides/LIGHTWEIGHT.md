# Lightweight assembly review

F020 evaluates display exchange and hierarchy. [Siemens lists JT as an NX lightweight exchange option](https://blogs.sw.siemens.com/designcenter/data-exchange-with-nx/). In the pinned offline runtime, importing the FreeCAD `Import` and `Part` modules and querying `FreeCAD.getImportType("jt")` and `FreeCAD.getExportType("jt")` returned empty lists. The bundled exchange libraries included TKDEGLTF and no identified JT translator. **JT import, export and JT interoperability were not tested or implemented.**

Use **Import GLB** and **Export GLB** for a self-contained [Khronos glTF 2.0 binary scene](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc). This is display geometry. Keep the native project for editable features and constraints and STEP for exact geometry exchange.

## Export

Choose the project, displayed assembly, Work Part or a selected branch. The chosen root supplies the local coordinate system. Its descendants retain their solved relative placements. **Visible bodies only** follows the current viewport's membership. Clear it to include hidden and unloaded geometry from the solved model. Suppressed occurrences, datums, sketches and wire curves are excluded. An exploded presentation leaves the exported assembly positions unchanged.

Enter chord deviation and angular limit for new tessellations. Choose **Review triangle counts** to see unique and placed triangles before saving. The writer tessellates isolated copies of exact solids and sheets. Existing facet references use their indexed triangles. An output check reads back the binary data and validates the hierarchy, placement frames and triangle count before publishing the selected file.

## Import

Choose one local GLB. Preview its roots and optional X, Y and Z offsets in the current Work Part, then choose **Insert**. Cancel discards the preview. The native project embeds construction meshes. Each mesh can show surfaces and be inspected without contributing an exact solid or entering exact STEP export. **Convert Mesh** is a separate, explicit modeling operation with its own checks.

The implementation maps CAD millimetres and Z up to glTF metres and Y up using (x, z, −y) ÷ 1000. It applies the same basis change to every child transform and inverts it on import. This also applies to inch projects. RGB colors are encoded as linear glTF base colors and returned to display RGB on import. Uniform opacity and different occurrence appearances are supported. Shared meshes reuse the same data. The writer adds an optional definition hint for repeated nested subassemblies. Import checks geometry, child identities and placements before sharing these definitions. Without a matching hint, assemblies remain separate and repeated leaf mesh indices still share geometry.

## Scope

* One static scene, a single embedded binary buffer, rigid right-handed matrices or quaternion rotations and translations, dense float32 positions and triangle primitives. Indexed and unindexed triangles, interleaved data and plain base colors are supported. Display normals are reconstructed from imported geometry. Native names are limited to 100 printable characters.
* No external files or URLs, textures, compression extensions, skins, animations, separate cameras, morph targets, nonuniform scales or mirrored transforms. External resource paths are rejected without following them. A non-rigid node requires its transform to be applied to the geometry before import.
* Up to 64 MiB per file, 8 MiB of JSON, 10,000 nodes, 55 levels, 500,000 distinct triangles for export and five million placed triangles. Native import additionally limits one primitive to 20,000 triangles and the embedded assembly to 50,000 distinct triangles. Large review exports can exceed native import limits. A collapsed triangle, inconsistent winding or changed topology during construction-mesh creation blocks import.

## Verification

The [pinned runtime](../../runtime/README.md) used FreeCAD 26.3.0 build 20261203, Python 3.13.18, OCCT 8.0.2, NumPy 2.5.3, VTK 9.7.0 and PySide6 6.11.3. No additional runtime was installed.

```powershell
.\run.cmd test tests.lightweight.test_binary tests.lightweight.test_panel tests.neutral_io.test_geometry tests.neutral_io.test_mesh tests.neutral_io.test_window tests.integration.test_guide tests.mirror_options.test_hands tests.revisions.test_revisions
.\run.cmd test tests.lightweight.test_binary tests.lightweight.test_panel
```

The combined run passed 47 checks. All eight dedicated checks also passed after tightening the accessor limits. VTK's independent GLB reader loaded four instances of one 12-triangle mesh and measured the rotated box bounds (0.029, 0.037), (0.007, 0.010), (−0.027, −0.015) m. A separately constructed interleaved triangle with quaternion rotation imported into an inch project at (2000, 1000, 3000) mm with area 250,000 mm². Tests cover colors, shared native reopen, curved Guide geometry, an open sheet, GUI scope, preview cancellation, undo and invalid inputs. The Khronos conformance validator and live NX were **not run**.

## Related work

When the recipient needs to remeasure exact surfaces, use the [STEP settings](../EXCHANGE.md#tested-step-settings). Keep a native copy to recover feature inputs and [assembly constraints](MATE-OPTIONS.md).

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
