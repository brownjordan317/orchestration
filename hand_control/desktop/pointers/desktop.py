import sys

from .base import Pointer
from ...actions.shortcuts import Shortcuts
from .mac import MacShortcuts


class DesktopPointer(Pointer):
    def __init__(self):
        super().__init__()
        if sys.platform == "darwin":
            import Quartz
            if not Quartz.CGPreflightPostEventAccess():
                Quartz.CGRequestPostEventAccess()
                if not Quartz.CGPreflightPostEventAccess():
                    raise PermissionError(
                        "macOS blocked mouse control. In System Settings > Privacy & Security "
                        "> Accessibility, allow the app running Python (Terminal or your IDE), "
                        "then restart that app and run again.")
        from pynput.mouse import Button, Controller
        self.buttons = Button
        self.mouse = Controller()
        self.keyboard = None

    def set_modifier(self, key, pressed):
        from pynput.keyboard import Controller, Key
        if self.keyboard is None:
            self.keyboard = Controller()
        send = self.keyboard.press if pressed else self.keyboard.release
        send(Key[key])

    def set_button(self, button, pressed):
        if pressed:
            self.mouse.press(getattr(self.buttons, button))
        else:
            self.mouse.release(getattr(self.buttons, button))

    def dispatch(self, event):
        if "mac" in event and sys.platform == "darwin":
            MacShortcuts.send(event["mac"])
        if "navigate" in event or "window" in event or "shortcut" in event:
            from pynput.keyboard import Controller, Key
            if self.keyboard is None:
                self.keyboard = Controller()
            mac = sys.platform == "darwin"
            if "shortcut" in event:
                Shortcuts.desktop(self.keyboard, Key, event["shortcut"], mac, event.get("rotation_keys"))
                return
            modifiers = [Key.cmd if mac else Key.alt]
            if "window" in event:
                key = "`" if mac else Key.tab
                if event["window"] == "previous":
                    modifiers.append(Key.shift)
            else:
                back = event["navigate"] == "back"
                key = ("[" if back else "]") if mac else (Key.left if back else Key.right)
            with self.keyboard.pressed(*modifiers):
                self.keyboard.tap(key)
        if "move" in event:
            self.mouse.move(*event["move"])
        if "click" in event:
            self.mouse.click(getattr(self.buttons, event["click"]))
        if "scroll" in event:
            self.mouse.scroll(0, event["scroll"])

