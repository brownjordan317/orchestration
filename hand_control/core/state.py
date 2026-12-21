from enum import Enum


class State(str, Enum):
    IDLE = "Idle"
    POINT = "Pointing"
    CLICK = "Clicking"
    DRAG = "Dragging"
    SCROLL = "Scrolling"
    SWIPE = "Swiping"
    GAP = "Occluded"
    LIFT = "Lifted"
    COMMAND = "Command"


class StateManager:
    """Single output gate. Each state owns a mutually exclusive action set."""

    ALLOWED = {
        State.IDLE: (), State.LIFT: ("lifted",), State.POINT: ("move", "key_hold"),
        State.CLICK: ("click",), State.DRAG: ("hold", "move"),
        State.SCROLL: ("scroll",), State.SWIPE: ("navigate", "mac", "window"),
        State.GAP: ("hold","key_hold"), State.COMMAND: ("shortcut","toggle_drag","key_hold")
    }

    # Captured gestures must end before an unrelated command can take over.
    # A pending click can become a drag or a two-hand scroll.
    NEXT = {
        State.CLICK: {State.CLICK, State.DRAG, State.SCROLL, State.IDLE, State.LIFT, State.GAP, State.COMMAND},
        State.DRAG: {State.DRAG, State.GAP, State.IDLE, State.LIFT},
        State.SCROLL: {State.SCROLL, State.GAP, State.IDLE, State.LIFT},
    }

    def __init__(self):
        self.state = State.IDLE
        self.previous = State.IDLE
        self.holding = False

    def resolve(self, mode, hands, event):
        self.previous = self.state
        fingers = getattr(getattr(mode, "pad", None), "fingers", ())
        if getattr(getattr(mode, "gap", None), "since", None) is not None:
            state = State.GAP
        elif getattr(mode, "scrolling", False) or "scroll" in event:
            state = State.SCROLL
        elif "hold" in event:
            state = State.DRAG
        elif "click" in event or getattr(mode, "combo", ()):
            state = State.CLICK
        elif "lifted" in event:
            state = State.LIFT
        elif "move" in event:
            state = State.POINT
        elif any(k in event for k in self.ALLOWED[State.SWIPE]):
            state = State.SWIPE
        elif getattr(getattr(mode, "custom", None), "active", None):
            state = State.COMMAND
        elif "shortcut" in event or getattr(mode, "transform", None) or getattr(mode, "wheel", None):
            state = State.COMMAND
        elif len(fingers) in (2, 3, 4):
            state = State.SWIPE
        elif len(fingers) == 1:
            state = State.POINT
        else:
            state = State.IDLE
        if not hands and state != State.GAP:
            state = State.IDLE
        allowed = self.NEXT.get(self.previous)
        if allowed is not None and state not in allowed:
            state = State.IDLE
        result = {k: event[k] for k in self.ALLOWED[state] if k in event}
        if state == State.GAP and not self.holding and "key_hold" not in result:
            result.clear()
        if self.holding and state not in (State.DRAG, State.GAP):
            result.clear()  # Only a release may cross the drag boundary.
        self.state = state
        self.holding = "hold" in result
        return result
