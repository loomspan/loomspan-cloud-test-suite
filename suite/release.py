"""Authenticate archives before parsing or executing their contents."""
import hashlib
import json
import os
import platform
import subprocess
import tarfile
from pathlib import Path

from .docker import ID, Missing, check, valid


def private(name):
    path = Path(name)
    check(path.is_absolute() and not path.is_symlink() and path.is_file()
          and path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077,
          "unsafe-input")
    return path


def require(value, reason):
    if not value:
        raise Missing(reason)
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack(pin, version, arch, dest):
    top = f"loomspan-installer-{version}-linux-{arch}"
    path = Path(pin["archive"])
    check(path.name == top + ".tar.gz" and path.is_absolute(), "archive-name")
    raw = path.read_bytes()
    sha = digest(raw)
    check(sha == pin["sha256"] and Path(str(path)+".sha256").read_text().split()
          == [sha, path.name], "archive-checksum")
    import io
    dest.mkdir(mode=0o700)
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive:
            parts = member.name.split("/")
            check(parts[0] == top and member.name not in seen
                  and not set(parts) & {"", ".", ".."}
                  and (member.isfile() or member.isdir()), "archive-layout")
            seen.add(member.name)
            if member.isdir():
                continue
            path = dest.joinpath(*parts[1:])
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(archive.extractfile(member).read())
    for name in ("loomspan-guard", "loomspan-installer"):
        path = dest / name
        header = path.read_bytes()[:20]
        check(header[:6] == b"\x7fELF\x02\x01" and
              int.from_bytes(header[18:], "little") == {"amd64": 62, "arm64": 183}[arch],
              "binary-architecture")
        path.chmod(0o700)
    guard = digest((dest / "loomspan-guard").read_bytes())
    check((dest / "loomspan-guard.sha256").read_text().split()
          == [guard, "loomspan-guard"], "guard-checksum")
    manifest = json.loads((dest / "workload-images.json").read_bytes())
    check(manifest["schemaVersion"] == 1 and manifest["cloudVersion"] == version,
          "manifest-version")
    images = {}
    for role, repo in [("backend", "management-backend"), ("engine", "execution-engine")]:
        images[role] = valid(manifest[role], r"ghcr\.io/loomspan/loomspan-" + repo + "@sha256:" + ID)
    check(images["engine"][-64:] != images["backend"][-64:], "image-collision")
    return dict(archive=sha, guard=guard), images


class Release:
    def __init__(self, config, root):
        pins = require(config.get("bundles"), "release")
        host = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine())
        require(platform.system() == "Linux" and host in pins, "linux-host-bundle")
        version = valid(config["version"], r"v?\d+\.\d+\.\d+[-.a-zA-Z0-9+]*")
        self.root = root
        self.directory = root / host
        self.installer = self.directory / "loomspan-installer"
        self.bundles = {}
        self.images = None
        for arch, pin in pins.items():
            check(arch in ("amd64", "arm64"), "architecture")
            self.bundles[arch], images = unpack(pin, version, arch, root / arch)
            check(self.images in (None, images), "mixed-manifest")
            self.images = images
        result = subprocess.run([self.installer, "--version"], capture_output=True,
                                stdin=subprocess.DEVNULL, timeout=15, env={"PATH": os.defpath})
        check(result.returncode == 0 and result.stdout.decode().strip() == version,
              "installer-version")
        self.evidence = dict(version=version, host=host, bundles=self.bundles, images=self.images)
