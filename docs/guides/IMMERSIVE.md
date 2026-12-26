# Stereo Review

Open **View → Stereo Review** while a part or assembly is displayed. Review uses the current visible model geometry and occurrence placements in the existing viewport. The review camera, temporary visibility, selection and sections are independent of the authoring camera. Closing the panel returns to the previous model view. The command does not write geometry, change mates or add undo entries.

## Controls

| Action | Interaction |
| --- | --- |
| Orbit and pan | Left-drag to orbit around the review center. Shift-drag, right-drag or middle-drag to pan. The arrow keys orbit and Shift with the arrows pans when the canvas has focus. |
| Zoom and fit | Scroll over a point to zoom. Press F to fit visible geometry. Double-click a body to center and fit it. |
| Inspect a component | Single-click in either half or use the item list. Hide the selected item, isolate it, or restore the initial review set. Restore does not reveal items hidden before entering review. |
| Rotate continuously | Enable Turntable. The camera rotates about work Z at the signed rate in degrees per second. The playback timer stops on close. |
| Section | Current starts with the author's section. None shows the complete visible bodies. Choose an axis or Screen as the cutting normal. Position is a signed percentage of the scene radius from the review focus. Reverse changes the retained half. |
| Recall a position | The camera list offers standard orientations and the focus and angle of existing named model views. Session positions also store stereo settings, zoom, pan, visibility and section controls. Up to 32 names are available per session context. Saving the same name replaces its previous position. |

Review positions are temporary. A change of document, revision, work part, displayed root or visible item identifiers resets the list on the next review. The panel uses the model's current level of detail and any displayed assembly explosion. Its display meshes are disposable and never replace exact model data.

## Stereo geometry

Side by side uses parallel left and right camera axes with off-axis projections. Red / cyan combines the luminance of the first eye in red and the second eye in green and blue. Swap eyes reverses that order. Single eye shows the center camera.

R is the distance from the focus to the farthest scene bounding-box corner. Eye gap is the full horizontal baseline in percent of R. Distance is the camera distance in multiples of R. Zero depth sets a plane of equal eye coordinates, with a positive offset moving toward the viewer. A gap of zero yields matching eye images. Each half uses its own perspective for picking. Anaglyph selection uses the center ray. The design units displayed in the panel measure virtual scene separation. No physical screen-size or headset calibration is assumed.

## Hardware and evidence

The installed NX 2406 Immersive Explorer command metadata was inspected read-only. Siemens describes [desktop and headset review](https://blogs.sw.siemens.com/designcenter/nx-virtual-reality/). This implementation is local desktop review. It does not start an XR runtime, track a headset, drive stereo hardware, connect to a meeting or stream model data. The side-by-side pair can be inspected directly. Red/cyan depth viewing requires suitable glasses.

The development PC reported a 1920 × 1080 desktop and an NVIDIA GeForce RTX 3090. VTK reported OpenGL 4.5.0, NVIDIA driver 617.42 while rendering the offscreen stereo views. Windows listed an existing SteamXR runtime manifest. A connected headset was not verified. Physical headset output, glasses, eye tracking, display calibration and NX session interoperability were not tested.

Run `.\run.cmd test tests.immersive.test_stereo tests.immersive.test_review_ui`. The tests check analytic signed disparity, zero vertical disparity, zero baseline identity, red/cyan channel composition, eye swapping, an occurrence pick in the right eye, independent clipping, turntable and camera input, bookmarks and restoration of document state and authoring camera.

## Related work

Check [navigation controls](NAVIGATION.md) for the same scene. For lightweight review on another system, see [GLB exchange](LIGHTWEIGHT.md). The saved performance figures cover [ordinary viewport operations](../VALIDATION.md), without a stereo hardware qualification.

[All guides](../INDEX.md) · [Verification record](../VALIDATION.md)
