# Mold inserts and progressive strips

Open **Mold Core and Cavity** or **Progressive Strip Layout** on Modeling, or find them by searching for **mold design** or **strip layout**. Each creates a history feature in the current Work Part. A result containing several solids is a single feature with separate bodies. The commands calculate CAD geometry and geometric checks. They make no prediction of process capability or production readiness.

## Picking and editing

Select the source in the view or Part Navigator before opening the command. You can also use **Pick product** or **Pick blank** in the panel. **Pick face** uses an unambiguous planar support for orientation. Use the plane menu for a datum. A pick temporarily shows the input geometry, including during an edit. Press the pick button again to resume the preview.

The input remains editable in history. By default the new result replaces it in the visible output. Select **Keep original geometry visible and exportable** to retain it alongside the result. Overlapping bodies can then appear in an export. Keeping the product lets you make separate associative features for a core, cavity and parting surface. **Fit preview** adjusts the existing view.

Enter units, named expressions and formulas directly in the panel or the view. Try `Lift = 12 mm` for the mold opening. In the view, **Tab** visits the next visible entry, **Esc** restores the current field and **Enter** returns focus to the view after a valid edit. A second **Enter** accepts the feature. **F2** on a saved name opens its formula for all uses. Check the affected features and shared occurrences before committing. **Apply** commits one change and keeps the feature open for editing. **Cancel** discards changes since the last commit.

## Mold Core and Cavity · X012

1. Select one closed solid. The parting plane defines the stock axes. Its positive normal points toward the cavity. **Reverse core and cavity** flips the direction.
2. **Shrinkage %** uses a user-supplied linear percentage relative to the enlarged impression. Enter `2` for 2%. The scale is `1 / (1 − 2/100)`, about 1.020408. **Scale** instead accepts a direct uniform multiplier. Supported factors range from 0.1 to 10. **None** keeps the product size. Scaling uses the oriented bounding-box center or the selected reference point. Check **Compensated part** to inspect the result.
3. The split defaults to the midpoint between the compensated product's extrema along the plane normal. Clear **Use the product midpoint as split reference** to measure from the selected plane. The signed **Split offset** moves the split along the normal. It must cut through the product interior and avoid coincident ledges.
4. Set X and Y margins on each side and independent core and cavity backing distances beyond the product. **Parting lines** returns the closed boundaries. **Parting surface** returns the surrounding land and enclosed shutoff patches. **Shutoffs** returns the internal patches alone.
5. **Meet at split** leaves the opposing insert material in an opening in contact at the split. **Extend from core** or **Extend from cavity** gives that side the entire pin and moves the shutoff face to the opposite rim. For this option every enclosed opening must be a complete straight circular bore parallel to the pull and spanning the full product height.
6. Choose **Pair** for two solids. **Open by** translates the cavity in the saved model. Enter zero for the closed position. **Core** and **Cavity** individually use the closed position.

For a 40 × 30 × 10 mm rectangular product, zero shrinkage, a centered split and 10 mm margins and backing, each half has 39,000 mm³ of material. At closure the two volumes plus the impression must equal the stock volume. The kernel rejects detached insert islands and intersecting halves. With a positive opening it also checks the product against each insert displaced independently by that distance and reports overlap. This is a single-position check. It can miss obstructions during travel.

Siemens describes product scaling, draw direction, regions and parting in [Getting started with Mold Wizard](https://blogs.sw.siemens.com/designcenter/getting-started-with-mold-wizard-nx-tips-and-tricks/) and shutoffs and interference checks in its [mold design overview](https://www.siemens.com/en-us/products/nx-manufacturing/tooling-fixture-design/mold-design/). This implementation supports a planar split and one product. Freeform parting, slides, complete undercut analysis, cooling systems, material databases and mold-base assemblies remain outside its scope.

## Progressive Strip Layout · X013

Select a constant-section flat solid, a developed **Flat Pattern**, or a closed planar sketch or face with optional interior loops. Choose a feed plane parallel to the flat profile. Solids supply their own thickness. Enter **Gauge** for a sketch or face. The command checks that extruding a solid's base face reproduces its material. Use a developed flat pattern for bent stock.

1. The first blank starts at the source. Feed runs along the plane X axis. **Reverse feed** rotates the feed frame 180° about the normal. Set blank rotation, station count and rows. Optionally turn alternate rows by 180°.
2. Automatic pitch equals the rotated blank's X span plus **Minimum web**. A manual pitch may be larger. Enter `Feed = 24 mm` to create a shared pitch. The row gap equals the web. **Carrier width** adds a rail on each outer edge. Pilot holes can run on the near rail, far rail or both. The pilot diameter plus the web must fit within the rail and pitch.
3. The station table shows the operation and resulting strip state after each step. Select a row and choose **Pierce here** or **Blank here**, or enter station numbers. All internal loops are pierced together before exterior blanking. Pilots start at the first station. Other stations can be idle.
4. **Progressive strip** shows each position at its scheduled stage. **Skeleton** removes all blank outlines. **Blanks** gives the separate finished blanks. **Stock** shows the full rectangular strip. Net use equals the total finished blank area divided by the stock area for a full run.
5. **Die block**, **Punches** and **Strip and tools** use the scheduled positions. For internal holes and pilots the punch has nominal size and the die opening expands by the radial clearance. For exterior blanking the die has nominal size and the punch contracts. **Open each side** sets the gap on each side of the strip in the model. The clearance and stock defaults are editable example values.

Try a 20 × 10 × 2 mm blank with a through-hole. Set five stations, a 24 mm pitch, 5 mm side rails, pierce at 2 and blank at 4. The 120 × 20 × 2 mm strip has one full profile, two pierced profiles and two open positions. Resizing the upstream blank updates automatic pitch. An insufficient manual pitch triggers a diagnostic.

Siemens' [progressive die overview](https://www.siemens.com/en-us/products/nx-manufacturing/tooling-fixture-design/progressive-die-design/) describes associative blank development, station sequencing and material-use analysis. The local command uses rectangular spacing and straight through-profiles. Limits are 2–48 stations, 1–4 rows, 96 positions and 512 projected loops including pilots. It rejects conflicting cuts or disconnected carriers. It does not optimize nesting, simulate bending or press motion, evaluate force or springback, or generate machine instructions.

## Verification

~~~powershell
.\run.cmd test tests.tooling.test_mold tests.tooling.test_strip tests.tooling.test_window
~~~

The fixtures check section geometry, volumes, material sides, clearance, station progression, shared formulas, invalid edits, cancellation, undo, native reopen and STEP read-back. The local STEP checks compare separate solid counts and volumes. Keep the native project for editable history. Independent NX import remains unverified for these fixtures.

## Related work

Review setup direction with [datum and CSYS controls](DATUM-SETTINGS.md) before inspecting the solids. Use [Stock and Removal Review](STOCK.md) for a separate comparison of blank and finished material.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
