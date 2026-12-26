"""Transient station marker. No hit result is reconstructed from a display mesh."""
from math import hypot

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF


class CurveGrip:
    def __init__(self, edge, parameter):
        self.edge = edge
        self.t = parameter
        self.view = None
        self.center = None
        self.grab = QPointF()
        first, last = edge.ParameterRange
        # Only the cyan guide and search brackets use samples. The final position
        # and all length conversions use the trimmed analytic edge.
        count = 96
        self.times = [first+(last-first)*i/count for i in range(count+1)]
        self.points = [tuple(edge.valueAt(t)) for t in self.times]

    def hit(self, pos):
        if self.center is None:
            return False
        d = QPointF(pos)-self.center
        return hypot(d.x(),d.y()) <= 10

    def begin(self, pos):
        self.grab = pos-self.center

    def draw(self, view):
        self.view = view
        self.center = self.at(self.t)
        painter = view.p
        painter.save()
        painter.setPen(QPen(QColor(5,142,182,210),1.5,Qt.DashLine))
        painter.drawPolyline(QPolygonF([view.project(p) for p in self.points]))
        painter.setBrush(QColor("#fcaa25"))
        painter.setPen(QPen(QColor("#264254"),1.3))
        painter.drawEllipse(self.center,7,7)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(self.center,2.3,2.3)
        painter.restore()

    def at(self, parameter):
        return self.view.project(tuple(self.edge.valueAt(parameter)))

    @classmethod
    def closest(cls, edge, projector, pos):
        grip = cls(edge,None)
        grip.view = projector
        result = grip.move(pos)
        if result is None:
            raise ValueError("This view has no unique curve position. Rotate the view and select again")
        return result

    def move(self, pos):
        target = pos-self.grab
        points = [self.view.project(p) for p in self.points]
        if max((p-points[0]).manhattanLength() for p in points) < 2:
            return self.t

        def norm2(p):
            d = p-target
            return d.x()**2+d.y()**2

        samples = [norm2(p) for p in points]
        if max(samples)-min(samples) < 1e-6:
            return self.t

        # Refine all local minima so crossing curves or edge-on views do not
        # silently select a different branch of the curve.
        minima = []
        for i, value in enumerate(samples):
            if (i and samples[i-1]<value) or (i+1<len(samples) and samples[i+1]<value):
                continue
            lo, hi = self.times[max(0,i-1)], self.times[min(len(samples)-1,i+1)]
            for _ in range(44):
                span = (hi-lo)/3
                a,b = lo+span,hi-span
                if norm2(self.at(a)) < norm2(self.at(b)):
                    hi = b
                else:
                    lo = a
            t = min((lo,hi,self.times[i]), key=lambda u: norm2(self.at(u)))
            minima.append((norm2(self.at(t)),t))
        best = min(minima)[0]
        close = [t for score,t in minima if score-best <= .01]
        if len(close)>1:
            # Permit crossing a closed edge's common seam only on the nearest
            # parameter side. Otherwise keep the previous station on ambiguity.
            if any((self.at(t)-self.at(close[0])).manhattanLength() > .1 or
                   (self.edge.valueAt(t)-self.edge.valueAt(close[0])).Length>1e-6 for t in close[1:]):
                return self.t
        self.t = close[0] if self.t is None else min(close, key=lambda t: abs(t-self.t))
        return self.t
