import os
from pathlib import Path
import shutil
import tempfile
from PySide6.QtGui import QImageReader, QPixmap

MAX_SIZE = 20 * 1024 * 1024


class ImageStore:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="orb-images-")
        self.paths = []

    def import_file(self, path):
        if len(self.paths) >= 8:
            raise ValueError("Attach up to eight images.")
        path = Path(path)
        if not path.is_file() or path.stat().st_size > MAX_SIZE:
            raise ValueError("Choose an image smaller than 20 MiB.")
        reader = QImageReader(str(path))
        fmt = bytes(reader.format()).lower()
        suffix = {b"png": ".png", b"jpeg": ".jpg", b"jpg": ".jpg", b"webp": ".webp"}.get(fmt)
        if not suffix or not reader.canRead():
            raise ValueError("Choose a PNG, JPEG or WebP image.")
        if reader.size().width() * reader.size().height() > 50_000_000:
            raise ValueError("Image dimensions are too large.")
        fd, name = tempfile.mkstemp(suffix=suffix, dir=self.temp.name)
        os.close(fd)
        shutil.copyfile(path, name)
        self.paths.append(Path(name))
        return self.paths[-1]

    def add_pixmap(self, pixmap):
        if pixmap.isNull():
            raise ValueError("Screen capture was unavailable.")
        if len(self.paths) >= 8:
            raise ValueError("Attach up to eight images.")
        fd, name = tempfile.mkstemp(suffix=".png", dir=self.temp.name)
        os.close(fd)
        if not pixmap.save(name, "PNG") or Path(name).stat().st_size > MAX_SIZE:
            Path(name).unlink(missing_ok=True)
            raise ValueError("Screen capture exceeds the 20 MiB limit.")
        self.paths.append(Path(name))
        return self.paths[-1]

    def remove(self, path):
        path = Path(path)
        if path in self.paths:
            self.paths.remove(path)
            path.unlink(missing_ok=True)

    def clear(self):
        for path in self.paths[:]:
            self.remove(path)

    def close(self):
        self.temp.cleanup()
