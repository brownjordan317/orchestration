from ..commands import CommandMode


class Navigation(CommandMode):
    name = "navigation"
    shortcuts = {
        "2 fingers left": "back",
        "2 fingers right": "forward",
        "3 fingers left": "previous tab",
        "3 fingers right": "next tab",
        "3 fingers up": "page up",
        "3 fingers down": "page down",
    }
