from ..commands import CommandMode


class Presentation(CommandMode):
    name = "presentation"
    shortcuts = {
        "2 fingers left": "previous slide",
        "2 fingers right": "next slide",
        "3 fingers left": "first slide",
        "3 fingers right": "last slide",
        "3 fingers up": "start slides",
        "3 fingers down": "end slides",
    }
