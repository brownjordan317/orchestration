from .desktop import DesktopPointer
from .linux import LinuxPointer


BACKENDS = {"pynput": DesktopPointer, "uinput": LinuxPointer}
