# Evidence and dependency register

The initial inventory dates from 23 December 2026. The [technology summary](TECHNOLOGY.md) and [verification record](VALIDATION.md) describe the U21 holiday build. These references guide comparisons. Each measured result has its own scope.

## Current interaction references

The [Siemens source key](NX-SOURCES.md) maps Part Navigator and section behavior to individual NX 2406 topics. The [input review](usability/SELECTION-REVIEW.html) carries the actual Ascend NX labels from startup and alternate command modes. U21 adds a focused [comparison of eleven command entries](usability/evidence/U21-options.json) to the historical topic map. The navigator, input and geometry checks have their own later evidence.

Use the [U21 comparison](usability/U21-COMMANDS.html) to trace a command to its Siemens help or related article, the recorded controls and an outstanding question. The [historical source map](usability/evidence/U8-links.json) associates 639 entries with 500 distinct online pages. [NX-SOURCES](NX-SOURCES.md) distinguishes official help, the installed public NXOpen interface and operator observation.

The [click audit](usability/NX-CLICK-AUDIT.md) and [navigator comparison](usability/NAVIGATOR-INTERACTION.md) cover left-click, context menus, selection filters, display and the three modeling and assembly navigators. Use [sketch](usability/SKETCH-INTERACTION.md), [curve](usability/CURVE-INTERACTION.md) and [assembly](usability/ASSEMBLY-OPTIONS.md) notes for command-specific limits. A matching API entry does not establish a dialog’s appearance. No live NX operator comparison is claimed for U5–U8.

## Reference machine

- Windows 11 Pro x64, AMD Ryzen Threadripper 3960X, 24 cores and 48 logical processors, approximately 128 GB RAM, NVIDIA GeForce RTX 3090.
- Installed program record and executable metadata identify Siemens NX 2406.1700. Other version directories are not proof of usable installations. During the initial inventory no NX session was started and no entitlement, license configuration, customer model or preference was inspected. Later, [independent STEP measurements](VALIDATION.md#independent-step-checks) used synthetic parts with NX 2406.1700.
- Git 2.40.1, CMake 3.26.4, Python 3.10.6 and Visual Studio Community 2022 with x64 C++ tools were detected. These are inventory results. Toolchain and redistribution compatibility must be checked against the chosen build.
- No system FreeCAD installation was found during intake. The selected [portable runtime](../runtime/README.md) supplies Python 3.13.18 independently of the machine inventory.
- The workspace had no existing files, source history or build definition at intake.

## Scope cross-check

See the [Siemens reference key and inventory method](NX-SOURCES.md) for the four NX 2406 ribbon definitions reviewed, omitted areas and documentation links. Reading local interface metadata reveals candidate operations. It cannot establish availability in a particular role or exact runtime behavior.

## Workflow evidence

| Source | Design relevance |
| --- | --- |
| [Siemens, June 2024 core design](https://blogs.sw.siemens.com/designcenter/whats-new-in-nx-june-2024-core-design/) and [Sketch Navigator](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/) | Plane and face selection, sketch status, relations and parameter inspection in the target generation. |
| [Siemens, modeling a part](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-modeling-a-part-for-the-first-time/) | Sketch through feature creation and reuse by pattern and mirror. |
| [Siemens, creating a sketch](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-creating-sketch/) and [NX Extrude dialog reference](https://nx.xcelerator.us/docs/feature-design/extrude-dialog-box) | A standalone sketch can drive an extrusion. Extrude also accepts an internal Sketch Section and offers solid and sheet output. The dialog reference covers the 2212 series. Verify local 2406 details during F1. |
| [Siemens, freeform modeling](https://blogs.sw.siemens.com/designcenter/freeform-modeling-walk-through/) | Swept and through-curves construction followed by sewing. |
| [Siemens, building an assembly](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/) | Component placement, alignment, remaining motion, positional status and move with copy. |
| [Siemens, NX exchange](https://blogs.sw.siemens.com/designcenter/data-exchange-with-nx/) and [Parasolid exchange](https://blogs.sw.siemens.com/plm-components/parasolid-data-exchange/) | Background on STEP interchange and the published XT format. Verify actual translator availability and results on the installed reference version. |

Some examples are from releases other than 2406. Use those examples for task intent. Record exact button behavior, key bindings, orientation defaults and actual timings from a separate, normal reference run.

## Candidate technology

These are the original options and background sources. The [implemented stack](TECHNOLOGY.md) distinguishes selected libraries, project code and optional comparison software. Use the [current handover](../HANDOVER.md) for release blockers.

| Source | What it supports and what must be proved |
| --- | --- |
| [FreeCAD architecture](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/About_FreeCAD.md) and [custom workbenches](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Workbench_creation.md) | A modular parametric CAD host is a credible starting point. F1 must prove the one-workspace interaction. |
| [Part](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Part_Workbench.md), [Surface](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Surface_Workbench.md) and [Assembly](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Assembly_Workbench.md) | Existing operations and joint solver. Verify parametric edit behavior, motion, conflicting constraints and access from custom commands. |
| [FCStd file structure](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/File_Format_FCStd.md) and [import/export settings](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/Import_Export_Preferences.md) | Native object persistence and configurable STEP handling. Establish exact options with numerical fixture checks. |
| [Open CASCADE Technology](https://occt3d.com/open-cascade-technology/) and [XDE](https://occt3d.com/dev/doc/overview/html/occt_user_guides__xde.html) | Exact geometric modeling and product structure with names, instances and colors. Check the version actually embedded in the runtime. |
| [OCCT STEP translator](https://occt3d.com/dev/doc/overview/html/occt_user_guides__step.html) and [Parasolid importer](https://occt3d.com/components/parasolid-import/) | STEP capabilities vary by schema and configuration. The separate commercial XT reader is excluded from the required stack. |

## Distribution checks

No paid CAD seat or license service may be needed to run this product. Open-source components still carry terms. This plan chooses neither a public project license nor a proprietary distribution model.

Before packaging, record exact dependency name, release tag, source URL, checksum, license and exception files, modifications, linking method, required notices, source delivery route and inclusion decision. Inventory transitive dependencies and optional plugins as well. Check the selected build against the [FreeCAD license summary](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/License.md), [FreeCAD source license](https://github.com/FreeCAD/FreeCAD/blob/main/src/Doc/LICENSE.html), [OCCT terms](https://occt3d.com/open-cascade-technology/) and [Qt open-source obligations](https://www.qt.io/development/open-source-lgpl-obligations). Review the actual packages before distribution.

The [M0 runtime record](../runtime/README.md) identifies the checked build. Keep changes pinned to a verified archive and rerun the datum suite after any upgrade. Exclude NX files, proprietary libraries, artwork, help text and license components.
