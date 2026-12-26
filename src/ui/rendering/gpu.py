"""Offscreen depth-buffered display using the VTK shipped in the desktop host."""

from math import atan, degrees
import numpy as np
from .lighting import DEFAULT, for_view
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
from vtkmodules.vtkCommonCore import vtkFloatArray, vtkPoints, vtkUnsignedCharArray
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkRenderingCore import (
    vtkActor,
    vtkLight,
    vtkPolyDataMapper,
    vtkRenderer,
    vtkRenderWindow,
)
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  Register the platform render window.
from ..viewport.see_thru import LAYERS, ORIGINAL, SHELL


def _actor(points, cells, normals=None):
    data = vtkPolyData()
    data.SetPoints(points)
    elements = vtkCellArray()
    elements.SetData(cells.shape[1], numpy_to_vtk(cells.astype(np.int64).ravel(), deep=True))
    mapper = vtkPolyDataMapper()
    mapper.SetInputData(data)
    mapper.SetScalarModeToUseCellData()
    mapper.SetColorModeToDirectScalars()
    actor = vtkActor()
    actor.SetMapper(mapper)
    material = actor.GetProperty()
    if normals is not None:
        data.SetPolys(elements)
        data.GetPointData().SetNormals(numpy_to_vtk(normals.astype("float32"), deep=True))
        material.SetInterpolationToPhong()
        material.SetAmbient(0.34)
        material.SetDiffuse(0.75)
        material.SetSpecular(0.23)
        material.SetSpecularPower(34)
    else:
        data.SetLines(elements)
        material.LightingOff()
        mapper.SetResolveCoincidentTopologyToPolygonOffset()
        mapper.SetRelativeCoincidentTopologyLineOffsetParameters(0, -4)
    return actor


class Renderer:
    def __init__(self):
        self.window = vtkRenderWindow()
        self.window.SetShowWindow(False)
        self.window.SetOffScreenRendering(1)
        self.window.SetAlphaBitPlanes(1)
        self.window.SetMultiSamples(0)
        if not self.window.SupportsOpenGL():
            self.window.Finalize()
            raise RuntimeError("OpenGL is unavailable")
        self.scene = vtkRenderer()
        self.window.AddRenderer(self.scene)
        self.scene.SetBackground(0, 0, 0)
        self.scene.SetBackgroundAlpha(0)
        self.scene.GetActiveCamera().ParallelProjectionOn()
        self.scene.SetSSAOKernelSize(48)
        self.scene.SSAOBlurOn()
        self.lights=[]
        for xyz,level in DEFAULT.sources():
            light = vtkLight()
            light.SetLightTypeToCameraLight()
            light.SetPosition(*xyz)
            light.SetIntensity(level)
            self.scene.AddLight(light)
            self.lights.append(light)
        self.buffer = vtkUnsignedCharArray()
        self.depth = vtkFloatArray()
        self.clear()

    def clear(self):
        self.scene.RemoveAllViewProps()
        self.actors = []
        self.spans = {}
        self.highlight = None
        self.shells = {}

    def close(self):
        self.clear()
        self.window.Finalize()

    def _build(self, items):
        bounds = np.vstack([item.mesh.bounds for item in items])
        self.center = (bounds.min(axis=0) + bounds.max(axis=0)) / 2
        self.extent = max(1.0, np.linalg.norm(np.ptp(bounds, axis=0)))
        layers = any(item.emphasis == LAYERS for item in items)
        self.scene.SetUseDepthPeeling(layers)
        self.scene.SetMaximumNumberOfPeels(8)
        self.scene.SetOcclusionRatio(0.0)
        # A shadow cast by a discarded, hidden facet would reveal it through
        # a shell. Resume ordinary ambient occlusion when the effect clears.
        self.scene.SetUseSSAO(not any(item.emphasis for item in items)
                              and any(item.mesh.kind == "solid" for item in items))
        self.scene.SetSSAORadius(0.04 * self.extent)
        self.scene.SetSSAOBias(0.0008 * self.extent)
        # Coalesce geometry with identical transparency and primitive style.
        # Keep exact per-item cell ranges for subshape highlighting.
        groups={}
        for item in items:
            shell = item.emphasis in (SHELL, ORIGINAL) and item.opacity > 0
            groups.setdefault((item.mesh.kind,item.opacity,shell),[]).append(item)
        for (kind,opacity,shell),batch in groups.items():
            points = vtkPoints()
            vertices=[]
            normals=[]
            triangles=[]
            segments=[]
            base=face_start=edge_start=0
            for item in batch:
                mesh=item.mesh
                vertices.append(mesh.points)
                normals.append(mesh.normals)
                triangles.append(mesh.triangles+base)
                segments.append(mesh.segments+base)
                base+=len(mesh.points)
                f_end=face_start+len(mesh.triangles)
                e_end=edge_start+len(mesh.segments)
                self.spans[item.uid]=(item,len(self.actors),slice(face_start,f_end),slice(edge_start,e_end))
                face_start,edge_start=f_end,e_end
            points.SetData(numpy_to_vtk(np.vstack(vertices)-self.center, deep=True))
            body = edge = None
            if face_start:
                body = _actor(points,np.vstack(triangles),np.vstack(normals))
                body.GetProperty().SetOpacity(opacity*(0.65 if kind=="sheet" else 1.0))
                self.scene.AddActor(body)
            if edge_start:
                edge = _actor(points,np.vstack(segments))
                edge.GetProperty().SetOpacity(opacity)
                self.scene.AddActor(edge)
            if shell:
                # An opaque draw is essential. ForceOpaque alone can leave
                # hardware blending active and leak the hidden back surface.
                for actor in (body, edge):
                    if actor:
                        material = actor.GetProperty()
                        self.shells[actor] = round(255 * material.GetOpacity())
                        material.SetOpacity(1.0)
            self.actors.append((body,edge,np.empty((face_start,3),dtype="uint8"),
                               np.empty((edge_start,3),dtype="uint8"),kind,len(batch)))

    def _pixels(self, w, h):
        self.window.Render()
        self.window.GetRGBACharPixelData(0, 0, w - 1, h - 1, 0, self.buffer)
        return vtk_to_numpy(self.buffer)

    def _depth(self, w, h):
        self.window.GetZbufferData(0, 0, w - 1, h - 1, self.depth)
        return vtk_to_numpy(self.depth).reshape(-1)

    def _opacity_mask(self, w, h, shells):
        """For mixed original opacities, draw a matching unlit depth-tested mask."""
        saved = []
        try:
            for actor, alpha in shells.items():
                mapper, material = actor.GetMapper(), actor.GetProperty()
                saved.append((mapper, material, material.GetColor(), material.GetLighting(),
                              material.GetAmbient(), material.GetDiffuse()))
                mapper.ScalarVisibilityOff()
                material.LightingOff()
                # The unlit VTK shader still scales by ambient + diffuse.
                material.SetAmbient(0.0)
                material.SetDiffuse(1.0)
                value = alpha / 255.0
                material.SetColor(value, value, value)
            return self._pixels(w, h)[:, 0]
        finally:
            for mapper, material, color, lit, ambient, diffuse in saved:
                mapper.ScalarVisibilityOn()
                material.SetLighting(lit)
                material.SetAmbient(ambient)
                material.SetDiffuse(diffuse)
                material.SetColor(*color)

    def _shell_image(self, w, h):
        """One closest dim fragment across all occurrences, clipped by the focus pass."""
        visible = [
            actor for body, edge, *_ in self.actors
            for actor in (body, edge) if actor and actor.GetVisibility()
        ]
        shells = {actor: alpha for actor, alpha in self.shells.items() if actor.GetVisibility()}
        main = None
        try:
            if len(visible) > len(shells):
                for actor in visible:
                    actor.SetVisibility(actor not in shells)
                base = self._pixels(w, h)
                main = QImage(base.data, w, h, 4 * w, QImage.Format.Format_RGBA8888_Premultiplied).copy()
                if not shells:
                    return main.flipped()
                depth = self._depth(w, h).copy()
                for actor in visible:
                    actor.SetVisibility(actor in shells)
            raw = self._pixels(w, h)
            if main is not None:
                # Test visibility before drawing any optional opacity mask.
                raw[self._depth(w, h) >= depth, 3] = 0
            alphas = set(shells.values())
            if len(alphas) == 1:
                np.minimum(raw[:, 3], alphas.pop(), out=raw[:, 3])
            elif alphas:
                raw = raw.copy()
                # The mask may include a shaded item's inactive edge cells.
                # Never let them create new visible pixels.
                np.minimum(raw[:, 3], self._opacity_mask(w, h, shells), out=raw[:, 3])
            surface = QImage(raw.data, w, h, 4 * w, QImage.Format.Format_RGBA8888)
            if main is None:
                return surface.flipped()
            painter = QPainter(main)
            try:
                painter.drawImage(0, 0, surface)
            finally:
                painter.end()
            return main.flipped()
        finally:
            for actor in visible:
                actor.SetVisibility(True)

    def render(self, view, items, pixels):
        if not self.actors:
            self._build(items)
        # Resolve narrow edges at higher resolution, bounding the extra readback cost.
        dpr = view.p.device().devicePixelRatioF()
        width_px = max(1, round(view.width() * dpr))
        height_px = max(1, round(view.height() * dpr))
        multiplier = min(2, max(1, (2_500_000 / (width_px * height_px)) ** 0.5))
        ratio = dpr * multiplier
        w, h = round(width_px * multiplier), round(height_px * multiplier)
        self.window.SetSize(w, h)
        style = getattr(view, "display_style", "Shaded with Edges")
        lighting = for_view(view)
        groups = getattr(view, "selection_marks", ())
        mark = view.selected, view.hover, ratio, style, groups, lighting
        if self.highlight != mark:
            tint,ambient,diffuse,specular,power=lighting.surface
            if not self.highlight or self.highlight[-1]!=lighting:
                for light,(xyz,level) in zip(self.lights,lighting.sources()):
                    light.SetPosition(*xyz)
                    light.SetIntensity(level)
                for body,*_ in self.actors:
                    if body:
                        material=body.GetProperty()
                        material.SetAmbient(ambient)
                        material.SetDiffuse(diffuse)
                        material.SetSpecular(specular)
                        material.SetSpecularPower(power)
            all_items=not self.highlight or self.highlight[2:]!=mark[2:]
            if all_items:
                affected=self.spans.keys()
            else:
                affected={key.partition(":")[0] for key in (*mark[:2],*self.highlight[:2]) if key}
            dirty=set()
            widths={}
            for uid in affected:
                if uid not in self.spans:
                    continue
                item,index,faces,edges=self.spans[uid]
                _,_,body_colors,line_colors,_,size=self.actors[index]
                fill,lines,width=item.style(view.selected,view.hover,tint,groups)
                body_colors[faces]=fill
                line_colors[edges]=lines
                if size==1:
                    widths[index]=width
                dirty.add(index)
            for index in dirty:
                body,edge,fill,lines,kind,_=self.actors[index]
                if body:
                    body.SetVisibility(style!="Wireframe")
                    body.GetMapper().GetInput().GetCellData().SetScalars(numpy_to_vtk(fill,deep=True))
                if edge:
                    colors = lines
                    if style in ("Shaded","Studio") and body:
                        # Each batched occurrence has its own segment range. Do
                        # not switch every part back to a wire overlay on hover.
                        visible = np.zeros(len(lines),dtype=np.uint8)
                        for item,slot,_,span in self.spans.values():
                            if slot==index:
                                mask = item.active_edges(view)
                                if mask is not None:
                                    visible[span] = mask*255
                        edge.SetVisibility(bool(visible.any()))
                        if visible.any():
                            colors = np.column_stack((lines,visible))
                            widths[index] = max(widths.get(index,0.),2.6)
                    else:
                        edge.SetVisibility(True)
                    edge.GetMapper().GetInput().GetCellData().SetScalars(numpy_to_vtk(colors,deep=True))
                    edge.GetProperty().SetLineWidth(widths.get(index,2.6 if kind=="curve" else 1.3)*ratio)
            self.highlight=mark
        # Rebase geometry around its bounds so distant occurrences retain precision.
        x, y, z = map(np.asarray, (view.camera.x, view.camera.y, view.camera.z))
        cam = self.scene.GetActiveCamera()
        eye = getattr(view, "eye_distance", None)
        if eye is None:
            pixel = view.project(tuple(self.center.tolist()))
            target = (
                x * (view.width() / 2 - pixel.x()) + y * (pixel.y() - view.height() / 2)
            ) / view.scale
            cam.ParallelProjectionOn()
            cam.SetWindowCenter(0, 0)
            cam.SetFocalPoint(*target)
            cam.SetPosition(*(target + 2 * self.extent * z))
            cam.SetParallelScale(view.height() / (2 * view.scale))
            cam.SetClippingRange(self.extent, 3 * self.extent)
        else:
            target = np.asarray(view.focus) - self.center
            cam.ParallelProjectionOff()
            cam.SetFocalPoint(*target)
            cam.SetPosition(*(target + eye * z))
            cam.SetViewAngle(degrees(2 * atan(view.height() / (2 * eye * view.scale))))
            cam.SetWindowCenter(-2 * view.pan.x() / view.width(), 2 * view.pan.y() / view.height())
            cam.SetClippingRange(eye * 0.1, eye * 2)
        cam.SetViewUp(*y)
        if self.shells:
            result = self._shell_image(w, h)
        else:
            raw = self._pixels(w, h)
            result = QImage(
                raw.data, w, h, 4 * w, QImage.Format.Format_RGBA8888_Premultiplied
            ).flipped()
        if multiplier > 1:
            result = result.scaled(
                width_px, height_px, mode=Qt.TransformationMode.SmoothTransformation
            )
        result.setDevicePixelRatio(dpr)
        return result
