from time import sleep


class MacShortcuts:
    """Send a complete Control-arrow chord for Mission Control shortcuts."""

    ARROWS = {"left": 123, "right": 124, "down": 125, "up": 126}

    @classmethod
    def send(cls, direction):
        import Quartz as q

        code = cls.ARROWS[direction]
        source = q.CGEventSourceCreate(q.kCGEventSourceStatePrivate)
        control = q.kCGEventFlagMaskControl
        for key, down, flags in ((59, True, control), (code, True, control),
                                 (code, False, control), (59, False, 0)):
            event = q.CGEventCreateKeyboardEvent(source, key, down)
            q.CGEventSetFlags(event, flags | (q.CGEventGetFlags(event) if key == code else 0))
            q.CGEventPost(q.kCGHIDEventTap, event)
            if down:
                sleep(.025)
