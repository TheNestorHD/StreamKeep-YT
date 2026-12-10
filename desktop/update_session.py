"""Window-state handoff contract for the independent future installer helper."""
from dataclasses import asdict, dataclass
import json
import os
import re
import tempfile

MODES = {"normal", "maximized", "minimized", "tray"}
TABS = {"Canales", "Grabaciones", "Configuración", "Registro", "Acerca de"}
GEOMETRY = re.compile(r"^[1-9]\d{0,4}x[1-9]\d{0,4}[+-]\d{1,5}[+-]\d{1,5}$")


@dataclass(frozen=True)
class WindowSnapshot:
    mode: str
    monitoring: bool
    geometry: str
    tab: str

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict) or data.get("mode") not in MODES or type(data.get("monitoring")) is not bool:
            raise ValueError("Invalid window snapshot")
        geometry = data.get("geometry")
        tab = data.get("tab")
        return cls(data["mode"], data["monitoring"],
                   geometry if isinstance(geometry, str) and GEOMETRY.fullmatch(geometry) else "",
                   tab if isinstance(tab, str) and tab in TABS else "Canales")


@dataclass(frozen=True)
class UpdateResult:
    version: str
    snapshot: WindowSnapshot
    restored: bool = False
    acknowledged: bool = False


def write_result(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dict(asdict(result), success=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temp = stream.name
            json.dump(data, stream, ensure_ascii=False)
        os.replace(temp, path)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


def read_result(path, current_version):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(data, dict) or data.get("success") is not True
                or data.get("version") != current_version
                or data.get("acknowledged") is True):
            return None
        return UpdateResult(current_version, WindowSnapshot.parse(data.get("snapshot")),
                            data.get("restored") is True)
    except (OSError, ValueError, TypeError):
        return None


def mark_restored(path, result):
    write_result(path, UpdateResult(result.version, result.snapshot, restored=True))


def acknowledge_result(path, result):
    write_result(path, UpdateResult(result.version, result.snapshot, restored=True, acknowledged=True))
