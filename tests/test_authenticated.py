import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from suite.__main__ import main
from suite.authenticated import Fixture, Session, CONFIG, connected, backend_spec
from suite.docker import Error
from suite.environment import locked
from suite.local import Local, run_local
from suite.release import digest
from suite.report import Report
from suite.runner import run_cloud
from suite.virtual import VirtualMachine


class Tests(unittest.TestCase):
    def test_staging_transport(self):
        lab = Mock()
        lab.execute.return_value = b'200\n{}'
        session = Session(lab, "10.43.1.1")
        path = "/api/cloud/v1/applications/u1-demo/staging"
        session.request("owner", "POST", path, b"abc")
        self.assertEqual(lab.execute.call_args.args, ("/usr/local/bin/client-api", "10.43.1.1", "owner"))
        self.assertEqual(json.loads(lab.execute.call_args.kwargs["data"]),
                         dict(method="POST", path=path, archive="YWJj"))
        for role, method, url, payload in [
                ("unknown", "POST", path, b"abc"), ("owner", "GET", path, b"abc"),
                ("owner", "POST", path, b""), ("owner", "POST", path, b"a"*1000001),
                ("owner", "POST", path+"/other", b"abc")]:
            with self.assertRaises(Error):
                session.request(role, method, url, payload)
        lab.execute.assert_called_once()
        session.request("nonowner", "POST", path+"/validate", dict(private="marker"))
        self.assertNotIn("marker", str(lab.execute.call_args.args))
        self.assertEqual(json.loads(lab.execute.call_args.kwargs["data"])["body"], dict(private="marker"))
        session.lab = None
        with self.assertRaises(Error):
            session.request("owner", "POST", path, b"abc")

    def test_authenticated_dispatch(self):
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home),                 patch("suite.__main__.run_cloud", return_value=7) as run:
            config = Path(home)/"config"
            config.touch(mode=0o600)
            self.assertEqual(main(["cloud", "authenticated", "--config", str(config)]), 7)
            self.assertEqual(run.call_args.args[1:], ("authenticated", str(config)))


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and a retained candidate")
class GuestLive(unittest.TestCase):
    def test_authenticated(self):
        with locked(), TemporaryDirectory() as directory:
            config = Path(directory)/"selection"
            config.touch(mode=0o600)
            candidate = os.environ["LOOMSPAN_CANDIDATE"]
            config.write_text(json.dumps(dict(source="checkout", candidate=candidate)))
            sentinel = Path(directory)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            clusters, keys = set(), set()
            for _ in range(2):
                report = Report()
                print(report.path, flush=True)
                with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                    code = run_cloud(report, "authenticated", config)
                group, = report.data["environments"]
                self.assertEqual(sentinel.read_bytes(), original)
                self.assertEqual(group["cleanup"], "destroyed")
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                self.assertFalse(group["releaseCredit"])
                self.assertNotRegex(report.path.read_text(), r"PRIVATE KEY|Bearer |eyJ[A-Za-z0-9_-]+\.")
                self.assertEqual(code, 0, group["gaps"])
                evidence = {s["scenario"]: s["evidence"] for s in group["steps"]}
                self.assertEqual(evidence["release"]["candidate"], candidate)
                self.assertEqual(evidence["proof"]["owner"], 201)
                self.assertEqual(evidence["followup"]["owner"], 200)
                self.assertEqual(evidence["connection"]["probe"], "console-mtls")
                self.assertGreater(evidence["migrations"]["goose"], 0)
                clusters.add(evidence["cluster"]["cluster"])
                keys.add(evidence["issuer"]["signingKeyFingerprint"])
            self.assertEqual(len(clusters), 2)
            self.assertEqual(len(keys), 2)


class Contracts(unittest.TestCase):
    def setUp(self):
        self.home = TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.work = Path(self.home.name)
        env = patch.dict(os.environ, HOME=self.home.name)
        env.start()
        self.addCleanup(env.stop)
        self.config = self.work/"selection"
        self.config.touch(mode=0o600)
        self.config.write_text('{"source":"checkout"}')

    def test_selection(self):
        archive = self.work/"image"
        archive.touch(mode=0o600)
        pin = dict(path=str(archive), sha256=digest(b""))
        cfg = dict(source="published", archives=dict(engine=pin, backend=pin))
        with patch("suite.local.select") as select, patch("suite.cloud.workflow") as external,                 patch("suite.qualification.qualify") as qualify, patch("suite.local.capacity") as cap:
            cap.side_effect = Error("stop")
            for host, data, expected in [
                    ("amd64", dict(cfg, operator="secret"), "local-only"),
                    ("amd64", dict(source="published"), "offline-oci-archives"),
                    ("amd64", dict(cfg, archives=dict(engine=pin)), "published-oci"),
                    ("amd64", dict(cfg, archives=dict(engine=pin, backend=dict(pin, sha256="x"))),
                     "published-archive"),
                    ("arm64", cfg, "guest-platform"), ("amd64", cfg, "verified")]:
                select.return_value = SimpleNamespace(images=dict(backend="a", engine="b"),
                                                      evidence=dict(host=host))
                self.config.write_text(json.dumps(data))
                report = Report()
                self.assertEqual(run_cloud(report, "authenticated", self.config), 1)
                group, = report.data["environments"]
                self.assertEqual(group["steps"][0]["reason"], expected)
                self.assertFalse(group["releaseCredit"])
                self.assertEqual(group["steps"][-1]["status"], "skipped")
            cap.assert_called_once()
            qualify.assert_not_called()
            external.assert_not_called()

    def test_unavailable_release(self):
        for config, reason in [
                (dict(source="checkout", candidate="a"*32), "release-file-missing"),
                (dict(source="published", bundles={"amd64": {}, "arm64": {}}), "release-format")]:
            self.config.write_text(json.dumps(config))
            report = Report()
            self.assertEqual(run_cloud(report, "authenticated", self.config), 1)
            group, = report.data["environments"]
            self.assertEqual(group["steps"][0]["reason"], reason)
            self.assertEqual(group["steps"][-1]["reason"], "blocked-by-release")
            self.assertEqual(group["cleanup"], "nothing-created")

    def test_import_rejects_an_unexpected_index(self):
        archive = self.work/"image"
        archive.touch(mode=0o600)
        lab = Mock(arch="amd64", work=self.work)
        lab.release.archives = {"engine": archive}
        lab.release.images = {"engine": "engine@sha256:"+"b"*64}
        lab.execute.return_value = b"engine@sha256:wrong type sha256:wrong"
        with patch("suite.local.subprocess.run", return_value=SimpleNamespace(returncode=0)):
            with self.assertRaisesRegex(Error, "oci-index"):
                Local.workloads(lab)

    def test_component_readiness(self):
        spec = backend_spec("image")
        self.assertEqual(spec["securityContext"]["fsGroup"], 10001)
        self.assertEqual(spec["initContainers"][0]["args"], ["--initialize-history"])
        cloud, = spec["containers"]
        self.assertEqual(cloud["imagePullPolicy"], "Never")
        self.assertIn("mode: verify-full", CONFIG)
        self.assertIn("test-issuer.default.svc.cluster.local", CONFIG)
        self.assertIn(dict(name="SSL_CERT_FILE", value="/etc/loomspan/test-issuer/ca.pem"), cloud["env"])
        self.assertEqual({v["secret"]["secretName"] for v in spec["volumes"] if "secret" in v},
                         {"test-issuer", "engine-tls", "console", "postgres", "retention-server-tls",
                          "variable-encryption"})
        lab = Mock(arch="amd64", work=self.work)
        fixture = Fixture(lab)
        with patch("suite.authenticated.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(Error, "fixture-toolchain"):
                fixture.tools()
        for raw in (b"0|t|cloud_applications", b"1|f|cloud_applications", b"1|t|"):
            lab.kube.return_value = raw
            with self.assertRaisesRegex(Error, "migration-schema"):
                fixture.migrations()
        lab.execute.return_value = b"invalid"
        lab.get.return_value = dict(spec=dict(clusterIP="10.43.0.1"))
        with self.assertRaises(Error):
            fixture.jwks()
        engine = dict(metadata=dict(uid="pod"), status=dict(podIP="10.42.0.1"))
        event = (b"INFO Engine Console connected podUID=pod podIP=10.42.0.1 "
                 b"instanceID=00000000-0000-0000-0000-000000000001 compatibilityVersion=1")
        self.assertTrue(connected(event, engine))
        for logs in (b"", event.replace(b"UID=pod", b"UID=old"), event.replace(b".1 ", b".2 "),
                     event+b"\nINFO Engine Console disconnected"):
            with self.assertRaises(Error):
                connected(logs, engine)
        lab.kube.return_value = json.dumps(dict(items=[dict(metadata={}, status=dict(
            conditions=[dict(type="Ready", status="True")], containerStatuses=[dict(restartCount=1)]))]))
        with self.assertRaisesRegex(Error, "unhealthy"):
            fixture.pod("traces")
        lab.get.side_effect = [dict(spec=dict(volumeName="a")),
                               dict(spec=dict(encrypted=False, accessMode="rwo"))]
        with self.assertRaisesRegex(Error, "encrypted-db"):
            Local.verify_volume(lab, "db", "default", "rwo")
        fixture.pod = Mock(return_value=dict(metadata=dict(uid="x"), spec=spec))
        with self.assertRaisesRegex(Error, "mount-db"):
            fixture.mounts()

    def test_engine_manifest(self):
        profile = self.work/"profile"
        profile.write_text('{"DNS":"10.43.0.10"}')
        lab = Mock(profile=profile, node=dict(name="test"))
        lab.start_engine.side_effect = lambda: Local.start_engine(lab)
        lab.release.images = dict(engine="chosen")
        lab.execute.return_value = b"guard"
        lab.get.return_value = dict(spec=dict(nodeName="test", runtimeClassName="loomspan-guard"),
                                    status=dict(containerStatuses=[dict(restartCount=0)]))
        with patch("suite.local.wait"):
            Local.engine_probe(lab, persistent=True)
        args, kwargs = lab.apply.call_args
        self.assertEqual(kwargs["labels"]["app.kubernetes.io/name"], "execution-engine")
        spec = args[2]
        self.assertNotIn("activeDeadlineSeconds", spec)
        self.assertEqual(spec["runtimeClassName"], "loomspan-guard")
        self.assertEqual(spec["volumes"][1]["persistentVolumeClaim"]["claimName"], "traces")
        engine, = spec["containers"]
        self.assertEqual(engine["name"], "execution-engine")
        self.assertEqual(engine["imagePullPolicy"], "Never")
        self.assertEqual(engine["env"][0]["value"], digest(b"guard"))
        self.assertFalse(engine["securityContext"]["allowPrivilegeEscalation"])
        setting = "--loomspan.observability.completion-grace-ttl=5s"
        self.assertNotIn(setting, engine["args"])
        with patch("suite.local.wait"):
            Local.engine_probe(lab, persistent=True, scenario_grace=True)
        self.assertIn(setting, lab.apply.call_args.args[2]["containers"][0]["args"])

    def test_authenticated_proof(self):
        app = dict(applicationId="u1-sales", namespace="u1-sales", existing=False)
        replies = [(401, {}), (401, {}), (201, app), (200, dict(app, existing=True)), (404, {})]
        session = Session(Mock(), "10.43.0.1")
        session.request = Mock(side_effect=replies)
        self.assertEqual(session.proof()["application"], "u1-sales")
        self.assertEqual([c.args[0] for c in session.request.call_args_list],
                         ["missing", "invalid", "owner", "owner", "nonowner"])
        for i, code, body in [(0, 302, {}), (1, 200, {}), (2, 503, {}), (2, 201, {}),
                              (2, 201, dict(app, existing=True)), (3, 201, app),
                              (3, 200, dict(app, existing=True, namespace="other")), (4, 200, {})]:
            session.request.side_effect = replies[:i]+[(code, body)]+replies[i+1:]
            with self.assertRaises(Error):
                session.proof()

    def test_failed_health_or_owner_status_blocks_consumer(self):
        lab = Mock()
        lab.get.return_value = dict(spec=dict(clusterIP="10.43.0.1"))
        fixture = Fixture(lab)
        fixture.application = "u1-sales"
        fixture.instance = "current"
        fixture.observe = Mock(return_value=fixture.instance)
        fixture.fingerprint = "original"
        fixture.jwks = Mock(return_value="changed")
        callback = Mock()
        with self.assertRaisesRegex(Error, "issuer-changed"):
            fixture.followup(callback)
        fixture.jwks.return_value = fixture.fingerprint
        for response in (b'403\n{}', b'200\n{"applicationId":"wrong"}'):
            lab.execute.return_value = response
            with self.assertRaisesRegex(Error, "owner-status"):
                fixture.followup(callback)
        callback.assert_not_called()

    def test_authenticated_lifetime(self):
        from suite.authenticated import STAGES

        sentinel = self.work/"sentinel"
        sentinel.write_text("unrelated")
        release = SimpleNamespace(archives=dict(engine="a", backend="b"),
                                  evidence=dict(host="amd64", candidate="a"*32))
        for fault in (None, "cluster", "setup", "interrupt", "consumer", "report", "cleanup", "incomplete"):
            report = Report()
            captured = []
            events = []
            marker = "Bearer secret-canary"

            def provision(vm):
                vm.begin()
                vm.state["node_image"] = "image"
                events.append("created")

            def destroy(vm):
                events.append("destroyed")
                if fault == "cleanup":
                    raise RuntimeError(marker)
                vm.path.unlink()

            def consumer(session):
                captured.append(session)
                events.append("consumer")
                self.assertTrue(vm.path.exists())
                if fault == "interrupt":
                    raise KeyboardInterrupt(marker)
                if fault == "consumer":
                    raise Error(marker)
                return marker

            def actions(fixture, callback):
                def setup():
                    if fault == "setup":
                        raise Error("issuer-trust")
                    return {}
                fixture.health = Mock()
                fixture.application = "u1-sales"
                fixture.lab.get.return_value = dict(spec=dict(clusterIP="10.43.0.1"))
                fixture.lab.execute.return_value = b'200\n{"applicationId":"u1-sales"}'
                for name in STAGES[:-1]:
                    yield name, setup
                if fault != "incomplete":
                    yield "followup", lambda: fixture.followup(callback)

            vm = VirtualMachine("cloud-"+report.id)
            save = report.save

            def write():
                if fault == "report" and events == ["created"]:
                    events.append("failed-save")
                    raise OSError(marker)
                save()

            with self.subTest(fault=fault), patch("suite.local.baseline", return_value=release),                     patch("suite.local.capacity"), patch("suite.local.cached"),                     patch.object(VirtualMachine, "provision", provision),                     patch.object(VirtualMachine, "verify", return_value=dict(cluster="id", nodes=[])),                     patch.object(VirtualMachine, "destroy", destroy), patch("suite.local.Local") as local,                     patch.object(Fixture, "actions", actions), patch.object(report, "save", write):
                if fault == "cluster":
                    local.side_effect = Error("guest-identity")
                code = run_local(report, self.config, authenticated=True, consumer=consumer)
                self.assertEqual(code, int(fault is not None))
                self.assertEqual(sentinel.read_text(), "unrelated")
                self.assertEqual(events[-1], "destroyed")
                group, = report.data["environments"]
                self.assertEqual(vm.path.exists(), fault == "cleanup")
                if vm.path.exists():
                    self.assertNotIn(marker, vm.path.read_text())
                if fault == "setup":
                    self.assertEqual(group["steps"][-1]["reason"], "blocked-by-tools")
                if fault == "incomplete":
                    self.assertEqual(group["steps"][-1]["reason"], "stage-not-run")
                self.assertNotIn(marker, report.path.read_text())
                self.assertNotIn(marker, str(local.mock_calls))
                if fault == "cluster":
                    self.assertEqual(group["steps"][1]["reason"], "guest-identity")
                    self.assertEqual(group["steps"][2]["reason"], "blocked-by-cluster")
                if fault in ("cluster", "setup", "report", "incomplete"):
                    self.assertFalse(captured)
                else:
                    session, = captured
                    with self.assertRaisesRegex(Error, "session-closed"):
                        session.status()
