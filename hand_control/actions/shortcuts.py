from contextlib import ExitStack
from string import ascii_lowercase, digits

from .rotation import Rotation


class Shortcuts:
    """Allowlisted commands shared by the desktop and virtual keyboard backends."""

    MAC = {
        "undo": ("cmd","z"),
        "previous app": ("cmd", "shift", "tab"), "next app": ("cmd", "tab"),
        "show desktop": ("f11",), "zoom in": ("cmd", "="), "zoom out": ("cmd", "-"),
        "back": ("cmd", "["), "forward": ("cmd", "]"),
    }
    KEYS = {
        "undo": ("ctrl","z"),
        "previous app": ("alt", "shift", "tab"), "next app": ("alt", "tab"),
        "show desktop": ("cmd", "d"), "zoom in": ("ctrl", "="), "zoom out": ("ctrl", "-"),
        "previous track": ("media_previous",), "next track": ("media_next",),
        "play pause": ("media_play_pause",), "mute": ("media_volume_mute",),
        "volume up": ("media_volume_up",), "volume down": ("media_volume_down",),
        "previous slide": ("left",), "next slide": ("right",),
        "first slide": ("home",), "last slide": ("end",),
        "start slides": ("f5",), "end slides": ("esc",),
        "back": ("alt", "left"), "forward": ("alt", "right"),
        "previous tab": ("ctrl", "shift", "tab"), "next tab": ("ctrl", "tab"),
        "page up": ("page_up",), "page down": ("page_down",)
    }
    COMMANDS = (*KEYS, *Rotation.ACTIONS)
    LINUX = dict(zip(
        "media_previous media_next media_play_pause media_volume_mute media_volume_up media_volume_down "
        "left right home end f5 esc alt ctrl shift tab page_up page_down".split(),
        "PREVIOUSSONG NEXTSONG PLAYPAUSE MUTE VOLUMEUP VOLUMEDOWN LEFT RIGHT HOME END F5 ESC LEFTALT LEFTCTRL LEFTSHIFT TAB PAGEUP PAGEDOWN".split()))

    LINUX.update({"z":"Z","cmd": "LEFTMETA", "d": "D", "=": "EQUAL", "-": "MINUS",
                  "[": "LEFTBRACE", "]": "RIGHTBRACE"})

    LINUX.update({key: key.upper() for key in ascii_lowercase + digits})
    LINUX.update({"up":"UP", "down":"DOWN", "num4":"KP4", "num6":"KP6"})

    @classmethod
    def desktop(cls, keyboard, keys, command, mac, rotation_keys=None):
        if command in Rotation.ACTIONS:
            if not rotation_keys:
                return
            chord = rotation_keys
        else:
            chord = cls.MAC.get(command, cls.KEYS[command]) if mac else cls.KEYS[command]
        sequence = []
        for name in chord:
            if name in ("num4", "num6"):
                from pynput.keyboard import KeyCode
                codes = {"num4": 0x56, "num6": 0x58} if mac else {"num4": 0xffb4, "num6": 0xffb6}
                sequence.append(KeyCode.from_vk(codes[name]))
            else:
                sequence.append(name if len(name) == 1 else keys[name])
        with ExitStack() as stack:
            for key in sequence[:-1]:
                stack.enter_context(keyboard.pressed(key))
            keyboard.tap(sequence[-1])

    @classmethod
    def linux(cls, device, codes, command, rotation_keys=None):
        chord = rotation_keys if command in Rotation.ACTIONS else cls.KEYS[command]
        if not chord:
            return
        keys = [getattr(codes, "KEY_"+cls.LINUX[name]) for name in chord]
        pressed = []
        try:
            for key in keys:
                device.write(codes.EV_KEY, key, 1)
                pressed.append(key)
                device.syn()
        finally:
            for key in reversed(pressed):
                device.write(codes.EV_KEY, key, 0)
                device.syn()
