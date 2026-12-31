import hashlib
import os
from pathlib import Path
import sys
from PySide6.QtCore import Qt, QEvent, QTimer, QRect, QSize, QPropertyAnimation, QEasingCurve, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPixmap, QShortcut, QAction, QPainter, QLinearGradient
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QTextBrowser, QFileDialog, QMenu, QSystemTrayIcon,
                               QMessageBox, QScrollArea, QDialog, QCheckBox, QDialogButtonBox)
from . import config
from .backend import ChatBackend
from .codex import command_for_codex
from .images import ImageStore
from .visuals import Orb, Card, Ripple
from .voice import Voice, available
from .hotkey import WindowsHotkey

STYLE = """
QWidget { color: #e5eaf5; font-family: 'Segoe UI', 'Noto Sans', sans-serif; font-size: 14px; }
QLineEdit, QTextBrowser { background: #293348; border: none; border-radius: 12px; padding: 8px; selection-background-color: #7466c9; }
QPushButton { background: #303b52; border: none; border-radius: 12px; padding: 8px 12px; }
QPushButton:hover { background: #43516b; }
QPushButton:disabled { color: #8491a9; }
QLabel { background: transparent; }
QDialog, QMessageBox { background: #202838; }
"""


def tray_icon():
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    grad = QLinearGradient(0, 0, 64, 64)
    grad.setColorAt(0, QColor("#44e8c5"))
    grad.setColorAt(.5, QColor("#457fff"))
    grad.setColorAt(1, QColor("#ad59ff"))
    p.setBrush(grad)
    p.setPen(Qt.NoPen)
    p.drawEllipse(3, 3, 58, 58)
    p.end()
    return QIcon(pix)


def button(text, tooltip, callback):
    b = QPushButton(text)
    b.setToolTip(tooltip)
    b.setAccessibleName(tooltip)
    b.clicked.connect(callback)
    return b


ICONS = {
    "Mic": '<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8"/>',
    "Cam": '<path d="M3 7h4l2-3h6l2 3h4v13H3z"/><circle cx="12" cy="13" r="4"/>',
    "+": '<path d="M8 12l7-7a4 4 0 0 1 6 6l-9 9a6 6 0 0 1-9-9l9-9M7 14l9-9"/>',
    "↑": '<path d="M12 21V4m-7 7 7-7 7 7"/>',
}


def set_button_icon(widget, name):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
           '<g fill="none" stroke="#e5eaf5" stroke-width="1.8" stroke-linecap="round" '
           'stroke-linejoin="round">' + ICONS[name] + '</g></svg>')
    pix = QPixmap()
    if pix.loadFromData(svg.encode(), "SVG"):
        widget.setIcon(QIcon(pix))
        widget.setIconSize(QSize(20, 20))
        widget.setText("")
        widget.setFixedSize(38, 38)


class Settings(QDialog):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = dict(data)
        self.setWindowTitle("Orb Assistant settings")
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Codex CLI path (leave empty to use PATH)"))
        self.path = QLineEdit()
        cmd = data.get("codex_command", [])
        self.original_path = cmd[-1] if cmd else ""
        self.original_command = cmd
        self.path.setText(self.original_path)
        layout.addWidget(self.path)
        layout.addWidget(button("Browse…", "Choose Codex executable", self.browse))
        self.rainbow = QCheckBox("Animated rainbow input border")
        self.rainbow.setChecked(data.get("rainbow", True))
        layout.addWidget(self.rainbow)
        layout.addWidget(QLabel("Questions and attached images are sent to OpenAI through Codex."))
        controls = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        controls.accepted.connect(self.accept)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose Codex executable")
        if path:
            self.path.setText(path)

    def accept(self):
        path = self.path.text().strip()
        try:
            if path:
                if not Path(path).is_file():
                    raise RuntimeError("Choose an existing executable.")
                self.data["codex_command"] = (self.original_command if path == self.original_path
                                              else command_for_codex(path))
            else:
                self.data.pop("codex_command", None)
            self.data["rainbow"] = self.rainbow.isChecked()
            config.save(self.data)
        except (OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Settings", str(exc))
            return
        super().accept()


class QuestionInput(QLineEdit):
    imagePasted = Signal()

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Paste) and QApplication.clipboard().mimeData().hasImage():
            self.imagePasted.emit()
            event.accept()
        else:
            super().keyPressEvent(event)


class Assistant(QWidget):
    def __init__(self, data):
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.data = data
        self.history = []
        self.images = ImageStore()
        self.backend = ChatBackend(data, self)
        self.backend.answer.connect(self.on_answer)
        self.backend.error.connect(self.on_error)
        self.backend.busyChanged.connect(self.set_busy)
        self.voice = Voice(self)
        self.voice.phase.connect(self.set_status)
        self.voice.transcript.connect(self.on_transcript)
        self.voice.error.connect(self.set_status)
        self.voice.finished.connect(self.voice_finished)
        self.recording = False
        self.stage = "orb"
        self.ripple = None
        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(230)
        self.anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.setWindowTitle("Orb Assistant")
        self.setStyleSheet(STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        self.card = Card(self)
        self.card.transparent = True
        outer.addWidget(self.card)
        self.layout = QVBoxLayout(self.card)
        self.layout.setContentsMargins(12, 10, 12, 10)
        self.layout.setSpacing(8)

        self.orb = Orb(self.card)
        self.orb.setFixedSize(108, 88)
        self.orb.mousePressEvent = self.orb_click
        self.layout.addWidget(self.orb, 0, Qt.AlignCenter)

        self.input_area = QWidget(self.card)
        input_layout = QVBoxLayout(self.input_area)
        input_layout.setContentsMargins(2, 0, 2, 0)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        input_layout.addWidget(self.status)
        self.thumbs = QScrollArea()
        self.thumbs.setWidgetResizable(True)
        self.thumbs.setFixedHeight(68)
        self.thumbs.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.thumb_widget = QWidget()
        self.thumb_layout = QHBoxLayout(self.thumb_widget)
        self.thumb_layout.setContentsMargins(0, 0, 0, 0)
        self.thumb_layout.setAlignment(Qt.AlignLeft)
        self.thumbs.setWidget(self.thumb_widget)
        input_layout.addWidget(self.thumbs)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.mic = button("Mic", "Local dictation", self.toggle_voice)
        self.camera = button("Cam", "Capture screen", self.capture)
        self.attach = button("+", "Attach images", self.pick_images)
        for b in (self.mic, self.camera, self.attach):
            row.addWidget(b)
        for b, name in ((self.mic, "Mic"), (self.camera, "Cam"), (self.attach, "+")):
            set_button_icon(b, name)
        self.editor = QuestionInput()
        self.editor.imagePasted.connect(self.paste_image)
        self.editor.setPlaceholderText("Ask anything…")
        self.editor.returnPressed.connect(self.send)
        self.editor.textChanged.connect(self.on_text)
        row.addWidget(self.editor, 1)
        self.send_button = button("↑", "Send question", self.send)
        set_button_icon(self.send_button, "↑")
        row.addWidget(self.send_button)
        input_layout.addLayout(row)
        self.layout.addWidget(self.input_area)

        self.result = QWidget(self.card)
        result_layout = QVBoxLayout(self.result)
        result_layout.setContentsMargins(4, 2, 4, 2)
        header = QHBoxLayout()
        header.addWidget(QLabel("Orb Assistant"), 1)
        header.addWidget(button("New", "New chat", self.new_chat))
        header.addWidget(button("×", "Close assistant", self.hide_or_collapse))
        result_layout.addLayout(header)
        self.feed = QTextBrowser()
        self.feed.setOpenExternalLinks(False)
        result_layout.addWidget(self.feed, 1)
        result_layout.addWidget(button("Ask a follow-up", "Ask a follow-up", self.open_input))
        self.layout.addWidget(self.result)
        self.input_area.hide()
        self.result.hide()
        self.thumbs.hide()
        self.status.hide()
        self.resize(144, 124)
        self.position()
        self.setFocusPolicy(Qt.StrongFocus)
        self.escape = QShortcut(QKeySequence("Escape"), self)
        self.escape.activated.connect(self.hide_or_collapse)
        self.menu = QMenu()
        self.menu.addAction("Open assistant", self.open_input)
        self.menu.addAction("Settings", self.settings)
        self.menu.addAction("Quit", self.quit)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(tray_icon(), self)
            self.tray.setToolTip("Orb Assistant")
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(lambda reason: self.toggle() if reason == QSystemTrayIcon.Trigger else None)
            self.tray.show()

    def screen(self):
        return self.windowHandle().screen() if self.windowHandle() else QApplication.primaryScreen()

    def position(self):
        screen = self.screen() or QApplication.primaryScreen()
        if screen:
            r = screen.availableGeometry()
            self.move(r.center().x()-self.width()//2, r.bottom()-self.height()-18)

    def resize_stage(self, stage, animate=True):
        self.stage = stage
        self.card.transparent = stage == "orb"
        self.card.pill = stage == "input" and not self.images.paths
        self.card.glow = stage in ("input", "result") and self.data.get("rainbow", True)
        self.card.update()
        self.orb.setVisible(stage == "orb")
        self.input_area.setVisible(stage == "input")
        self.result.setVisible(stage == "result")
        size = {"orb": (144, 124), "input": (650, 200 if self.images.paths else 142 if self.status.isVisible() and self.status.text() else 112),
                "result": (650, 470)}[stage]
        screen = self.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        w, h = min(size[0], area.width()-20), min(size[1], area.height()-40)
        target = QRect(area.center().x()-w//2, area.bottom()-h-18, w, h)
        self.anim.stop()
        if animate and self.isVisible():
            self.anim.setStartValue(self.geometry())
            self.anim.setEndValue(target)
            self.anim.start()
        else:
            self.setGeometry(target)

    def orb_click(self, event):
        if event.button() == Qt.RightButton:
            self.menu.exec(event.globalPosition().toPoint())
        elif event.button() == Qt.LeftButton:
            self.open_input()

    def contextMenuEvent(self, event):
        self.menu.exec(event.globalPos())

    def event(self, event):
        if event.type() == QEvent.WindowDeactivate and getattr(self, "stage", None) == "input":
            QTimer.singleShot(150, self.dismiss_if_inactive)
        return super().event(event)

    def dismiss_if_inactive(self):
        if self.isActiveWindow() or QApplication.activeModalWidget() or QApplication.activePopupWidget():
            return
        if self.stage == "input":
            if getattr(self, "tray", None):
                self.hide()
            else:
                self.resize_stage("orb")

    def open_input(self):
        self.show()
        self.raise_()
        self.activateWindow()
        self.resize_stage("input")
        self.editor.setFocus()

    def toggle(self):
        if self.isVisible():
            self.hide_or_collapse()
        else:
            self.resize_stage("orb", False)
            self.show()
            self.raise_()
            self.activateWindow()

    def hide_or_collapse(self):
        if self.stage == "orb":
            self.hide()
        else:
            self.resize_stage("orb")
            self.setFocus()

    def keyPressEvent(self, event):
        if self.stage == "orb" and event.text().isprintable() and not event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            self.open_input()
            self.editor.insert(event.text())
        else:
            super().keyPressEvent(event)

    def on_text(self, text):
        self.card.glow = self.stage in ("input", "result") and self.data.get("rainbow", True)
        self.card.update()
        self.send_button.setEnabled(bool(text.strip()) and self.backend.proc is None)

    def set_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))
        if self.stage == "input":
            self.resize_stage("input")

    def set_busy(self, busy):
        self.send_button.setEnabled(not busy and bool(self.editor.text().strip()))

    def send(self):
        question = self.editor.text().strip()
        if not question or self.backend.proc or self.recording:
            return
        if len(question) > 12000:
            self.set_status("Questions must be at most 12,000 characters.")
            return
        if not self.data.get("privacy_ack"):
            answer = QMessageBox.question(self, "Send to OpenAI?",
                "Your question, recent chat and attached images will be sent to OpenAI through Codex. Continue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            self.data["privacy_ack"] = True
            config.save(self.data)
        previous = self.history[:]
        self.history.append({"role": "user", "text": question})
        self.editor.clear()
        self.set_status("")
        self.render_feed("Thinking…")
        self.resize_stage("result")
        self.backend.ask(question, previous, self.images.paths[:])

    def render_feed(self, status=""):
        lines = []
        for msg in self.history:
            lines.append(("You" if msg["role"] == "user" else "Assistant") + "\n" + msg["text"])
        if status:
            lines.append(status)
        self.feed.setPlainText("\n\n".join(lines))
        self.feed.verticalScrollBar().setValue(self.feed.verticalScrollBar().maximum())

    def on_answer(self, answer):
        self.history.append({"role": "assistant", "text": answer})
        self.render_feed()

    def on_error(self, error):
        self.render_feed(error)

    def new_chat(self):
        if self.backend.proc:
            return
        self.history.clear()
        self.images.clear()
        self.refresh_thumbs()
        self.editor.clear()
        self.set_status("")
        self.open_input()

    def pick_images(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Attach images", "", "Images (*.png *.jpg *.jpeg *.webp)")
        for path in paths:
            try:
                self.images.import_file(path)
            except (OSError, ValueError) as exc:
                self.set_status(str(exc))
                break
        self.refresh_thumbs()

    def paste_image(self):
        try:
            image = QApplication.clipboard().image()
            self.images.add_pixmap(QPixmap.fromImage(image))
            self.refresh_thumbs()
        except (OSError, ValueError) as exc:
            self.set_status(str(exc))

    def refresh_thumbs(self):
        while self.thumb_layout.count():
            item = self.thumb_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for path in self.images.paths:
            b = QPushButton("×")
            b.setFixedSize(86, 54)
            b.setToolTip("Remove image")
            b.setIcon(QIcon(str(path)))
            b.setIconSize(QSize(60, 42))
            b.clicked.connect(lambda checked=False, p=path: self.remove_image(p))
            self.thumb_layout.addWidget(b)
        self.thumbs.setVisible(bool(self.images.paths))
        if self.stage == "input":
            self.resize_stage("input")

    def remove_image(self, path):
        self.images.remove(path)
        self.refresh_thumbs()

    def capture(self):
        if len(self.images.paths) >= 8:
            self.set_status("Attach up to eight images.")
            return
        self.hide()
        QTimer.singleShot(400, self.capture_after_hide)

    def capture_after_hide(self):
        try:
            screen = QApplication.screenAt(self.pos()) or QApplication.primaryScreen()
            pix = screen.grabWindow(0)
            self.images.add_pixmap(pix)
            self.refresh_thumbs()
            self.open_input()
            screen = self.screen() or QApplication.primaryScreen()
            target = QRect(self.x()-screen.geometry().x()+25, self.y()-screen.geometry().y()+20, 86, 54)
            self.ripple = Ripple(screen, pix, target)
            self.ripple.show()
            self.ripple.anim.start()
        except Exception as exc:
            self.open_input()
            self.set_status(str(exc)[:250])

    def toggle_voice(self):
        if self.recording:
            self.voice.stop()
            return
        if not available():
            self.set_status("Install optional voice support with the installer and --voice.")
            return
        if not self.data.get("voice_consent"):
            answer = QMessageBox.question(self, "Enable local dictation?",
                "Use the microphone and download the Whisper base model on first use? Audio is transcribed locally.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            self.data["voice_consent"] = True
            config.save(self.data)
        self.recording = True
        self.mic.setIcon(QIcon())
        self.mic.setText("Stop")
        self.voice.start()

    def on_transcript(self, text):
        if text:
            self.editor.setText((self.editor.text() + " " + text).strip())
            self.editor.setCursorPosition(len(self.editor.text()))
        self.set_status("Review the transcript before sending.")

    def voice_finished(self):
        self.recording = False
        self.mic.setText("Mic")
        set_button_icon(self.mic, "Mic")

    def settings(self):
        dialog = Settings(self.data, self)
        if dialog.exec() == QDialog.Accepted:
            self.data.update(dialog.data)
            if "codex_command" not in dialog.data:
                self.data.pop("codex_command", None)
            self.on_text(self.editor.text())

    def quit(self):
        self.voice.stop()
        self.backend.cancel()
        self.images.close()
        QApplication.quit()


def main():
    if "--self-test" in sys.argv:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication([])
        window = Assistant({})
        window.show()
        app.processEvents()
        window.open_input()
        window.resize_stage("result", False)
        app.processEvents()
        window.hide()
        window.images.close()
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("Orb Assistant")
    app.setQuitOnLastWindowClosed(False)
    name = "orb-assistant-" + hashlib.sha256(str(Path.home()).encode()).hexdigest()[:16]
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(500):
        sock.write(b"toggle")
        sock.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(name)
    server = QLocalServer()
    if not server.listen(name):
        raise RuntimeError("Could not start the local Orb Assistant server.")
    window = Assistant(config.load())
    def incoming():
        client = server.nextPendingConnection()
        if client:
            client.readyRead.connect(lambda: (client.readAll(), window.toggle(), client.disconnectFromServer()))
            if client.bytesAvailable():
                client.readAll()
                window.toggle()
                client.disconnectFromServer()
            client.disconnected.connect(client.deleteLater)
    server.newConnection.connect(incoming)
    hotkey = WindowsHotkey(window.toggle)
    if hotkey.registered:
        app.installNativeEventFilter(hotkey)
    app.aboutToQuit.connect(lambda: (hotkey.close(), window.voice.stop(), window.backend.cancel(), window.images.close(), server.close()))
    window.show()
    return app.exec()
