import json
import os
from pathlib import Path
import sys


def app_dir():
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "OrbAssistant"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "orb-assistant-desktop"


def config_path():
    return app_dir() / "settings.json"


def load():
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(data):
    directory = app_dir()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = directory / "settings.json.tmp"
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    if os.name != "nt":
        temp.chmod(0o600)
    temp.replace(config_path())
