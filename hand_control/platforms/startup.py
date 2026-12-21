import os
import plistlib
from pathlib import Path
import sys
from ..paths import ROOT


class Startup:
    """Install a user-selected login entry. Start with camera and input off."""

    @staticmethod
    def path():
        if sys.platform == "darwin":
            return Path.home()/"Library/LaunchAgents/local.handcontrol.dashboard.plist"
        return Path(os.getenv("XDG_CONFIG_HOME", Path.home()/".config"))/"autostart/hand-control.desktop"

    @classmethod
    def set_enabled(cls, enabled, engine):
        path = cls.path()
        if not enabled:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True,exist_ok=True)
        args = [sys.executable,"-m","hand_control","--dashboard","--engine",engine]
        if sys.platform == "darwin":
            path.write_bytes(plistlib.dumps({"Label":"local.handcontrol.dashboard","ProgramArguments":args,
                                            "WorkingDirectory":str(ROOT),"RunAtLoad":True}))
        elif sys.platform.startswith("linux"):
            command = " ".join('"'+a.replace('"','\\"').replace('%','%%')+'"' for a in args)
            path.write_text(f"[Desktop Entry]\nName=Hand Control\nType=Application\nPath={ROOT}\nExec={command}\n")
        else:
            raise OSError("Login entries are supported on macOS and Linux.")
