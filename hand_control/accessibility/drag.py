class DragLatch:
    """A long press latches on release. A second press drops without re-clicking."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.latched = self.dropping = False
        self.start = None
        self.lost = None

    def update(self, output, now, enabled, tracked, grace):
        event = dict(output)
        toggle = event.pop("toggle_drag",False)
        if toggle:
            self.latched = not self.latched
            self.start = None
            self.dropping = False
        if not tracked:
            self.lost = now if self.lost is None else self.lost
            if now-self.lost >= grace:
                self.reset()
                event.pop("hold",None)
                return event
        else:
            self.lost = None
        if event.get("hold") == "middle":
            self.reset()
            return event
        held = bool(event.get("hold"))
        if self.dropping:
            self.dropping = held
            event.pop("hold",None)
            return event
        if self.latched:
            if held or event.get("click") or any(k in event for k in ("shortcut","scroll","window","navigate","mac")):
                self.reset()
                self.dropping = held
                return {"feedback":"Dropped"}
            event["hold"] = "left"
            event["feedback"] = "Drag locked"
        elif enabled and held:
            if self.start is None:
                self.start = now
        elif self.start is not None:
            if tracked and now-self.start >= .45 and not any(k in event for k in ("scroll","click","shortcut","window","navigate","mac")):
                self.latched = True
                event["hold"] = "left"
                event["feedback"] = "Drag locked"
            self.start = None
        return event
