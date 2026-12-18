"""Negative prerequisite check on a new, deliberately bare local K3s fixture."""
import json
import os
import subprocess
import unittest
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory

from suite.candidate import select
from suite.docker import ID, check, kube, valid
from suite.environment import Environment, locked


def bare_cluster(release, work):
    env = Environment("installer-" + token_hex(10))
    try:
        env.provision()
        node, = env.verify()["nodes"]
        server = valid(env.server, ID)
        # No host kubeconfig or ambient kubectl. Only this container is reachable.
        proxy = work / "kubectl"
        proxy.write_text("#!/bin/sh\nexec /usr/bin/docker --host=unix:///var/run/docker.sock "
                         "exec -i " + server + ' kubectl --kubeconfig=/etc/rancher/k3s/k3s.yaml "$@"\n')
        proxy.chmod(0o700)
        profile = work / "profile"
        profile.touch(mode=0o600)
        profile.write_text(json.dumps(dict(
            Version=1, Pods="10.42.0.0/16", Services="10.43.0.0/16", DNS="10.43.0.10",
            Nodes={node["name"]: node["uid"]}, Routes=["192.0.2.0/24"], Translations=[],
            Private="192.0.2.1:443", NFS="192.0.2.2:2049", PublicHost="unused.invalid",
            ProbeImage=release.images["backend"])))

        def installer(operation, *flags):
            env.verify()
            return subprocess.run([release.installer, operation, "--context", "default", *flags],
                                  env=dict(PATH=str(work), HOME=str(work),
                                           LOOMSPAN_NETWORK_PROFILE=str(profile)),
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=120)

        def resources():
            return [kube(server, "get", kind, name, "-ojson") for kind, name in (
                ("namespace", "loomspan-management"), ("namespace", "loomspan-engine"),
                ("runtimeclass", "loomspan-guard"))]

        check(installer("prepare").returncode == 0, "prepare")
        first = resources()
        check(first[1]["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"
              and first[2]["handler"] == "loomspan-guard", "guard")
        check(installer("prepare").returncode == 0, "retry")
        before = resources()
        check([obj["metadata"]["uid"] for obj in first] ==
              [obj["metadata"]["uid"] for obj in before], "recreated")
        result = installer("check", "--cluster-issuer", "absent")
        check(result.returncode == 1 and all(marker in result.stdout for marker in (
            b"verified  Guard RuntimeClass", b"missing  Traefik deployment",
            b"missing  Longhorn CSI driver", b"missing  cert-manager Certificate API",
            b"unverified  IPv4 inventory")), "missing-prerequisites")
        check(resources() == before, "check-modified-resources")
    finally:
        if env.created and env.path.exists():
            Environment(env.name).destroy()


@unittest.skipUnless(os.getenv("LOOMSPAN_LIVE") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires disposable Docker opt-in and an explicit candidate")
class InstallerLive(unittest.TestCase):
    def test_prepare_and_blocked_check(self):
        with locked(), TemporaryDirectory() as path:
            work = Path(path)
            release = select(dict(source="checkout", candidate=os.environ["LOOMSPAN_CANDIDATE"]), work)
            bare_cluster(release, work)
