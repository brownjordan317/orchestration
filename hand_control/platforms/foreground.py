import os
import sys
from pathlib import Path


class Foreground:
    """Match application identifiers only. Never read or persist window titles."""

    def __init__(self):
        self.display = None

    def current(self):
        try:
            if sys.platform == "darwin":
                from AppKit import NSWorkspace
                app = NSWorkspace.sharedWorkspace().frontmostApplication()
                return app.bundleIdentifier() or app.localizedName() or ""
            if sys.platform == "win32":
                import ctypes
                from ctypes import wintypes as wt
                kernel, user = ctypes.windll.kernel32, ctypes.windll.user32
                user.GetForegroundWindow.restype = wt.HWND
                pid = wt.DWORD()
                user.GetWindowThreadProcessId(wt.HWND(user.GetForegroundWindow()), ctypes.byref(pid))
                kernel.OpenProcess.restype = wt.HANDLE
                handle = wt.HANDLE(kernel.OpenProcess(0x1000, False, pid.value))
                if not handle:
                    return ""
                try:
                    name, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
                    if kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
                        return Path(name.value).name
                finally:
                    kernel.CloseHandle(handle)
            if os.getenv("DISPLAY") and not os.getenv("WAYLAND_DISPLAY"):
                from Xlib import display, X
                if self.display is None:
                    self.display = display.Display()
                d = self.display
                prop = d.screen().root.get_full_property(d.intern_atom("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
                if prop and prop.value[0]:
                    window = d.create_resource_object("window", prop.value[0])
                    return (window.get_wm_class() or [""])[-1]
        except Exception:
            # Compositors can deny focus metadata or destroy a window mid-query.
            return ""
        return ""
