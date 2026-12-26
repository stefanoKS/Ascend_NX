# Extract Geometry

Use **Modeling → Extract Geometry**, **Direct Edit → Extract Geometry** or **Ctrl+K** in the current design. A preselected face starts a face selection. An edge starts an edge selection. With a body selected, the initial choice copies the body. The result stays at its source position. Use [Move Object](MOVE-OBJECT.md) to position it separately.

**Workspace scope.** Start with one source body in the Work Part. A local associative feature follows its source when it rebuilds. Selecting an occurrence from a different part belongs to the [separate prototype](../../HANDOVER.md#cross-part-extraction). The older offline ZIP does not represent the expanded workspace checks.

## Make a four-sided sheet

1. Create a block 30 mm long, 20 mm wide and 10 mm high.
2. Select the block and find **Extract region** with **Ctrl+K**.
3. Set **Right** as the source face. Choose **Pick boundaries**, then select **Top** and **Bottom**. The two limits are excluded. You can also add each entry from the list with **+**.
4. Leave **Join adjacent faces** and **Associative** checked. Enable **Hide original body** to see the open ends. Check that the preview shows four faces and 1,000 mm².
5. Click **OK**. In the navigator, edit the original block length to 36 mm. The sheet area becomes 1,120 mm². Undo restores the initial dimensions and sheet.

![Bounded extraction with the top and bottom excluded](../evidence/extract-region.png)

## Choose the extent

| Extract | Selection and result |
| --- | --- |
| Body | Copy the exact body, including all its faces. |
| Faces | Pick individual faces on the same source. Use the list to remove a selection. |
| Adjacent faces | Include one ring of neighbours sharing an edge with the selected faces. |
| Tangent faces | Walk across smooth joins. **Angle tolerance** accepts a value or expression such as `Smooth = 0.1 deg`. The default is 0.5°. |
| Face chain | Select at least two faces in order. Every consecutive pair must share an edge. Use the arrows to reorder the chain. |
| Region | Start at one face. Grow across adjoining faces until reaching the selected boundaries. Every boundary must touch the resulting region. |
| All faces | Copy every face, including cavity walls. Even a closed shell remains a sheet. |
| Edges | Pick individual edges or use **Tangent**, **Connected** or **Feature**. Pick away from endpoints. Input coordinates are in the Work Part units. |

Clearing **Traverse interior edges** skips the rims of internal loops when finding neighbours. **Join adjacent faces** makes a shell for each connected set. Disconnected faces remain distinct. **Reverse face normals** changes the material side used by downstream sheet operations. **Delete holes in planar faces** fills closed inner loops on the extracted sheet. Exclude the adjoining inside walls first.

Select **Original** to retain the input surface representation. **B-spline** converts a supported selection if its boundaries and area survive validation. **Polynomial cubic** accepts a single planar face and produces a non-rational degree-three surface in both directions. Tangency is tested at five points per shared edge. Highly variable boundaries can require explicit face choices.

## Keep a link or a copy

With **Associative** enabled, the extracted feature depends on its source. Ambiguous selections stop the edit. Clear **Associative** during creation for an independent boundary representation. With **Hide original body**, the result replaces the original among current outputs. The source feature stays in the navigator. Undo restores the previous outputs in one operation. Save as FCStd to retain the construction history.

Old projects without an extraction method use the original face, edge or whole-body behavior. The editor preserves selections when reopened and clears the lists when a different source is chosen. Independent copies use the same native representation as other exact imported geometry.

## Evidence and scope

The last completed command index labels M077 Limited. The expanded controls and [three independent STEP returns](../EXCHANGE.md#extracted-sheets) came later. Two [focused runs](../VALIDATION.md) include overlapping checks. The full run on this version stopped before completion.

Run `.\run.cmd test tests.detailing.test_extraction tests.detailing.test_extraction_ui tests.exchange.test_trim_exchange`. The geometry and interaction checks include native reopen, a snapshot, signed normals, bounded and tangent selections, an invalid chain, reorder, linked edits, cancellation, undo and STEP readback. The [NX surface checks](../evidence/nx2406-extract.json) measure eight faces per transfer. See [the transfer procedure](../EXCHANGE.md#extracted-sheets).

The local NX 2406 public documentation for **ExtractFaceBuilder** informed the face, region and body choices, interior traversal, orientation, hole removal and associativity. The geometric rules above describe the implemented scope. Copying material definitions, feature groups and symbolic threads from another product is outside these extraction settings.
