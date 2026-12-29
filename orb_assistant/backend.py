import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from .codex import codex_command, build_args, build_request


class ChatBackend(QObject):
    answer = Signal(str)
    error = Signal(str)
    busyChanged = Signal(bool)

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.proc = None
        self.temp = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timeout)

    def ask(self, question, history, images):
        if self.proc is not None:
            return
        try:
            command = codex_command(self.config)
            self.temp = tempfile.TemporaryDirectory(prefix="orb-desktop-")
            self.output = Path(self.temp.name) / "answer.txt"
            program, args = build_args(command, self.output, images)
            request = build_request(question, history).encode("utf-8")
            proc = QProcess(self)
            self.proc = proc
            proc.setWorkingDirectory(self.temp.name)
            proc.started.connect(lambda: self.send_input(proc, request))
            proc.finished.connect(lambda code, status: self.finished(proc, code))
            proc.errorOccurred.connect(lambda error: self.process_error(proc, error))
            self.busyChanged.emit(True)
            self.timer.start(180000)
            proc.start(program, args)
        except (OSError, RuntimeError) as exc:
            self.cleanup()
            self.error.emit(str(exc))

    @staticmethod
    def send_input(proc, request):
        proc.write(request)
        proc.closeWriteChannel()

    def process_error(self, proc, error):
        if proc is self.proc and error == QProcess.FailedToStart:
            self.cleanup()
            self.error.emit("Could not start Codex. Check its installation in Settings.")

    def finished(self, proc, code):
        if proc is not self.proc:
            return
        answer, error = "", ""
        if code == 0 and self.output.is_file():
            try:
                answer = self.output.read_text(encoding="utf-8").strip()[:40000]
            except OSError:
                error = "Could not read the Codex answer."
        else:
            stderr = bytes(proc.readAllStandardError()).decode("utf-8", "replace")
            lines = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", stderr).strip().splitlines()
            detail = lines[-1][:250] if lines else "Check Codex sign-in and connection."
            detail = re.sub(r"(?i)(bearer\s+|(?:api[_-]?key|token|password)\s*[:=]\s*)\S+", r"\1[redacted]", detail)
            detail = re.sub(r"\b(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]+", "[redacted]", detail)
            error = "Codex: " + detail
        self.cleanup()
        if answer:
            self.answer.emit(answer)
        else:
            self.error.emit(error or "Codex returned an empty answer.")

    def cleanup(self):
        self.timer.stop()
        proc, self.proc = self.proc, None
        if proc is not None:
            proc.deleteLater()
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        self.busyChanged.emit(False)

    def timeout(self):
        self.cancel()
        self.error.emit("Codex timed out. Try again.")

    def cancel(self):
        proc = self.proc
        if proc is None:
            return
        self.proc = None
        if proc.state() != QProcess.NotRunning:
            if sys.platform == "win32" and proc.processId():
                subprocess.run(["taskkill", "/PID", str(proc.processId()), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            else:
                proc.terminate()
                if not proc.waitForFinished(1500):
                    proc.kill()
                    proc.waitForFinished(1500)
        proc.deleteLater()
        self.cleanup()
