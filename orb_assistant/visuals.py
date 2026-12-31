import math
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Property, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient, QRadialGradient, QConicalGradient
from PySide6.QtWidgets import QWidget

RAINBOW = ["#4d77ff", "#7364ff", "#c655f8", "#ff5fab", "#e06ee6", "#677eff", "#4d77ff"]

class Orb(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.phase = 0.0
        self.animated = True
        self.setMinimumSize(70, 70)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)

    def tick(self):
        if self.isVisible() and self.animated:
            self.phase = (self.phase + 0.018) % 100
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        size = min(self.width(), self.height()) - 14
        r = QRectF((self.width()-size)/2, (self.height()-size)/2, size, size)
        glow = QRadialGradient(r.center(), size * .55)
        glow.setColorAt(0, QColor("#153b58"))
        glow.setColorAt(.8, QColor(54, 203, 223, 85))
        glow.setColorAt(1, QColor(54, 203, 223, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(r.adjusted(-6, -6, 6, 6))
        clip = QPainterPath()
        clip.addEllipse(r)
        p.save()
        p.setClipPath(clip)
        sky = QLinearGradient(r.topLeft(), r.bottomLeft())
        sky.setColorAt(0, QColor("#080f2e"))
        sky.setColorAt(.65, QColor("#16466a"))
        sky.setColorAt(1, QColor("#172a48"))
        p.fillRect(r, sky)
        for i in range(37):
            x = r.left() + ((i * 37 + 13) % 101) / 101 * size
            y = r.top() + ((i * 23 + 7) % 63) / 100 * size
            p.setBrush(QColor(220, 242, 255, 175))
            p.drawEllipse(QPointF(x, y), size * .005, size * .005)
        for i in range(90):
            x = i / 89
            y = .39 + .10 * math.sin(x * 6 + self.phase * .55) + .06 * math.cos(x * 11 - self.phase * .3)
            col = QColor.fromHsvF(.43 + .27*x, .72, .95, .68)
            g = QLinearGradient(0, r.top()+size*(y-.16), 0, r.top()+size*(y+.24))
            g.setColorAt(0, QColor(col.red(), col.green(), col.blue(), 0))
            g.setColorAt(.40, col)
            g.setColorAt(.64, QColor(96, 243, 214, 145))
            g.setColorAt(1, QColor(123, 80, 255, 0))
            p.fillRect(QRectF(r.left()+x*size, r.top()+size*(y-.16), size/65, size*.40), g)
        for layer, color in [(0, "#243b5c"), (1, "#18283f")]:
            path = QPainterPath()
            path.moveTo(r.left(), r.bottom())
            path.lineTo(r.left(), r.top()+size*(.78+layer*.08))
            for i in range(1, 11):
                y = .75 + layer*.10 + .045*math.sin(i*2.3+layer)
                path.lineTo(r.left()+size*i/10, r.top()+size*y)
            path.lineTo(r.right(), r.bottom())
            path.closeSubpath()
            p.fillPath(path, QColor(color))
        p.restore()
        rim = QConicalGradient(r.center(), self.phase * 24)
        for i, color in enumerate(RAINBOW):
            rim.setColorAt(i/(len(RAINBOW)-1), QColor(color))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(rim, 1.5))
        p.drawEllipse(r)


class Card(QWidget):
    def __init__(self, parent=None, pill=False):
        super().__init__(parent)
        self.pill = pill
        self.transparent = False
        self.glow = False
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(40)

    def tick(self):
        if self.glow and self.isVisible():
            self.phase = (self.phase + 2) % 360
            self.update()

    def paintEvent(self, event):
        if self.transparent:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10) if self.pill else QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = r.height()/2 if self.pill else 20
        if self.glow:
            gradient = QConicalGradient(r.center(), self.phase)
            for i, color in enumerate(RAINBOW):
                gradient.setColorAt(i/(len(RAINBOW)-1), QColor(color))
            for width, alpha in [(20, 8), (16, 12), (12, 18), (8, 28), (5, 42), (2, 75)]:
                brush = QConicalGradient(r.center(), self.phase)
                for i, color in enumerate(RAINBOW):
                    c = QColor(color)
                    c.setAlpha(alpha)
                    brush.setColorAt(i/(len(RAINBOW)-1), c)
                p.setPen(QPen(brush, width))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, radius, radius)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#202838"))
        p.drawRoundedRect(r, radius, radius)


class Ripple(QWidget):
    """Click-through screen animation after capture."""
    def __init__(self, screen, pixmap, target):
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setGeometry(screen.geometry())
        self.pixmap = pixmap
        self.target = target
        self._progress = 0.0
        self.anim = QPropertyAnimation(self, b"progress", self)
        self.anim.setDuration(1350)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.anim.finished.connect(self.close)

    def get_progress(self):
        return self._progress

    def set_progress(self, value):
        self._progress = value
        self.update()

    progress = Property(float, get_progress, set_progress)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        t = self._progress
        if t < .68:
            center = QPointF(w/2, h)
            radius = max(1, (t/.68) * math.hypot(w/2, h) * 1.3)
            band = max(25, min(w, h) * .13)
            g = QConicalGradient(center, t*100)
            for i, color in enumerate(RAINBOW):
                c = QColor(color)
                c.setAlpha(90)
                g.setColorAt(i/(len(RAINBOW)-1), c)
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(center, radius+band*2, radius+band*2)
            p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            mask = QRadialGradient(center, radius+band*2)
            for i in range(49):
                u = i/48
                d = (u*(radius+band*2)-radius)/band
                a = max(0, min(255, int(255*math.exp(-2*d*d) * min(1, t/.04, (.68-t)/.10))))
                mask.setColorAt(u, QColor(255, 255, 255, a if i < 48 else 0))
            p.fillRect(self.rect(), mask)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if t > .42:
            u = max(0, min(1, (t-.42)/.58))
            start = QRectF(w*.06, h*.06, w*.88, h*.88)
            end = QRectF(self.target)
            rect = QRectF(start.x()+(end.x()-start.x())*u, start.y()+(end.y()-start.y())*u,
                          start.width()+(end.width()-start.width())*u, start.height()+(end.height()-start.height())*u)
            path = QPainterPath()
            path.addRoundedRect(rect, 10, 10)
            p.save()
            p.setClipPath(path)
            p.setOpacity(min(1, (t-.42)/.12) * min(1, (1-t)/.08))
            p.drawPixmap(rect, self.pixmap, QRectF(self.pixmap.rect()))
            p.restore()
