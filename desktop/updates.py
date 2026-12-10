"""Read-only stable release discovery. Does not download or execute installers."""
from dataclasses import dataclass
import json
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO = "TheNestorHD/StreamKeep-YT"
RELEASES = "https://github.com/" + REPO + "/releases"
API = "https://api.github.com/repos/" + REPO + "/releases/latest"
VERSION_RE = re.compile(r"^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
DIGEST_RE = re.compile(r"^sha256:([a-fA-F0-9]{64})$")


@dataclass(frozen=True)
class Release:
    version: str
    available: bool
    asset_name: str | None
    digest: str | None


def version_tuple(value):
    match = VERSION_RE.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Invalid stable semantic version")
    return tuple(map(int, match.groups()))


def parse_release(data, current):
    if not isinstance(data, dict) or data.get("draft") is not False or data.get("prerelease") is not False:
        return None
    tag = data.get("tag_name")
    try:
        version = version_tuple(tag)
    except ValueError:
        return None
    current_version = version_tuple(current)
    normalized = ".".join(map(str, version))
    name = "StreamKeep-YT-" + normalized + "-Setup.exe"
    assets = data.get("assets", [])
    exact = [a for a in assets if isinstance(a, dict) and a.get("name") == name] if isinstance(assets, list) else []
    digest = None
    if len(exact) == 1:
        raw = exact[0].get("digest")
        match = DIGEST_RE.fullmatch(raw) if isinstance(raw, str) else None
        if match:
            digest = match.group(1).lower()
    return Release(normalized, version > current_version, name if len(exact) == 1 else None, digest)


def check_latest(current):
    request = Request(API, headers={"User-Agent": "StreamKeep-YT/" + current,
                      "Accept": "application/vnd.github+json"})
    try:
        with urlopen(request, timeout=12) as response:
            payload = response.read(2_000_001)
            if len(payload) > 2_000_000:
                raise ValueError("Release response too large")
    except HTTPError as error:
        if error.code == 404:
            return None
        raise
    return parse_release(json.loads(payload), current)
