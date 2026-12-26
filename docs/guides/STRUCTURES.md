# X014 · Frames and welds

Use **Frame Member**, **Trim Member**, **Fillet Weld**, **Spot Weld** and **Cut List** in Modeling, Assembly or command search. The task heading identifies the Work Part and lists shared uses. Edit a feature in the Part Navigator to change its inputs. The preview leaves the project untouched until confirmation. Cancel discards tentative edits, including links picked from other components.

## Make a mitered frame

1. Start **Frame Member**. Select one straight edge, choose a connected sketch or curve as the path, or enter the following XYZ rows in a millimetre part. **Append XY point** adds a location on the reference CSYS plane.
   ```text
   0, 0, 0
   120, 0, 0
   120, 100, 0
   0, 100, 0
   ```
2. Select **Closed**, **Box tube**, width 24, height 32 and wall 2. Keep the path at the section center and the miter gap at zero. Enter a mark and optional stock grade. Each segment becomes a distinct solid in one editable feature.
3. Confirm and open **Cut List**. The long points give two 144 mm cuts and two 124 mm cuts, or 536 mm total before kerf. The nominal centerline length is 440 mm. The combined solid volume is 91,520 mm³.
4. Select a row to edit the stock feature across all its segments. Edit multiple Work Part features and choose **Save edits** for one undo step. **Copy cut list** copies tab-separated values for the current valid preview. Close discards uncommitted changes.

Lengths use the part units. Dimensions accept explicit units and expressions. Bare angles are degrees. Profiles have sharp corners and user-specified envelope dimensions.

| Section | Dimensions in list order |
| --- | --- |
| Box tube | Width, height, wall |
| Round tube | Outside diameter, wall |
| Angle | Width, height, equal wall |
| I beam, Channel, T bar | Width, height, web, flange thickness |
| Flat bar | Width, height |
| Round bar | Diameter |

The path tangent is local Z. **Section up** projects the selected CSYS axis onto the section to set local Y. Auto uses Z and falls back to Y for vertical segments. Roll rotates around the tangent. **Path at** locates the path at the center, a corner or a side midpoint of the envelope. Shifts act along the rolled width and height directions.

Internal cuts bisect the change of direction. A miter gap is measured perpendicular to the cut faces. Positive start and end trims shorten the open ends. Negative values extend them. Bevel is a signed tilt from square, with azimuth measured from the width axis toward the height axis. Use fewer than 85 degrees of tilt. Path reversal swaps the open ends.

Use **Trim Member** on a single solid. Plane and Face keep the half-space along the selected support normal. Reverse the retained side with **Keep opposite side**. Offset moves the cut into the retained side. Cope subtracts another solid's actual shape, optionally enlarged by a clearance. The trimmed result must remain a single solid. For different end treatments on individual rails, create separate member features.

**Cut List** counts installed occurrences under the displayed part, including hidden members. Suppressed features and construction objects are excluded. Repeated uses share a quantity per path segment. The span comes from the final extrema along the stock axis after Trim Member. The ends column describes the original stock bevel magnitudes and subsequent treatment types. Spot-welded members retain their pre-weld stock sizes. A row from another definition requires that component as Work Part for editing. The schedule follows Frame Member, Trim Member and Spot Weld history. Generic operations that replace a member with another type of output can remove it from the schedule. Kerf, allowances and cutting optimization are outside this calculation.

## Connect solids

**Fillet Weld** uses an edge on a wall and a planar face on a different support. Try a 100 × 60 × 4 mm plate at the origin and an 80 × 4 × 28 mm web starting at (10, 28, 4). Pick the lower front 80 mm edge of the web and the top of the plate. Legs of 4 and 3 mm give 480 mm³ of added volume. The two parent solids remain in the model. A complete circular edge on an exterior cylindrical wall produces a revolved bead.

Set end gaps along the seam. For intermittent welding, pitch is the distance between consecutive starts. A count of zero fits whole segments into the available length. A positive count requests that many segments. Reverse changes which end starts the sequence. Each bead must have full contact along both legs. Intersecting supports, missing contact over a hole and penetration of a selected support are refused.

**Spot Weld** requires two touching Work Part solids. Select opposing planar faces at the interface, using the face lists or Quick Pick when the faces are hidden. The origin is the reference CSYS origin projected onto the second face. The projected X axis sets the first coordinate, with a Y fallback for a normal X axis. Choose **Place first spot** to point into this plane or enter X and Y. Array rotation is about this first center, positive around the second face's outward normal. Orange rings show buried footprints during editing.

Set diameter, penetration into each solid, radial clearance and array pitches. Each cylindrical nugget replaces an equal volume in pockets cut from the two supports. The resulting feature holds both pocketed solids and the nuggets. It consumes both previous outputs. This avoids double counting material in measurements and STEP exchange. External context links, construction bodies and already-consumed inputs are refused for spot joints.

## Scope and evidence

- A path has 1–64 straight segments. A weld has up to 64 segments or spots. Curved frame rails, arbitrary curved seams and branched skeletons require other modeling methods. Automatic miters check separation and self-interference within the path. They do not certify full end-face contact on differently oriented sections. Check nearby unselected geometry separately.
- Picks preserve geometric supports or exact point witnesses. Ambiguous or missing references require reselection. External member edges and trim or fillet supports use hidden associative construction links to nominal occurrences in other definitions. A component motion that breaks a weld fails the edit. Removing or replacing a generated reference keeps any link still used elsewhere.
- Native projects retain the feature inputs. STEP carries geometry and assembly placement. Fillets have a triangular cross section, spot nuggets are cylindrical and grades are text labels. No standards database, strength analysis, process qualification or drawing output is included.
- Siemens describes sketch-based framing, stock profiles and automatic trims in its [Structure Designer walkthrough](https://blogs.sw.siemens.com/designcenter/designcenter-nx-structure-designer/). Its [joining overview](https://blogs.sw.siemens.com/designcenter/holding-it-all-together-welds-and-fasteners-in-nx/) discusses associative support geometry and solid weld representations. The local NX 2406 public NXOpen API reference also identifies separate legs, segment length and spacing on the fillet builder. These are workflow references. NX was neither launched nor used for validation.

Run the focused checks from the repository root.

```powershell
.\run.cmd test tests.structures.test_members tests.structures.test_welds tests.structures.test_window tests.integration.test_structure
```

The isolated run passed 19 framing and welding checks and 5 assembly regression checks with FreeCAD 26.3.0 build 20261203, OCCT 8.0.2, Python 3.13.18 and PySide 6.11.3. Synthetic fixtures cover exact areas and volumes, gaps, trim and cope, invalid supports, Qt viewport selection, assembly link cleanup, cut-list edits, undo, native reopen and STEP read-back. Independent NX interoperability was not run.

## Related work

Check member orientation against the [model curves](CURVE-INPUTS.md) and compare the resulting structure in [Project Revisions](REVISIONS.md). Keep a native copy for the editable member and weld definitions.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
