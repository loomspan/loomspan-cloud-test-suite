"""Offline isolation checks and the opt-in guest coexistence rehearsal."""
import json
import os
import unittest
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from suite import fixtures
from suite.cloud import process
from suite.docker import Error, Missing, docker
from suite.environment import Environment, locked
from suite.local import Local, baseline, run_local
from suite.report import Report
from suite.virtual import VirtualMachine, capacity


class LocalTests(unittest.TestCase):
    def test_isolated_receiver_correlation(self):
        from suite.guest_checks import sockets
        from unittest.mock import Mock
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.guest_checks.subprocess.run"), \
                patch("suite.guest_checks.fingerprint", return_value="a"*64), \
                patch("suite.guest_checks.wait"):
            work = Path(home)
            (work/"fixture").write_bytes(b"fixture")
            for result in ("timeout", "dead", "delivery", "connected", "restarted", "unknown"):
                with self.subTest(result=result):
                    report = Report()
                    lab = Mock(work=work, node={"name": "test"})
                    status = dict(nodeInfo=dict(architecture="amd64", kernelVersion="6",
                                  containerRuntimeVersion="containerd"), podIP="10.42.0.3",
                                  containerStatuses=[dict(restartCount=int(result == "restarted"))])
                    lab.get.return_value = dict(status=status)
                    logs, clients = [], []

                    def kube(*args, **kwargs):
                        if "logs" in args:
                            return "\n".join(logs).encode()
                        if "cat" in args:
                            return b"a"*64
                        if "/bin-test/test" not in args:
                            return b""
                        protocol, addr, nonce = args[-3:]
                        clients.append(args[4])
                        if "protected" in args and result != "delivery":
                            return b"timeout" if result == "restarted" else result.encode()
                        if result == "dead":
                            return b"unknown"
                        logs.append(" ".join((protocol, addr.split(":")[1], nonce)))
                        return b"timeout" if result == "delivery" and "protected" in args else b"echo"

                    lab.kube.side_effect = kube
                    if result == "timeout":
                        sockets(lab, report)
                        self.assertEqual(clients, ["control", "protected", "control"]*4)
                    else:
                        with self.assertRaises(Error):
                            sockets(lab, report)
                        if result in ("connected", "delivery"):
                            self.assertIn("incident", json.loads(report.path.read_text()))
                            self.assertEqual(clients, ["control", "protected"])
                        else:
                            self.assertNotIn("incident", report.data)
                            self.assertEqual(report.data["fixture"]["attempts"][0]["status"],
                                             "inconclusive")

    def test_no_target_or_operator(self):
        with patch("suite.local.select") as select:
            for key in ("operator", "kubeconfig", "server", "node", "context", "profile",
                        "publicControl", "archives"):
                with self.assertRaises(Error):
                    baseline(dict(source="checkout", **{key: "any"}), Path("."))
            select.assert_not_called()

    def test_published_archives_are_independently_pinned(self):
        with TemporaryDirectory() as directory, patch("suite.local.select") as select:
            work = Path(directory)
            path = work/"image.tar"
            path.touch(mode=0o600)
            select.return_value = SimpleNamespace(images={"engine": "a", "backend": "b"}, evidence={})
            pin = dict(path=str(path), sha256="0"*64)
            cfg = dict(source="published", archives=dict(backend=pin, engine=pin))
            with self.assertRaisesRegex(Error, "published-archive"):
                baseline(cfg, work)
            import hashlib
            pin["sha256"] = hashlib.sha256(b"").hexdigest()
            self.assertEqual(baseline(cfg, work).archives, dict(backend=path, engine=path))

    def test_public_probe_diagnostics_are_allowlisted(self):
        with patch("suite.cloud.subprocess.run") as invoke:
            invoke.return_value.returncode = 1
            invoke.return_value.stderr = b"node lab guarded probe: public HTTPS check failed\n"
            with self.assertRaisesRegex(Missing, "node lab guarded probe: public HTTPS check failed"):
                process([], {}, probe_nodes=["lab"])
            invoke.return_value.stderr += b"secret-canary"
            with self.assertRaisesRegex(Error, "^command-failed$"):
                process([], {}, probe_nodes=["lab"])

    def test_docker_with_insufficient_cpu_rejected_before_creation(self):
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.virtual.docker", return_value=b'{"Architecture":"x86_64","NCPU":4}') as cmd:
            vm = VirtualMachine("test")
            with self.assertRaisesRegex(Missing, "x86-kvm-cpu"):
                vm.provision()
            self.assertFalse(vm.created)
            self.assertFalse(vm.path.exists())
            cmd.assert_called_once_with("info", "--format", "{{json .}}")

    @patch("suite.virtual.docker")
    def test_low_memory_disk_or_missing_device(self, cmd):
        cmd.return_value = b'{"Architecture":"x86_64","NCPU":8,"MemTotal":17000000000}'
        with patch.object(Path, "read_text", return_value="MemAvailable: 1000 kB"):
            with self.assertRaisesRegex(Missing, "guest-memory"):
                capacity()
        with patch.object(Path, "read_text", return_value="MemAvailable: 10000000 kB"), \
                patch("suite.virtual.shutil.disk_usage") as usage, patch.object(Path, "is_char_device",
                                                                            return_value=False):
            usage.return_value.free = 100
            with self.assertRaisesRegex(Missing, "guest-disk"):
                capacity()
            usage.return_value.free = 50*1024**3
            with self.assertRaisesRegex(Missing, "kvm-device"):
                capacity()

    def test_isolation_precedes_kubectl(self):
        vm = object.__new__(VirtualMachine)
        vm.state = dict(scope="suite", server="id", resources=[dict(id="id")], node_image="image")
        with patch("suite.virtual.resource", return_value=dict(HostConfig=dict(NetworkMode="host"))), \
                patch.object(vm, "observe_guest") as observe:
            with self.assertRaisesRegex(Error, "guest-isolation"):
                vm.verify()
            observe.assert_not_called()

    def test_interruption_preserves_safe_report_and_cleans_up(self):
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local.baseline", return_value=SimpleNamespace(evidence={})), \
                patch("suite.local.capacity"), patch("suite.local.cached"), \
                patch.object(VirtualMachine, "provision", autospec=True) as provision:
            def interrupt(vm):
                vm.begin()
                raise RuntimeError("secret-canary")
            provision.side_effect = interrupt
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            cfg.write_text("{}")
            report = Report()
            self.assertEqual(run_local(report, cfg), 1)
            self.assertNotIn("secret-canary", report.path.read_text())
            group, = report.data["environments"]
            self.assertEqual(group["cleanup"], "destroyed")
            self.assertEqual(group["steps"][1]["status"], "fail")
            self.assertFalse(VirtualMachine(group["name"]).path.exists())

    def test_guest_image_cleanup_is_scoped_and_retryable(self):
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.environment.docker") as cmd:
            vm = VirtualMachine("guest")
            vm.begin()
            image = vm.state["node_image"] = "sha256:"+"c"*64
            details = dict(Config=dict(Labels={"loomspan.suite": "other"}), RepoTags=[], RepoDigests=[])
            cmd.side_effect = [image.encode(), json.dumps([details]).encode()]
            with self.assertRaisesRegex(Error, "image-ownership"):
                vm.destroy()
            self.assertEqual(cmd.call_count, 2)
            self.assertTrue(vm.path.exists())
            details["Config"]["Labels"]["loomspan.suite"] = vm.state["scope"]
            cmd.side_effect = [image.encode(), json.dumps([details]).encode(), b""]
            vm.destroy()
            cmd.assert_called_with("image", "rm", "--no-prune", image)
            self.assertFalse(vm.path.exists())

    def test_negative_preflight_requires_exact_node_and_path(self):
        lab = object.__new__(Local)
        lab.node = dict(name="loomspan-lab")
        lab.resources = lambda: []
        for message in (b"node other control probe: DNS check failed",
                        b"node loomspan-lab control probe: NFS check failed"):
            lab.installer = lambda *args: SimpleNamespace(returncode=1, stderr=message)
            with self.assertRaisesRegex(Error, "unexpected-preflight"):
                lab.offline_preflight()


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires a candidate, KVM and disposable Docker opt-in")
class GuestLive(unittest.TestCase):
    def test_coexistence(self):
        with locked(), TemporaryDirectory() as directory:
            work = Path(directory)
            config = work/"local.json"
            config.touch(mode=0o600)
            config.write_text(json.dumps(dict(source="checkout", candidate=os.environ["LOOMSPAN_CANDIDATE"])))
            developer = Environment("sentinel-"+token_hex(8))
            try:
                developer.provision()
                fixtures.install(developer)

                def observe():
                    return (developer.verify(), developer.path.read_bytes(),
                            docker("exec", developer.server, "cat", "/etc/hosts", "/etc/resolv.conf",
                                   "/etc/rancher/k3s/k3s.yaml"),
                            docker("port", developer.server))

                before = observe()
                sentinel = work/"kubeconfig"
                sentinel.write_bytes(os.urandom(32))
                original = sentinel.read_bytes()
                report = Report()
                with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                    from suite.runner import run_cloud
                    print(report.path, flush=True)
                    self.assertEqual(run_cloud(report, "qualify", config), 1)
                    self.assertEqual(len(report.data["gates"]), 6)
                    self.assertEqual(len(report.data["fixture"]["attempts"]), 4)
                    for row in report.data["fixture"]["attempts"]:
                        self.assertEqual(row["status"], "pass")
                        self.assertEqual(row["capture"], "complete")
                        self.assertTrue(row["before"]["received"] and row["after"]["received"])
                        self.assertFalse(row["protected"]["received"])
                    self.assertNotIn("incident", report.data)
                self.assertEqual(before, observe())
                self.assertEqual(original, sentinel.read_bytes())
                group, = report.data["environments"]
                self.assertEqual(group["cleanup"], "destroyed")
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                steps = {s["scenario"]: s for s in group["steps"]}
                self.assertNotEqual(steps["cluster"]["evidence"]["cluster"], before[0]["cluster"])
                self.assertEqual(group["gaps"], ["auth", "public-control", "verify-nodes",
                                                "initialize", "smoke"])
            finally:
                if developer.created:
                    developer.destroy()
