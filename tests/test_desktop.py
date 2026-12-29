import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer
from PySide6.QtGui import QImage, QColor
from PySide6.QtWidgets import QApplication
from orb_assistant.app import Assistant
from orb_assistant.backend import ChatBackend
from orb_assistant.codex import build_args, build_request
from orb_assistant.images import ImageStore


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_restricted_arguments_and_private_prompt(self):
        program, args = build_args(["codex"], Path("answer.txt"), [Path("image.png")])
        self.assertEqual(program, "codex")
        for feature in ("shell_tool", "view_image", "apps", "plugins", "hooks"):
            self.assertIn(feature, args)
        self.assertIn("--ignore-rules", args)
        self.assertIn("--image", args)
        self.assertNotIn("private question", args)
        self.assertIn("private question", build_request("private question", []))

    def test_image_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "sample.png"
            image = QImage(32, 32, QImage.Format_RGB32)
            image.fill(QColor("#38c9b0"))
            self.assertTrue(image.save(str(source)))
            store = ImageStore()
            try:
                copy = store.import_file(source)
                self.assertTrue(copy.is_file())
                self.assertNotEqual(copy, source)
                store.remove(copy)
                self.assertFalse(copy.exists())
                self.assertTrue(source.exists())
            finally:
                store.close()

    def test_mock_codex_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "fake_codex.py"
            script.write_text(
                "import sys,pathlib\n"
                "args=sys.argv[1:]\n"
                "assert '--ignore-rules' in args\n"
                "assert 'private question' in sys.stdin.read()\n"
                "assert 'private question' not in ' '.join(args)\n"
                "pathlib.Path(args[args.index('--output-last-message')+1]).write_text('A reply')\n",
                encoding="utf-8")
            backend = ChatBackend({"codex_command": [sys.executable, str(script)]})
            loop = QEventLoop()
            results = []
            backend.answer.connect(lambda answer: (results.append(answer), loop.quit()))
            backend.error.connect(lambda error: (results.append(error), loop.quit()))
            QTimer.singleShot(10000, loop.quit)
            backend.ask("private question", [], [])
            loop.exec()
            self.assertEqual(results, ["A reply"])
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_window_stages(self):
        window = Assistant({})
        try:
            window.show()
            self.app.processEvents()
            window.open_input()
            window.anim.setCurrentTime(230)
            self.app.processEvents()
            self.assertEqual(window.stage, "input")
            self.assertGreater(window.width(), 400)
            window.resize_stage("result", False)
            self.assertEqual(window.stage, "result")
        finally:
            window.images.close()
            window.hide()


if __name__ == "__main__":
    unittest.main()
