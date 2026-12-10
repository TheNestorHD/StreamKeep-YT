"""Stable release discovery and verified staging; never executes an installer."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler

REPO = "TheNestorHD/StreamKeep-YT"
RELEASES = "https://github.com/" + REPO + "/releases"
API = "https://api.github.com/repos/" + REPO + "/releases/latest"
VERSION_RE = re.compile(r"^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
DIGEST_RE = re.compile(r"^sha256:([a-fA-F0-9]{64})$")
MAX_INSTALLER_BYTES = 1024**3


@dataclass(frozen=True)
class Release:
    version: str
    available: bool
    asset_name: str | None
    digest: str | None
    tag: str | None = None
    size: int | None = None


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
    size = exact[0].get("size") if len(exact) == 1 else None
    if type(size) is not int or not 0 < size <= MAX_INSTALLER_BYTES:
        size = None
    return Release(normalized, version > current_version, name if len(exact) == 1 else None, digest, tag, size)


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


def allowed_download_url(url):
    parsed = urlsplit(url)
    return parsed.scheme == "https" and parsed.netloc.lower() in (
        "github.com", "release-assets.githubusercontent.com",
        "objects.githubusercontent.com", "github-releases.githubusercontent.com")


class ReleaseRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_download_url(newurl):
            raise ValueError("Unexpected installer redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def verify_installer(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    sha = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest() == digest


def stage_installer(release, current, staging_root):
    """Download only an exact stable installer with a mandatory SHA-256 and size.
    The returned file is NOT executed. Existing verified downloads can be reused.
    """
    if not release.available or version_tuple(release.version) <= version_tuple(current):
        raise ValueError("No newer stable release")
    if version_tuple(release.tag) != version_tuple(release.version):
        raise ValueError("Unexpected release tag")
    expected_name = "StreamKeep-YT-" + release.version + "-Setup.exe"
    if release.asset_name != expected_name or not isinstance(release.digest, str) or not re.fullmatch(r"[a-f0-9]{64}", release.digest):
        raise ValueError("Installer has no valid SHA-256 or exact asset name")
    if type(release.size) is not int or not 0 < release.size <= MAX_INSTALLER_BYTES:
        raise ValueError("Invalid or unavailable installer size")
    folder = Path(staging_root) / release.version
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / expected_name
    if verify_installer(target, release.size, release.digest):
        return target
    url = RELEASES + "/download/" + release.tag + "/" + expected_name
    request = Request(url, headers={"User-Agent": "StreamKeep-YT/" + current, "Accept": "application/octet-stream"})
    opener = build_opener(ReleaseRedirects())
    path = None
    try:
        with opener.open(request, timeout=30) as response:
            if not allowed_download_url(response.geturl()):
                raise ValueError("Unexpected installer response URL")
            with tempfile.NamedTemporaryFile(prefix="download-", suffix=".part", dir=folder, delete=False) as file:
                path = Path(file.name)
                sha = hashlib.sha256()
                count = 0
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    count += len(block)
                    if count > release.size:
                        raise ValueError("Installer exceeds expected size")
                    sha.update(block)
                    file.write(block)
                if count != release.size or sha.hexdigest() != release.digest:
                    raise ValueError("Installer size or SHA-256 does not match")
                file.flush()
                os.fsync(file.fileno())
        os.replace(path, target)
        return target
    finally:
        if path is not None:
            path.unlink(missing_ok=True)
