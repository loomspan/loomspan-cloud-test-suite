"""Local Docker only. No command streams are diagnostics."""
import json
import os
import re
import subprocess
import time

K3S = "rancher/k3s:v1.37.3-k3s1"
PAUSE = "rancher/mirrored-pause:3.6"
LABEL = "loomspan.suite"
ID = "[a-f0-9]{64}"
UID = "[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}"


class Error(Exception):
    """Only literal, non-sensitive reason codes."""


class Missing(Error):
    pass


def check(condition, reason="identity-mismatch"):
    if not condition:
        raise Error(reason)


def valid(value, pattern):
    check(re.fullmatch(pattern, value))
    return value


def docker(*args, data=b"", token=None, timeout=60):
    env = {k: v for k, v in os.environ.items() if not k.startswith("DOCKER_")}
    if token:
        env["K3S_TOKEN"] = token
    try:
        result = subprocess.run(["docker", "--host=unix:///var/run/docker.sock", *args],
                                input=data, capture_output=True, env=env, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        raise Error("docker-unavailable") from None
    check(result.returncode == 0, "command-failed")
    return result.stdout


def preflight():
    for args, reason in [(("version",), "docker-unavailable"),
                         (("image", "inspect", K3S), "k3s-image"),
                         (("image", "inspect", PAUSE), "pause-image")]:
        try:
            docker(*args)
        except Error:
            raise Missing(reason) from None


def kube(server, *args, body=None):
    data = json.dumps(body).encode() if body else b""
    raw = docker("exec", "-i", valid(server, ID), "kubectl",
                 "--kubeconfig=/etc/rancher/k3s/k3s.yaml", "--request-timeout=20s",
                 "-n", "default", *args, data=data)
    return json.loads(raw) if raw.strip() else None


def wait(probe, reason):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            if probe():
                return
        except Error:
            pass
        time.sleep(2)
    raise Error(reason)


def ready(obj):
    return not obj["metadata"].get("deletionTimestamp") and any(
        c["type"] == "Ready" and c["status"] == "True"
        for c in obj["status"].get("conditions", []))


def observe(server):
    namespace = kube(server, "get", "namespace", "kube-system", "-ojson")
    nodes = []
    for node in kube(server, "get", "nodes", "-ojson")["items"]:
        check(ready(node), "node-unready")
        meta = node["metadata"]
        nodes.append(dict(name=valid(meta["name"], "[a-z0-9][a-z0-9.-]{0,62}"),
                          uid=valid(meta["uid"], UID),
                          role="server" if "node-role.kubernetes.io/control-plane"
                          in meta["labels"] else "worker",
                          version=valid(node["status"]["nodeInfo"]["kubeletVersion"],
                                        r"v\d+\.\d+\.\d+\+k3s\d+")))
    check(len(nodes) == len({n["uid"] for n in nodes}) == len({n["name"] for n in nodes}))
    check(sum(n["role"] == "server" for n in nodes) == 1)
    return dict(cluster=valid(namespace["metadata"]["uid"], UID),
                nodes=sorted(nodes, key=lambda n: (n["role"], n["name"])))
