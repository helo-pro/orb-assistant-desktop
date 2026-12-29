"""Optional Windows global shortcut. Linux compositors can bind the launcher."""
import sys
from PySide6.QtCore import QAbstractNativeEventFilter


class WindowsHotkey(QAbstractNativeEventFilter):
    ID = 0x4F42

    def __init__(self, toggle):
        super().__init__()
        self.toggle = toggle
        self.registered = False
        if sys.platform == "win32":
            import ctypes
            self.registered = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, 0x4003, 0x20))

    def nativeEventFilter(self, event_type, message):
        if self.registered:
            import ctypes
            from ctypes import wintypes
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == 0x0312 and msg.wParam == self.ID:
                self.toggle()
                return True, 0
        return False, 0

    def close(self):
        if self.registered:
            import ctypes
            ctypes.windll.user32.UnregisterHotKey(None, self.ID)
            self.registered = False
