from ..commands import CommandMode


class Media(CommandMode):
    name = "media"
    shortcuts = {
        "2 fingers left": "previous track",
        "2 fingers right": "next track",
        "3 fingers left": "mute",
        "3 fingers right": "play pause",
        "3 fingers up": "volume up",
        "3 fingers down": "volume down",
    }
