import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

from .backups import Backups
from ..modes import MODES
from ..modes.mouse.bindings import Bindings
from ..paths import BINDINGS, PROFILES
from ..platforms.foreground import Foreground


class Configuration:
    def __init__(self, mode="mouse", gain=3., profile="", bindings=BINDINGS, profiles=PROFILES):
        self.default_mode, self.default_gain = mode, gain
        self.manual = profile
        self.explicit = bool(profile)
        self.auto = not profile
        self.bindings, self.profiles = Path(bindings), Path(profiles)
        self.foreground = Foreground()
        self.last = -1
        self.version = None
        self.error = ""
        try:
            self.load()
        except (ValueError, OSError, TypeError, AttributeError) as error:
            self.config, self.apps = Backups.latest(self)
            self.version = tuple(p.stat().st_mtime_ns if p.exists() else None for p in (self.bindings,self.profiles))
            self.choose()
            self.error = f"Using a valid backup. Restore or correct settings. {error}"

    def restore(self):
        bindings, profiles = Backups.latest(self)
        self.write(self.bindings,bindings)
        self.write(self.profiles,profiles)
        self.load()

    @staticmethod
    def write(path, value):
        with NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
        os.replace(stream.name, path)

    @staticmethod
    def validate(config, profiles):
        if not isinstance(config, dict) or not isinstance(profiles, dict):
            raise ValueError("Expected JSON objects")
        Bindings.load(config)
        for key, item in profiles.items():
            allowed = {"mode","gain","bindings"} | ({"selected"} if key=="*" else set())
            if not key.strip() or not isinstance(item, dict) or item.keys()-allowed:
                raise ValueError("Invalid application profile")
            if "selected" in item and (not isinstance(item["selected"],str) or item["selected"] not in profiles or item["selected"]=="*"):
                raise ValueError("Invalid selected profile.")
            if item.get("mode", "mouse") not in MODES or not 0 < item.get("gain", 3) <= 20:
                raise ValueError("Invalid profile mode or gain")
            Bindings.load(item.get("bindings", config))

    def load(self):
        version = tuple(p.stat().st_mtime_ns for p in (self.bindings, self.profiles))
        if version != self.version:
            config = json.loads(self.bindings.read_text())
            profiles = json.loads(self.profiles.read_text())
            self.validate(config, profiles)
            if self.version is None and not self.explicit and profiles.get("*",{}).get("selected"):
                self.manual = profiles["*"]["selected"]
                self.auto = False
            self.config, self.apps, self.version = config, profiles, version
        self.choose()

    def choose(self):
        self.app = self.foreground.current() if self.auto and self.apps.keys()-{"*"} and not self.manual else ""
        self.profile = self.manual or (self.app if self.app in self.apps else "")
        if self.profile and self.profile not in self.apps:
            self.profile = self.manual = ""
        chosen = self.apps.get(self.profile, {})
        defaults = self.apps.get("*", {})
        self.mode = chosen.get("mode", self.default_mode or defaults.get("mode", "mouse"))
        self.gain = chosen.get("gain", self.default_gain or defaults.get("gain", 3.))
        self.effective = chosen.get("bindings", self.config)
        self.error = ""

    def poll(self, force=False):
        if not force and monotonic()-self.last < .4:
            return False
        self.last = monotonic()
        before = self.mode, self.gain, self.effective, self.profile
        try:
            self.load()
        except (OSError, ValueError, TypeError, AttributeError) as error:
            self.error = str(error)
            return False
        return before != (self.mode, self.gain, self.effective, self.profile)
