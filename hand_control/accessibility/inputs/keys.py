import os
from queue import SimpleQueue


class SwitchKeys:
    """React only to the configured function keys. Ignore auto-repeat."""

    def __init__(self, prefs, pause):
        self.listener = None
        self.events = SimpleQueue()
        self.error = ""
        self.pressed = set()
        if not prefs["Emergency key"] and prefs["Switch"] == "Off":
            return
        if os.getenv("WAYLAND_DISPLAY"):
            self.error = "On Wayland assign make pause or make switch in desktop shortcuts."
            return
        try:
            from pynput.keyboard import Key, Listener
            switch = getattr(Key,prefs["Switch"].lower(),None)
            def on_press(key):
                if key == Key.f7 and prefs["Emergency key"]:
                    pause("F7 pressed. Input paused.")
                elif switch is not None and key == switch and key not in self.pressed:
                    self.pressed.add(key)
                    self.events.put(prefs["Switch action"])
            self.listener = Listener(on_press=on_press,on_release=self.pressed.discard)
            self.listener.start()
        except Exception as error:
            self.error = f"Switch unavailable. {error}"

    def close(self):
        if self.listener:
            self.listener.stop()
