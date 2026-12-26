"""Interactive finish and camera-relative illumination preview."""

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import QSlider

from ui.editor import button, label
from ui.rendering.lighting import DEFAULT, FINISHES, Lighting
from ui.task import Task


class LightingTask(Task):
    def __init__(self,window):
        super().__init__(window,"lighting")
        self.view=window.view
        self.saved=getattr(self.view,"lighting",DEFAULT)
        self.target.setText("Displayed model   ·   View only")
        self.field("finish",self.saved.finish,list(FINISHES),text="Finish")
        self.sliders={}
        for key,desc,lo,hi in (("direction","Azimuth (°)",-360,360),("elevation","Elevation (°)",0,90),
                               ("key","Key light (%)",0,200),("fill","Fill light (%)",0,200)):
            initial=getattr(self.saved,key)
            self.field(key,initial,text=desc).setToolTip(f"Type a number from {lo} to {hi}, or drag the slider")
            slider=QSlider(Qt.Orientation.Horizontal)
            slider.setAccessibleName(desc)
            slider.setRange(lo,hi)
            slider.setValue(round(initial))
            slider.valueChanged.connect(lambda v,k=key:self.set_value(k,v))
            self.form.addRow(slider)
            self.sliders[key]=slider
        self.form.addRow(button("Reset studio lighting",self.reset))
        self.form.addRow(label("Lights follow the camera. Finishes apply to all shaded bodies in this window. "
                               "Use Materials to change physical properties and Appearance to save part colors."))

    def reset(self):
        self.building=True
        for key in self.fields:
            self.set_value(key,getattr(DEFAULT,key))
        self.building=False
        self.refresh()

    def display(self,value):
        self.view.lighting=value
        if self.window.studio:
            self.window.studio.from_view()
        self.view.update()

    def refresh(self):
        if self.building:
            return
        try:
            try:
                vals={k:float(self.value(k)) for k in self.sliders}
            except (ValueError,TypeError) as exc:
                raise ValueError("Enter a number in each lighting field") from exc
            result=Lighting(self.value("finish"),**vals)
            for key,slider in self.sliders.items():
                with QSignalBlocker(slider):
                    slider.setValue(round(vals[key]))
            self.display(result)
            self.feedback.setStyleSheet("")
            self.feedback.setText("Choose a shaded style to see the finish." if self.view.display_style=="Wireframe"
                                  else "Physical density and saved colors are unchanged.")
            valid=True
        except ValueError as exc:
            self.display(self.saved)
            self.feedback.setText(str(exc))
            self.feedback.setStyleSheet("background:#fff1de;color:#843e10;")
            valid=False
        self.apply.setEnabled(valid and self.view.lighting!=self.saved)
        self.ok.setEnabled(valid)

    def apply_now(self,close=False):
        if self.ok.isEnabled():
            self.saved=self.view.lighting
            self.apply.setEnabled(False)
            if close:
                self.window.cancel()

    def dispose(self):
        self.display(self.saved)
