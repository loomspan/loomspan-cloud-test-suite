#!/usr/bin/python3 -I
"""Private kubectl pass-through copied into a single guest's working directory."""
import json
import os
import signal
import subprocess
import sys
from pathlib import Path


def forward():
    work = Path(__file__).parent
    args = [str(work/"forward"), *sys.argv[1:]]
    if sys.argv[3:6] not in (["create", "-f", "-"], ["replace", "-f", "-"]):
        os.execv(args[0], args)
    data = sys.stdin.buffer.read()
    result = subprocess.run(args, input=data, capture_output=True)
    case = os.environ["SUITE_CASE"]
    obj = json.loads(data)
    key = obj["kind"], obj["metadata"]["name"]
    if obj["metadata"].get("namespace") == "loomspan-management":
        if (case == "storage" and key == ("PersistentVolumeClaim", "loomspan-history")
                and result.returncode == 1):
            with (work/"denial").open("xb") as stream:
                stream.write(result.stderr)
        if not result.returncode and (
                case == "partial" and key == ("Secret", "loomspan-variable-encryption-key")
                or case == "interrupted" and key == ("ConfigMap", "loomspan-storage-state")
                and len(json.loads(obj["data"]["bootstrap.json"])["Entries"] or []) == 2):
            # Withhold the real response until the PTY supervisor kills the group.
            (work/"checkpoint").touch(mode=0o600, exist_ok=False)
            signal.pause()
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    sys.exit(result.returncode)


if __name__ == "__main__":
    os.umask(0o077)
    forward()
