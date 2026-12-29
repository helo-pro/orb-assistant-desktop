"""Render the Windows app's artwork with an example conversation."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QImage, QPainter, QPainterPath, QColor, QLinearGradient, QFont
from PySide6.QtWidgets import QApplication
from orb_assistant.app import Assistant
from orb_assistant.visuals import Orb

app = QApplication([])
orb = Orb()
orb.animated = False
orb.phase = 2.5
orb.resize(340, 340)
orb.show()
app.processEvents()
window = Assistant({})
window.history = [
    {"role": "user", "text": "What causes the northern lights?"},
    {"role": "assistant", "text": "Particles from the Sun interact with gases in Earth's atmosphere. "
                                  "The resulting light glows in shades of green, purple and red."},
]
window.render_feed()
window.resize_stage("result", False)
window.show()
app.processEvents()

image = QImage(1280, 800, QImage.Format_RGB32)
p = QPainter(image)
p.setRenderHint(QPainter.Antialiasing)
background = QLinearGradient(0, 0, 1100, 800)
background.setColorAt(0, QColor("#172d3d"))
background.setColorAt(.55, QColor("#141e32"))
background.setColorAt(1, QColor("#0d1525"))
p.fillRect(image.rect(), background)
p.setPen(QColor(120, 175, 205, 17))
for x in range(0, 1280, 48):
    p.drawLine(x, 0, x, 800)
for y in range(0, 800, 48):
    p.drawLine(0, y, 1280, y)

def label(text, x, y, size, color, bold=False):
    font = QFont("Noto Sans", size)
    font.setBold(bold)
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(x, y, text)

label("WINDOWS DESKTOP", 64, 70, 15, "#80ebd4", True)
label("Orb Assistant", 60, 150, 48, "#f1f5ff", True)
label("Codex chat · images · dictation", 64, 205, 19, "#c4d2e9")
clip = QPainterPath()
clip.addEllipse(QRectF(76, 259, 326, 326))
p.save()
p.setClipPath(clip)
p.drawPixmap(QRectF(69, 252, 340, 340), orb.grab(), QRectF(orb.rect()))
p.restore()
p.drawPixmap(QRectF(620, 235, 600, 434), window.grab(), QRectF(window.rect()))
p.setPen(QColor("#47617b"))
p.drawLine(64, 705, 1216, 705)
label("Standalone assistant for Windows", 64, 751, 14, "#aabdd5")
p.end()
image.save(str(root / "assets/preview.png"), "PNG")
window.images.close()
window.hide()
orb.hide()
