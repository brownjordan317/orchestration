from abc import ABC, abstractmethod


class Pointer(ABC):
    """Keep one button and its modifier keys down until the drag ends."""

    def __init__(self):
        self.button = None
        self.modifiers = []
        self.wait_for_release = False

    @property
    def held(self):
        return self.button is not None or bool(self.modifiers)

    def press_keys(self, event):
        for key in event.get("modifiers", ()):
            self.set_modifier(key, True)
            self.modifiers.append(key)

    def release(self):
        try:
            if self.button:
                self.set_button(self.button, False)
                self.button = None
        finally:
            # Attempt every key release even if a backend operation fails.
            errors = []
            for key in reversed(self.modifiers[:]):
                try:
                    self.set_modifier(key, False)
                    self.modifiers.remove(key)
                except Exception as error:
                    errors.append(error)
            if errors:
                raise errors[0]

    def emit(self, event):
        hold = event.get("hold")
        if hold not in ("left", "middle"):
            hold = None
        key = event.get("key_hold")
        if not hold and not key:
            self.wait_for_release = False
        if self.wait_for_release:
            return
        continuing_key = key and not self.button and self.modifiers == [key]
        if not continuing_key and (hold != self.button or (not self.button and self.modifiers)):
            self.release()
        try:
            if key:
                if not continuing_key:
                    self.press_keys({"modifiers": [key]})
                if "move" in event:
                    self.dispatch({"move": event["move"]})
                return
            if hold and not self.button:
                self.press_keys(event)
                self.set_button(hold, True)
                self.button = hold
            elif not hold and event.get("click"):
                self.press_keys(event)
            self.dispatch(event)
        except Exception:
            self.pause()
            raise
        if not hold and self.modifiers:
            self.release()

    def pause(self):
        self.wait_for_release = True
        self.release()

    def close(self):
        self.pause()

    @abstractmethod
    def set_modifier(self, key, pressed):
        pass

    @abstractmethod
    def set_button(self, button, pressed):
        pass

    @abstractmethod
    def dispatch(self, event):
        pass
