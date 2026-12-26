# NX source key and coverage boundaries

The product target is mechanical design in NX 2406.1700. The sources below inform command intent and test selection. The planned ribbon and pass criteria are independent design choices. Official tutorials span several releases. Check the installed version before treating exact prompts or key bindings as facts.

## Local command inventory

The installed release supplied 127 distinct entries for Modeling Home, 49 for Curve, 86 for Surface and 96 for Assemblies within the inspected files. Their sum is 358 references. Removing 29 repeat appearances across tabs leaves 329 distinct identifiers. Each has a corresponding planning row in [the register](FEATURES.md). **194** are assigned to the M0–M4 release plan, **115** to Extended and **20** to Review.

The review used read-only tab and command metadata under the NX 2406 installation's UGII menus. The four starting definitions were rbn_modeling_home, rbn_curves, rbn_modeling_surface and rbn_assemblies. Count distinct button identifiers in each tab, available linked group files and their directly referenced galleries. Deduplicate again across tabs. Record a primary backlog row for each distinct entry. Shared buttons, variants and duplicated commands may share an implementation. Local identifiers and vendor UI assets are not shipped with the plan.

The concrete-design group referenced by Modeling Home was unavailable in the scanned menu directory. Dynamically injected commands, custom roles, shortcut menus, licensed add-ons and the full menus for other applications are outside this count. The inventory did not require launching NX. Separate [STEP trials](VALIDATION.md#independent-step-checks) exercised file exchange. The observed totals describe this metadata sample only. Before a parity claim, compare against an agreed role in a normally licensed NX 2406 session. Log new, missing or renamed commands and decide the disposition of each. Never infer a successful implementation from a metadata match.

## Reading the counts

Of the 556 planning rows, 329 carry a local match and 227 cover other requirements. Neither number measures feature equivalence. Use the [verification record](VALIDATION.md) to interpret exercised cases, known limits and later results. The [documentation index](INDEX.md) links the current workbook and historical baseline.

## Published references

| Key | Siemens material | Use in the plan |
| --- | --- | --- |
| CS | [Coordinate systems in NX](https://community.sw.siemens.com/s/article/understanding-the-coordinate-systems-in-nx) | Absolute coordinates, work coordinates and associative datums. |
| EN | [NX design essentials](https://training.plm.automation.siemens.com/ilt/iltdescription.cfm?c=TR10051) | Training outline for construction geometry, modeling and inspection. |
| RF | [Reference features and sweeps](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=60) | Siemens-hosted NX 12 engineering guide for basic reference features, profiles and sweeps. |
| MD | [Design a part](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-modeling-a-part-for-the-first-time/) | Sketch, extrusion, holes and feature reuse. |
| SK | [June 2024 core design](https://blogs.sw.siemens.com/designcenter/whats-new-in-nx-june-2024-core-design/) | Sketch plane selection, orientation, origin and navigator. |
| SN | [Sketch Navigator](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-sketch-navigator/) | Curve, relation, external reference and issue inspection. |
| CV | [June 2024 advanced design](https://blogs.sw.siemens.com/designcenter/whats-new-nx-june-2024-advanced-design/) | Curve on surface, geodesic method and bridge continuity. |
| CO | [Curve on surface](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-curve-on-surface/) | Projected and geodesic paths, spline end conditions. |
| SW | [Freeform modeling walkthrough](https://blogs.sw.siemens.com/designcenter/freeform-modeling-walk-through/) | Swept surfaces, through curves and sewing. |
| VS | [Variational Sweep](https://community.sw.siemens.com/s/article/nx-11-variational-sweep) | Section variation, guide path and preview. |
| SF | [Through Curve Mesh](https://www.plm.automation.siemens.com/media/global/zh/NX12%20For%20Engineering%20Design_tcm60-79256.pdf#page=157) | Siemens-hosted NX 12 guide for mesh interpolation and extensions. |
| ID | [Industrial design using NX](https://training.plm.automation.siemens.com/ilt/iltdescription.cfm?pID=TR10060_______NX___9.0____B7) | Advanced curve construction, continuity, shape analysis and styling. |
| DM | [Synchronous modeling](https://blogs.sw.siemens.com/designcenter/designcenternx-synchronous-modeling/) | Direct editing and local geometry changes. |
| AS | [Build an assembly](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-building-an-assembly-for-the-first-time/) | Placement, component copies, alignment and residual motion. |
| AC | [Assembly constraints](https://blogs.sw.siemens.com/designcenter/designcenter-nx-tips-tricks-assembly-constraints/) | Constraint display, orientation and conflicts. |
| IP | [Interpart modeling](https://blogs.sw.siemens.com/designcenter/nx-tips-tricks-interpart-modeling-2/) | Product interfaces and associative geometry links. |
| MA | [Mass properties](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-mass-properties/) | Density, mass, volume and assembly balance. |
| XD | [Data exchange](https://blogs.sw.siemens.com/designcenter/data-exchange-with-nx/) | Neutral file formats and imported geometry. |
| SM | [Sheet metal bracket](https://blogs.sw.siemens.com/designcenter/nx-how-to-series-sheet-metal/) | Flanges, beads, reliefs and fitting a bracket. |
| PM | [PMI and annotation rules](https://blogs.sw.siemens.com/designcenter/nx-tips-and-tricks-pmi/) | 3D dimensions, datums, orientation and feature control frames. |
| DR | [Technical drawings](https://blogs.sw.siemens.com/designcenter/designcenter-nx-how-to-technical-drawings/) | Drawing setup, projected annotations and updated views. |
| FT | [Feature templates](https://blogs.sw.siemens.com/designcenter/designcenter-feature-templates/) | Capturing and reusing parameterized details. |
| MX | [NX design capabilities](https://media.plm.automation.siemens.com/nx/CAD_design-solutions/pdf/05/NXCAD01_05_en_mach_FS.pdf#page=4) | Broader product families, advanced shape design and styled sweeps. |
| RT | [Routed systems](https://plm.sw.siemens.com/ko-KR/nx/cad-online/mcad-software/routed-systems-wire-harness/) | Piping, harnesses and routing as specialist domains. |

Older manuals hosted by Siemens and Siemens Community articles provide historical context. Use the June 2024 materials as the closest release-specific evidence here. The current reference installation remains the comparison target. [Technology and dependency notes](REFERENCES.md) give the original selection criteria. The [runtime map](TECHNOLOGY.md) records what the program uses.
