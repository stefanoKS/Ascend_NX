"""Modeless image rendering from an immutable snapshot of the displayed assembly."""
from dataclasses import dataclass, replace
from pathlib import Path
from time import monotonic
from threading import Event

import numpy as np
from PySide6.QtCore import QEvent, QIODevice, QSaveFile, QSignalBlocker, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from ui.rendering.lighting import FINISHES
from core.product import NAME
from ui.style import icon


def _freeze(array):
    data = np.array(array,copy=True)
    data.setflags(write=False)
    return data


@dataclass(frozen=True)
class Snapshot:
    items: tuple
    camera: dict
    lighting: object
    size: tuple
    quality: str
    samples: int


def snapshot(w,width,quality,finish,samples):
    """No Qt, document, OCC handles or mutable scene arrays go to the worker."""
    v = w.view
    origin = v.project(v.focus)
    ratio = v.width()/max(1,v.height())
    height = round(width/ratio)
    if height>2160:
        width,height = round(2160*ratio),2160
    if min(width,height)<1 or width>3840 or not 1<=samples<=128:
        raise ValueError("Choose a valid image size and iteration count.")
    eye = v.eye_distance
    camera = dict(axes=(v.camera.x,v.camera.y,v.camera.z),focus=v.focus,span=v.height()/v.scale,
                  center=(origin.x()/v.width(),origin.y()/v.height()),eye=eye)
    items = []
    for entry in v.scene.render_geometry(v):
        if entry.uid not in w.scene_ids or not entry.mesh.triangles.size or entry.opacity<=0:
            continue
        mesh = entry.mesh
        row = w.scene_ids[entry.uid]
        color = tuple(row.get("filter_color",entry.color))
        points,normals,triangles = mesh.points,mesh.normals,mesh.triangles
        if v.clip:
            # The viewport keeps unused vertices to preserve face numbers for
            # picking. Keep only the clipped triangles in the detached render.
            used, index = np.unique(triangles.ravel(),return_inverse=True)
            points, normals = points[used],normals[used]
            triangles = index.reshape(-1,3)
        items.append(dict(points=_freeze(points),triangles=_freeze(triangles),
                          normals=_freeze(normals),color=color,opacity=float(entry.opacity)))
    if not items:
        raise ValueError("Show a solid or sheet to start rendering.")
    return Snapshot(tuple(items),camera,replace(v.lighting,finish=finish),(width,height),
                    quality,samples)


class Worker(QThread):
    frame = Signal(int, object, int, float)
    error = Signal(int, str)

    def __init__(self, owner, job, source):
        super().__init__(owner)
        self.job = job
        self.source = source
        self.stop = Event()
        self.paused = Event()

    def checkpoint(self):
        # Wake promptly on cancellation, including a restart while paused.
        while self.paused.is_set() and not self.stop.wait(.030):
            pass
        return self.stop.is_set()

    def run(self):
        try:
            from ui.rendering.ray import Scene
            info = self.source
            cancelled = self.checkpoint
            if cancelled():
                return
            start = monotonic()
            scene = Scene(info.items, info.camera, info.lighting, cancelled=cancelled)
            w,h = info.size
            if w*h >= 90000:
                factor = min(192/w, 144/h)
                preview = scene.render(max(1,round(w*factor)), max(1,round(h*factor)),
                                       sample=0, quality="Interactive", cancelled=cancelled)
                if cancelled() or preview is None:
                    return
                self.frame.emit(self.job,preview,0,monotonic()-start)
            image = None
            for i in range(info.samples):
                if cancelled():
                    return
                sample = scene.render(*info.size, sample=i, quality=info.quality, cancelled=cancelled)
                if cancelled() or sample is None:
                    return
                if sample.shape != (*info.size[::-1],3) or not np.isfinite(sample).all():
                    raise ValueError("The renderer returned an invalid frame.")
                if i:
                    image += (sample-image)/(i+1)
                else:
                    image = sample.copy()
                self.frame.emit(self.job, image.copy(), i+1, monotonic()-start)
        except InterruptedError:
            return
        except Exception as exc:
            if not self.stop.is_set():
                self.error.emit(self.job,str(exc) or type(exc).__name__)


class Picture(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(300,168)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding)
        self.setAccessibleName("Rendered image")
        self.image = QImage()
        self.title = QLabel(self)
        self.title.setStyleSheet("color:#eff8fd; background:rgba(17,38,52,199); padding:6px 10px;")
        self.title.move(10,10)

    def caption(self,text):
        self.title.setText(text)
        self.title.adjustSize()

    def paintEvent(self,event):
        p = QPainter(self)
        p.fillRect(self.rect(),"#263946")
        if not self.image.isNull():
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            size = self.image.size().scaled(self.size(),Qt.KeepAspectRatio)
            rect = self.rect()
            rect.setSize(size)
            rect.moveCenter(self.rect().center())
            p.drawImage(rect,self.image)
        p.end()


class RenderStudio(QWidget):
    """One live job per window. Restart only after superseded work has stopped."""
    def __init__(self,w):
        super().__init__(w, Qt.Window)
        self.w = w
        self.worker = None
        self.current = 0
        self.queued = False
        self.raw = None
        self.filtered = None
        self.complete_sample = False
        self.tick = QTimer(self)
        self.tick.setSingleShot(True)
        self.tick.timeout.connect(self.start_render)
        self.setWindowTitle("Ray Traced Studio   —   " + NAME)
        self.setWindowIcon(icon("render_studio"))
        self.setObjectName("studioWindow")
        self.setStyleSheet("""
            #studioWindow,#renderControls {background:#f4f7f8;}
            #studioWindow QLabel {color:#193849; font-size:12px;}
            #studioWindow QLabel#renderTitle {font-size:15px;font-weight:600;padding:5px 0;}
            #studioWindow QComboBox,#studioWindow QSpinBox {min-height:22px;background:white;
                border:1px solid #afc0cb;border-radius:1px;padding:1px 6px;}
            #studioWindow QProgressBar {min-height:5px;max-height:5px;background:#cedae1;border:0;}
            #studioWindow QProgressBar::chunk {background:#007d96;}
            #studioWindow QPushButton {font-size:12px; padding:5px;border-radius:2px;}
            #studioWindow QPushButton#renderSave:enabled {color:white;background:#006780;}
        """)
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        area=QHBoxLayout()
        area.setSpacing(0)
        self.picture=Picture()
        area.addWidget(self.picture,1)
        panel=QFrame()
        panel.setObjectName("renderControls")
        panel.setFixedWidth(270)
        area.addWidget(panel)
        controls=QVBoxLayout(panel)
        controls.setContentsMargins(12,9,12,9)
        controls.setSpacing(7)
        title=QLabel("Rendering Options")
        title.setObjectName("renderTitle")
        controls.addWidget(title)
        form=QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(6)
        self.mode=QComboBox()
        for entry in ("Interactive","Quality","Studio"):
            self.mode.addItem(entry,entry)
        self.widths=QComboBox()
        for px in (320,480,640,960,1280,1920):
            self.widths.addItem(f"{px} px",px)
        self.widths.setCurrentIndex(1)
        self.count=QSpinBox()
        self.count.setRange(1,128)
        self.count.setValue(4)
        self.finish=QComboBox()
        for entry in FINISHES:
            self.finish.addItem(entry,entry)
        self.finish.setCurrentText(w.view.lighting.finish)
        self.brightness=QSlider(Qt.Horizontal)
        self.brightness.setRange(-200,200)
        self.exposure=QLabel("0.00 EV")
        bar=QHBoxLayout()
        bar.addWidget(self.brightness,1)
        bar.addWidget(self.exposure)
        for text,field in (("Mode",self.mode),("Width",self.widths),
                           ("Iterations",self.count),("Finish",self.finish)):
            field.setAccessibleName(text)
            form.addRow(text,field)
        self.brightness.setAccessibleName("Brightness")
        form.addRow("Brightness",bar)
        controls.addLayout(form)
        self.follow=QCheckBox("Follow the active view")
        self.follow.setChecked(True)
        controls.addWidget(self.follow)
        self.denoiser=QCheckBox("Denoiser")
        self.denoiser.setToolTip("Smooth sample noise with a local edge-preserving CPU filter.")
        self.denoiser.toggled.connect(self.tone)
        controls.addWidget(self.denoiser)
        static=QHBoxLayout()
        self.capture=QPushButton("Start Static Image")
        self.capture.setToolTip("Render the current model and camera independently of later view changes.")
        self.erase=QPushButton("Erase")
        self.erase.setAccessibleName("Erase Static Image")
        self.erase.setToolTip("Erase Static Image")
        self.capture.clicked.connect(self.static)
        self.erase.clicked.connect(self.clear_static)
        static.addWidget(self.capture,1)
        static.addWidget(self.erase)
        controls.addLayout(static)
        self.source=QLabel()
        self.source.setWordWrap(True)
        controls.addWidget(self.source)
        note=QLabel("Use Material and Lighting in the main window to direct the lights. "
                    "A finish here changes only this image.")
        note.setWordWrap(True)
        controls.addWidget(note)
        controls.addStretch()
        self.message=QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.PlainText)
        controls.addWidget(self.message)
        actions=QHBoxLayout()
        self.render=QPushButton("Update")
        self.render.setToolTip("Start a new rendering from the current view.")
        self.pause=QPushButton("Pause")
        self.pause.setCheckable(True)
        self.pause.setEnabled(False)
        self.pause.toggled.connect(self.set_paused)
        self.stop=QPushButton("Stop")
        self.save=QPushButton("Save Image…")
        self.save.setObjectName("renderSave")
        self.save.setEnabled(False)
        actions.addWidget(self.render)
        actions.addWidget(self.pause)
        actions.addWidget(self.stop)
        controls.addLayout(actions)
        controls.addWidget(self.save)
        root.addLayout(area,1)
        self.progress=QProgressBar()
        self.progress.setTextVisible(False)
        root.addWidget(self.progress)
        self.resize(1120,660)
        self.render.clicked.connect(self.start_render)
        self.stop.clicked.connect(self.cancel)
        self.save.clicked.connect(self.save_image)
        self.brightness.valueChanged.connect(self.tone)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.widths.currentIndexChanged.connect(self.changed)
        self.finish.currentIndexChanged.connect(self.changed)
        self.count.valueChanged.connect(self.changed)
        self.follow.toggled.connect(self.from_view)
        w.view.changed.connect(self.from_view)
        w.view.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type()==QEvent.Resize:
            self.from_view()
        return False

    def show_studio(self):
        area = self.w.screen().availableGeometry()
        self.resize(self.size().boundedTo(area.size()*.93))
        self.show()
        self.raise_()
        self.activateWindow()
        self.start_render()

    def mode_changed(self,i):
        with QSignalBlocker(self.count):
            self.count.setValue((4,12,24)[i])
        self.changed()

    def from_view(self):
        if self.follow.isChecked() and self.isVisible():
            self.changed()

    def invalidate(self):
        self.tick.stop()
        self.queued = False
        self.current += 1
        if self.worker:
            self.worker.stop.set()
        self.pause.setEnabled(False)
        self.pause.setChecked(False)

    def set_paused(self, state):
        self.pause.setText("Resume" if state else "Pause")
        if not self.worker or self.worker.stop.is_set():
            return
        if state:
            self.worker.paused.set()
            self.message.setText("Paused. Resume to continue this image.")
        else:
            self.worker.paused.clear()
            self.message.setText("Refining the image…")

    def static(self):
        self.follow.setChecked(False)
        self.start_render()

    def clear_static(self):
        self.follow.setChecked(False)
        self.invalidate()
        self.raw=self.filtered=None
        self.complete_sample=False
        self.picture.image=QImage()
        self.picture.caption("")
        self.picture.update()
        self.save.setEnabled(False)
        self.stop.setEnabled(False)
        self.progress.setValue(0)
        self.message.setText("Image cleared. Choose Update to render again.")

    def changed(self):
        self.invalidate()
        self.message.setText("Updating from the active view…")
        self.stop.setEnabled(True)
        self.save.setEnabled(False)
        self.complete_sample = False
        self.tick.start(320)

    def start_render(self):
        self.invalidate()
        if not self.isVisible():
            return
        self.save.setEnabled(False)
        self.complete_sample = False
        self.stop.setEnabled(True)
        if self.worker:
            self.queued = True
            return
        self.raw = self.filtered = None
        self.picture.image=QImage()
        self.picture.update()
        self.source.clear()
        self.picture.caption("Preparing image")
        self.message.setText("Tracing the visible surfaces…")
        self.progress.setRange(0,self.count.value())
        self.progress.setValue(0)
        try:
            source = snapshot(self.w,self.widths.currentData(),self.mode.currentData(),
                              self.finish.currentData(),self.count.value())
        except (ValueError,RuntimeError,ArithmeticError,MemoryError) as exc:
            self.failed(self.current,str(exc) or "Unable to allocate the image.")
            return
        w,h=source.size
        count = len(source.items)
        self.source.setText(f"{w} × {h} px   ·   {count} object{'s' if count != 1 else ''}   ·   CPU")
        self.worker = Worker(self,self.current,source)
        self.worker.frame.connect(self.frame)
        self.worker.error.connect(self.failed)
        self.worker.finished.connect(self.reap)
        self.pause.setEnabled(True)
        self.worker.start()

    def frame(self,job,raw,index,elapsed):
        if job!=self.current or not self.isVisible():
            return
        self.raw=raw
        self.filtered=None
        self.complete_sample = index>0
        if not index:
            self.picture.caption(f"Framing preview  ·  {elapsed:.1f} s")
            self.message.setText("Computing the first full-size iteration…")
            self.tone()
            return
        self.picture.caption(f"Iteration {index} / {self.count.value()}  ·  {elapsed:.1f} s")
        self.progress.setValue(index)
        self.tone()
        self.save.setEnabled(True)
        finished=index==self.count.value()
        self.stop.setEnabled(not finished)
        if finished:
            self.pause.setEnabled(False)
            self.pause.setChecked(False)
        if not self.pause.isChecked():
            self.message.setText("Rendering complete." if finished else "Refining the image…")

    def tone(self):
        ev=self.brightness.value()/100.
        self.exposure.setText(f"{ev:+.2f} EV")
        if self.raw is None:
            return
        source=self.raw
        if self.denoiser.isChecked():
            from ui.rendering.denoise import bilateral
            if self.filtered is None:
                self.filtered=bilateral(self.raw)
            source=self.filtered
        pixels=np.ascontiguousarray(np.clip(source*(255*2**(ev/2.2))+.5,0,255),dtype=np.uint8)
        h,w = pixels.shape[:2]
        self.picture.image=QImage(pixels.data,w,h,pixels.strides[0],QImage.Format_RGB888).copy()
        self.picture.update()

    def failed(self,job,text):
        if job==self.current:
            self.picture.caption("Render unavailable")
            self.pause.setEnabled(False)
            self.pause.setChecked(False)
            self.message.setText(text)
            self.stop.setEnabled(False)
            self.save.setEnabled(False)

    def cancel(self):
        self.invalidate()
        self.stop.setEnabled(False)
        self.message.setText("Stopped. Choose Update to refresh the image.")
        self.save.setEnabled(self.raw is not None and self.complete_sample)

    def reap(self):
        if self.sender() is self.worker:
            thread,self.worker=self.worker,None
            thread.deleteLater()
            if self.queued and self.isVisible():
                self.start_render()

    def write_image(self,path):
        if self.picture.image.isNull() or not self.save.isEnabled():
            raise ValueError("Wait for the first iteration to finish.")
        if Path(path).suffix.lower()!=".png":
            raise ValueError("Use a PNG image filename.")
        dest=QSaveFile(str(path))
        if not dest.open(QIODevice.WriteOnly):
            raise OSError(dest.errorString())
        if not self.picture.image.save(dest,"PNG") or not dest.commit():
            raise OSError(dest.errorString() or "Could not write the image.")

    def save_image(self):
        path,_=QFileDialog.getSaveFileName(self,"Save rendered image","Render.png","PNG image (*.png)")
        if not path:
            return
        try:
            self.write_image(path)
            self.message.setText("Saved " + Path(path).name)
        except (OSError,ValueError) as exc:
            self.message.setText(str(exc))

    def closeEvent(self,event):
        self.invalidate()
        self.raw=self.filtered=None
        self.picture.image=QImage()
        event.accept()

    def shutdown(self):
        self.close()
        if self.worker:
            self.worker.wait()
