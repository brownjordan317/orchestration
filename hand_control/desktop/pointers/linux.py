from .base import Pointer
from ...actions.shortcuts import Shortcuts


class LinuxPointer(Pointer):
    def __init__(self):
        super().__init__()
        from evdev import UInput, ecodes as e
        self.codes = e
        self.buttons = {"left": e.BTN_LEFT, "right": e.BTN_RIGHT, "middle": e.BTN_MIDDLE}
        self.buttons.update(back=e.BTN_SIDE, forward=e.BTN_EXTRA)
        self.device = UInput({
            e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL],
            e.EV_KEY: list(self.buttons.values())
        }, name="Hand Control Mouse")

        try:
            self.keyboard = UInput({e.EV_KEY: [getattr(e, "KEY_"+name) for name in Shortcuts.LINUX.values()]},
                                   name="Hand Control Keyboard")
        except Exception:
            self.device.close()
            raise

    def set_modifier(self, key, pressed):
        code = getattr(self.codes, "KEY_" + Shortcuts.LINUX[key])
        self.keyboard.write(self.codes.EV_KEY, code, int(pressed))
        self.keyboard.syn()

    def set_button(self, button, pressed):
        self.device.write(self.codes.EV_KEY, getattr(self.codes, "BTN_" + button.upper()), int(pressed))
        self.device.syn()

    def dispatch(self, event):
        e = self.codes
        if "shortcut" in event:
            Shortcuts.linux(self.keyboard, e, event["shortcut"], event.get("rotation_keys"))
        if "window" in event:
            keys = [e.KEY_LEFTALT]
            if event["window"] == "previous":
                keys.append(e.KEY_LEFTSHIFT)
            keys.append(e.KEY_TAB)
            for value, sequence in ((1, keys), (0, reversed(keys))):
                for key in sequence:
                    self.keyboard.write(e.EV_KEY, key, value)
                    self.keyboard.syn()
        if "move" in event:
            x, y = event["move"]
            self.device.write(e.EV_REL, e.REL_X, x)
            self.device.write(e.EV_REL, e.REL_Y, y)
            self.device.syn()
        if "scroll" in event:
            self.device.write(e.EV_REL, e.REL_WHEEL, event["scroll"])
            self.device.syn()
        button = event.get("click") or event.get("navigate")
        if button:
            for value in (1, 0):
                self.device.write(e.EV_KEY, self.buttons[button], value)
                self.device.syn()

    def close(self):
        try:
            super().close()
        finally:
            self.keyboard.close()
            self.device.close()
