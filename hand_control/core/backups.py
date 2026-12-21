import json
from pathlib import Path
from datetime import datetime


class Backups:
    @staticmethod
    def folder(path):
        return Path(path).parent/".history"

    @classmethod
    def save(cls, config):
        folder = cls.folder(config.bindings)
        folder.mkdir(exist_ok=True,mode=0o700)
        target = folder/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".json")
        config.write(target,{"bindings":config.config,"profiles":config.apps})
        for stale in sorted(folder.glob("????????-??????-??????.json"))[:-12]:
            stale.unlink()

    @classmethod
    def latest(cls, config):
        for path in sorted(cls.folder(config.bindings).glob("????????-??????-??????.json"),reverse=True):
            try:
                data = json.loads(path.read_text())
                config.validate(data["bindings"],data["profiles"])
                return data["bindings"], data["profiles"]
            except (ValueError,TypeError,KeyError,OSError,AttributeError):
                continue
        raise ValueError("No valid backup available yet.")
