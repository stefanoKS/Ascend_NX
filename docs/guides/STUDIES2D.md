# 2D Static Study and Material Layout

These are small, local plane-stress studies on one rectangular region. They support exploratory comparisons under a specified in-plane load. The results do not establish strength, safety, fatigue life, manufacturability or suitability for service. They are independent of assembly motion, collision checks and physical testing.

## Run a static case

1. Create a 100 × 10 × 1 mm block. Select the top face and open **2D Static Study**. The diagram uses the local X and Y directions shown in the view. A datum axis can define local X by projection onto the rectangle.
2. Set Young's modulus to 200000 MPa and Poisson's ratio to 0.3. Choose Left and Clamp for the support. Set Right for the loaded side, Fx to 0 N and Fy to −10 N. Use the interval 0 to 1 for a uniform traction across that edge.
3. Set 20 columns and two rows. Choose **Solve**. Small static meshes solve automatically. Green denotes the fixture and red arrows show the force direction. Check the total reaction and the force and moment residuals.
4. Choose **Compare ×2** to compare compliance with twice as many elements in each direction. Re-enter the refined counts to use the finer field. The magnified shape exaggerates displacement and reports its scale. With magnification off, hover a cell to inspect its number and value.
5. Accept the study to store the named setup in the work definition. Reopen the command to edit, rename, or remove a saved case. Area, depth and source references are checked again on regeneration. Model Check reports stale study inputs. The stored recipe carries inputs only. Opening a native file does not run a solver.

All result lengths and displacements use mm, including in inch documents. Loads are total components in N. Modulus and stresses use MPa. The solid depth is inferred from an unperforated rectangular prism. A single rectangular sheet requires an explicit thickness in model units or an expression with units. Select a different geometry if the rectangle has holes, blends, thickness changes or a nonrectangular boundary. Hidden contacts, fasteners, assembly constraints and other bodies contribute no stiffness.

| Fixture | Boundary conditions |
| --- | --- |
| Clamp | Fix both translations at every support node. |
| Guided | Fix normal motion on the support edge. Fix tangential motion at its first endpoint to eliminate drift. |
| Pin and roller | Fix the first endpoint in both directions. Restrain only the normal direction at the other endpoint. |

For vertical sides the first endpoint is the lower one. Horizontal sides start on the left. The loaded subinterval uses the same convention. Consistent nodal weights integrate linear edge shape functions over each overlap with that interval. This preserves both resultant force and moment.

## Numerical checks

The solver uses a regular grid of four-node bilinear quadrilaterals, full 2 × 2 Gauss integration, constant isotropic linear elasticity, small displacements and a plane-stress constitutive matrix. The mesh allows 2 to 256 rows or columns, at most 8192 elements and a cell aspect ratio up to 20. The solution is a sparse direct solve using the bundled SciPy runtime. The displacement field interpolates nodal motion at the cell center. The peak displacement is the largest nodal magnitude. Stresses and equivalent von Mises stress are evaluated at cell centers. Corner and restraint peaks may be mesh dependent. Center strain above 1% prompts review of the small-strain assumption.

The residual checks compare free-degree equilibrium, net force and net moment to the applied resultant and model span. External work F·u must agree with twice the strain energy. The test suite compares uniaxial displacement, lateral contraction and stress against the exact tension solution in two orientations. A partial-edge load test checks pin and roller reactions by statics.

The cantilever example above gives the following mean Y displacement along the loaded edge.

| Columns × rows | Displacement in mm |
| --- | ---: |
| 20 × 2 | −0.1790546 |
| 40 × 4 | −0.1950430 |
| 80 × 8 | −0.1995884 |
| 160 × 16 | −0.2007865 |

The last relative change is about 0.60%. The Euler–Bernoulli estimate is −0.2000 mm from FL³/(3EI) with I = th³/12. This comparison tests trends. The beam theory omits shear and the 2D clamp has different end effects. Coarse bilinear elements can be overly stiff in bending.

## Explore material distribution

1. Open **Material Layout** and use a saved static case or choose a new rectangle. A small example uses a 60 × 20 × 2 mm plate, 24 × 8 cells, E = 70000 MPa, ν = 0.3, a left clamp and a −20 N vertical load over the right edge.
2. Set material fraction to 0.50, filter radius to 1.6 cell spacings and iteration limit to 30. All cells on the fixture and under the load are preserved. Enable **Protect cells** and click inside the original grid to toggle further cells. Clear added marks before changing the mesh.
3. Choose **Run layout**. Inspect the density field, achieved fraction and reduction in compliance relative to the initial feasible distribution. The optimizer reports the best feasible iterate and whether the update tolerance was met. A stopped iteration is not proof of a global optimum.
4. Optionally request the separate reference solid. The cutoff selects retained whole cells. The program checks edge connectivity and rejects point contacts or disconnected pieces. It verifies exact outline area, the extruded solid and its volume. It repeats the displacement and equilibrium check using the retained cells at full stiffness with the rest removed. The binary fraction can differ substantially from the density target.
5. On acceptance the optional snapshot is an independent construction solid displaced by 1.25 panel heights along local Y. It is excluded from ordinary STEP and stays unchanged when the study is edited or removed. The original part remains intact. Undo reverses the accepted setup and snapshot together.

The layout is limited to 2400 cells and 80 updates. It minimizes single-case compliance over continuous densities using cubic SIMP interpolation, a stiffness floor of 10⁻⁶, a minimum variable density of 0.001, normalized distance filtering and a volume-constrained optimality-criteria update. The filter uses grid spacings, so nonsquare cells produce different physical filter lengths by axis. Preserved cells are fully dense and count toward the target. The iteration stops at a maximum density-variable change below 0.005 or at the requested limit. Gray cells represent interpolation. Their stiffness is not a measured material property.

In the example without extra marks the full-precision density mean was 0.5 within 10⁻⁸. Compliance fell from 3.1414 to 1.0742 N mm. A 0.35 cutoff retained 134 of 192 cells and yielded a checked 1675 mm³ solid. The binary compliance was approximately 0.5015 N mm. Its larger material fraction matters when interpreting this difference.

## Verification and scope

Run `.\run.cmd test tests.studies2d.test_static tests.studies2d.test_layout tests.studies2d.test_ui`. Cases cover independent analytic checks, mesh refinement, preserved cells, infeasible fractions, an invalid cutoff, native persistence, saved-case reuse, viewport picking, undo and cancellation. No commercial simulation solver or independent physical test was run.

Siemens describes [loads, constraints and field visualization](https://blogs.sw.siemens.com/designcenter/performance-predictor-nx-tips-tricks/) and [preserved regions in topology optimization](https://blogs.sw.siemens.com/designcenter/topology-optimization-nx-tips-tricks/). The numerical background includes the University of Alberta's [quadrilateral element notes](https://engcourses-uofa.ca/books/introduction-to-solid-mechanics/finite-element-analysis/two-dimensional-solid-elements/quadrilateral-elements/), [beam-theory limitations](https://eng.libretexts.org/Bookshelves/Mechanical_Engineering/Structural_Mechanics_%28Wierzbicki%29/03%3A_Development_of_Constitutive_Equations_of_Continuum%2C_Beams_and_Plates/3.05%3A_Inconsistencies_in_the_Elementary_Beam_Theory) and [DTU's density-filtering overview](https://www.topopt.mek.dtu.dk/da/apps-and-software/efficient-topology-optimization-in-matlab).

## Related work

Record the chosen region, load and constraints with the native project when comparing alternatives. The [command evidence](../COVERAGE.md) describes the limited test scope. The [STEP contract](../EXCHANGE.md) does not promise transfer of the study.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
