"""Optional, explicitly started local dictation."""
import importlib.util
import threading
from PySide6.QtCore import QObject, Signal
from .config import app_dir


def available():
    return all(importlib.util.find_spec(name) is not None for name in ("sounddevice", "numpy", "faster_whisper"))


class Voice(QObject):
    phase = Signal(str)
    transcript = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stop_event = threading.Event()
        self.thread = None
        self.model = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def run(self):
        try:
            import numpy as np
            import sounddevice as sd
            from faster_whisper import WhisperModel
            self.phase.emit("Recording · click the microphone to stop")
            chunks = []
            with sd.InputStream(samplerate=16000, channels=1, dtype="float32", blocksize=1600) as stream:
                for _ in range(80):
                    if self.stop_event.is_set():
                        break
                    data, _ = stream.read(1600)
                    chunks.append(data.copy())
            if not chunks:
                return
            self.phase.emit("Transcribing locally…")
            if self.model is None:
                self.model = WhisperModel("base", device="cpu", compute_type="int8",
                                          download_root=str(app_dir() / "models"))
            audio = np.concatenate(chunks).flatten()
            segments, _ = self.model.transcribe(audio, vad_filter=True)
            self.transcript.emit(" ".join(s.text.strip() for s in segments).strip())
        except Exception as exc:
            self.error.emit("Dictation failed: " + str(exc)[:200])
        finally:
            self.finished.emit()
