import copy
import json
import os
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from suite.__main__ import main
from suite.candidate import ARCHES, candidate_dir, file_digest
from suite.docker import Error
from suite.environment import locked, root, save
from suite.local import HOST, Local, run_local
from suite.local_images import put
from suite.local_upgrade import REVIEWED, UpgradeFixture, compare_transition, compatible, load_pair
from suite.release import digest
from suite.report import Report
from suite.runner import run_cloud
from suite.virtual import VirtualMachine

CONFIG = dict(source="checkout", candidate="a"*32, upgrade="b"*32)


def synthetic(run, commit):
    directory = candidate_dir(run)
    images = directory/"images"
    images.mkdir(parents=True)
    receipt = dict(cloudVersion="1.0.0", frameworkCommit="c"*40)
    refs = {}
    for role, repo in (("backend", "loomspan-management-backend"), ("engine", "loomspan-execution-engine")):
        archive = images/(repo+".oci.tar")
        with tarfile.open(archive, "w") as out:
            def blob(value):
                data = json.dumps(value).encode()
                put(out, "blobs/sha256/"+digest(data), data)
                return dict(size=len(data), digest="sha256:"+digest(data))

            layer = blob(run if role == "backend" else "shared-engine")
            platform = dict(os="linux", architecture="amd64")
            config = blob(dict(**platform, rootfs=dict(diff_ids=[layer["digest"]]), config={}))
            manifest = blob(dict(config=config, layers=[layer]))
            index = blob(dict(manifests=[dict(manifest, platform=platform)]))
            put(out, "index.json", json.dumps(dict(manifests=[index])).encode())
        refs[role] = "ghcr.io/loomspan/"+repo+"@"+index["digest"]
        receipt[role] = dict(reference=refs[role], indexDigest=index["digest"], archive=archive.name,
                             archiveSha256=file_digest(archive), platforms={"linux/"+arch: dict(
                                 manifestDigest=manifest["digest"], configDigest=config["digest"],
                                 payloadSha256=layer["digest"][7:]) for arch in ARCHES})
    save(images/"workload-images.json", receipt)
    bundles = {}
    for arch in ARCHES:
        name = "loomspan-installer-1.0.0-linux-"+arch
        path = directory/(name+".tar.gz")
        binary = b"\x7fELF\x02\x01"+bytes(12)+bytes([62 if arch == "amd64" else 183, 0])
        with tarfile.open(path, "w:gz") as out:
            put(out, name+"/loomspan-installer", binary+run.encode())
            put(out, name+"/loomspan-guard", binary)
            put(out, name+"/loomspan-guard.sha256", (digest(binary)+"  loomspan-guard").encode())
            put(out, name+"/workload-images.json", json.dumps(dict(
                schemaVersion=1, cloudVersion="1.0.0", **refs)).encode())
        sha = file_digest(path)
        Path(str(path)+".sha256").write_text(sha+"  "+path.name)
        bundles[arch] = dict(archive=str(path), sha256=sha)
    save(directory/"candidate.json", dict(version="1.0.0", bundles=bundles,
         checkout=dict(commit=commit, modified=False, inputs=run*2, version="1.0.0"),
         receipt=file_digest(images/"workload-images.json")))
    save(root()/"reports"/(run+".json"), dict(status="pass", environments=[dict(name="build")],
         candidateSha256=file_digest(directory/"candidate.json"), run=run))


class Upgrade(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        env = patch.dict(os.environ, HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        self.cfg = self.home/"selection"
        self.cfg.touch(mode=0o600)
        self.cfg.write_text(json.dumps(CONFIG))

    def pair(self):
        (root()/"reports").mkdir()
        commits = ("a"*40, "b"*40)
        guards = tuple(digest(b"\x7fELF\x02\x01"+bytes(12)+bytes([arch, 0])) for arch in (62, 183))
        reviewed = patch.dict(REVIEWED, {commits: (guards, guards)})
        reviewed.start()
        self.addCleanup(reviewed.stop)
        for run, commit in zip((CONFIG["candidate"], CONFIG["upgrade"]), commits):
            synthetic(run, commit)
        with patch("subprocess.run", return_value=Mock(returncode=0, stdout=b"1.0.0")):
            return load_pair(CONFIG, self.home)

    @patch("suite.__main__.locked")
    @patch("suite.__main__.Report")
    @patch("suite.local.run_local", return_value=0)
    def test_local_upgrade_dispatch(self, run, report, lock):
        with TemporaryDirectory() as home:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            cfg.write_text(json.dumps(CONFIG))
            self.assertEqual(main(["cloud", "local-upgrade", "--config", str(cfg)]), 0)
            run.assert_called_once_with(report.return_value, str(cfg), installed=True,
                                        authenticated=True, scenario_grace=True, upgrade=CONFIG)

    @patch("suite.local.VirtualMachine")
    def test_invalid_selection(self, constructor):
        vm = constructor.return_value
        vm.name, vm.created = "guest", False
        self.cfg.chmod(0o644)
        self.assertEqual(run_cloud(Report(), "local-upgrade", self.cfg), 1)
        self.cfg.chmod(0o600)
        for change in (dict(source="published"), dict(upgrade="x"*32), dict(target="foreign"),
                       dict(upgrade="a"*32), dict(candidate=[])):
            self.cfg.write_text(json.dumps(dict(CONFIG, **change)))
            self.assertEqual(run_cloud(Report(), "local-upgrade", self.cfg), 1)
        self.assertEqual(run_local(Report(), self.cfg, installed=True, authenticated=True,
                                   scenario_grace=True, upgrade=CONFIG), 1)
        vm.provision.assert_not_called()
        vm.destroy.assert_not_called()

    def test_pair_identity(self):
        builds = self.pair()
        a, b = [builds[k].evidence for k in "AB"]
        self.assertEqual(a["version"], b["version"])
        self.assertEqual(a["images"]["engine"], b["images"]["engine"])
        self.assertNotEqual(a["images"]["backend"], b["images"]["backend"])
        with self.assertRaises(Error):
            compatible(b, a)
        platform = b["oci"]["backend"]["platforms"]["amd64"]
        old = a["oci"]["backend"]["platforms"]["amd64"]
        for obj, change in [(b["checkout"], dict(commit="f"*40)), (b, dict(framework="f"*40)),
                            (b["bundles"]["amd64"], dict(guard="different")),
                            (b["checkout"], dict(inputs=a["checkout"]["inputs"])),
                            (platform, dict(layers=old["layers"])), (platform, dict(payload=old["payload"])),
                            (platform, old)]:
            with patch.dict(obj, change), self.assertRaises(Error):
                compatible(a, b)
        from suite.local_upgrade import qualify
        for obj, change in [(b["checkout"], dict(modified=True)), (b, dict(host="arm64")),
                            (b["checkout"], dict(version="2")), (b["images"], dict(engine=a["images"]["backend"])),
                            (b["oci"]["backend"], dict(platforms={})), (platform, dict(configDigest="wrong"))]:
            with patch.dict(obj, change), self.assertRaises(Error):
                qualify(builds["B"], b["candidate"])
        directory = candidate_dir(b["candidate"])
        for path in (directory/"images/workload-images.json", Path(builds["B"].archives["backend"]),
                     directory/"loomspan-installer-1.0.0-linux-amd64.tar.gz", directory/"candidate.json"):
            original = path.read_bytes()
            path.write_bytes(original+b"!")
            with TemporaryDirectory() as fresh, patch("subprocess.run", return_value=Mock(
                    returncode=0, stdout=b"1.0.0")), self.assertRaises(Error):
                load_pair(CONFIG, Path(fresh))
            path.write_bytes(original)

    def test_transition_identity(self):
        builds = self.pair()
        lab = Mock(release=builds["A"], work=self.home, profile=self.home/"profile")
        lab.profile.write_text(json.dumps(dict(DNS="fixed", ProbeImage="initial")))
        lab.command = lambda *args: Local.command(lab, *args)
        imported = []
        lab.workloads.side_effect = lambda: imported.append(lab.release)
        fixture = UpgradeFixture(lab)
        fixture.builds = builds
        fixture.config, fixture.password = self.home/"config", self.home/"password"
        cert = b"-----BEGIN CERTIFICATE-----\nYQ==\n-----END CERTIFICATE-----"
        with patch("suite.local_upgrade.inputs_for", return_value=(b"executor", [cert, cert])) as inputs:
            pins = fixture.workloads()
        inputs.assert_called_once_with(lab)
        a, b = imported
        self.assertEqual(a.images["engine"], b.images["engine"])
        self.assertEqual(a.evidence["executor"], b.evidence["executor"])
        self.assertNotEqual(a.archives["backend"], b.archives["backend"])
        self.assertIs(lab.release, a)
        args, _ = fixture.initialization()
        self.assertEqual(args[0], a.installer)
        self.assertEqual(args[-6:-2], ["--backend-image", a.images["backend"], "--engine-image", a.images["engine"]])
        fixture.disposable = Mock()
        fixture.original = ("secret", lab.profile.read_bytes())
        lab.execute.side_effect = [b"", b"HH", b"HH", b"HHHH"]
        ready = ("Context: default\nFull Cloud is ready. Console URL: https://"+HOST).encode()
        with patch("subprocess.run", return_value=Mock(stdout=ready, stderr=b"", returncode=0)) as run:
            fixture.action = "upgrade"
            with patch.dict(b.images, backend=a.images["backend"]), self.assertRaises(Error):
                fixture.reconcile()
            with patch.object(b, "installer", a.installer), self.assertRaises(Error):
                fixture.reconcile()
            run.assert_not_called()
            for action, key in (("upgrade", "B"), ("rollback", "A")):
                fixture.action = action
                fixture.reconcile()
                ref = pins[key]["images"]
                self.assertEqual(run.call_args.args[0][:6], [builds[key].installer, "reconcile",
                                 "--backend-image", ref["backend"], "--engine-image", ref["engine"]])
                self.assertEqual(fixture.bootstrap_image, a.images["backend"])
                self.assertEqual(fixture.original, ("secret", lab.profile.read_bytes()))
                self.assertEqual(fixture.profile, dict(DNS="fixed", ProbeImage=ref["backend"]))
        lab.profile.write_bytes(lab.profile.read_bytes()+b" ")
        with self.assertRaises(Error):
            fixture.verify_active()

    def test_snapshot_drift(self):
        role = dict(deployment="deploy", node="node", pod="old", imageID="old", container="old", controller="old")
        before = dict(boot="boot", instance="instance", images=dict(backend="a", engine="e"),
                      backend=role, engine=role)
        changed = dict(role, pod="new", imageID="new", controller="new", container="new")
        after = dict(before, backend=changed, images=dict(backend="b", engine="e"))
        compare_transition(before, after)
        for key in changed:
            value = "wrong" if key in ("deployment", "node") else "old"
            with patch.dict(changed, {key: value}), self.assertRaises(Error):
                compare_transition(before, after)
        for change in (dict(instance="new"), dict(boot="wrong"), dict(engine=changed)):
            with self.assertRaises(Error):
                compare_transition(before, dict(after, **change))
        both = dict(after, engine=changed, images=dict(backend="b", engine="f"))
        with self.assertRaises(Error):
            compare_transition(before, both)
        compare_transition(before, dict(both, instance="new"))

        lab = Mock()
        lab.env.boot_id.return_value = "boot"
        fixture = UpgradeFixture(lab)
        fixture.builds = {"A": Mock(bundles=dict(amd64=dict(guard="pinned")))}
        lab.get.return_value = dict(handler="loomspan-guard")
        fixture.revision = "guard"
        with patch("suite.guest_checks.fingerprint", return_value="guard") as fingerprint:
            lab.execute.side_effect = lambda op, path: ("pinned  "+path).encode()
            fixture.handler("node")
            lab.execute.side_effect = lambda op, path: ("other  "+path).encode()
            with self.assertRaisesRegex(Error, "guard-changed"):
                fixture.handler("node")
            fingerprint.return_value = "changed"
            with self.assertRaisesRegex(Error, "guard-changed"):
                fixture.handler("node")
        fixture.active, fixture.pins, fixture.profile = "B", {"B": {}}, {}
        fixture.release = Mock(images=after["images"])
        fixture.identity = dict(installation="uid", revision="guard", policies=["policy"])
        identity = dict(fixture.identity, release={}, profile=digest(b"{}"),
                        workloads=dict(backend=changed, engine=role))
        fixture.verify_active = Mock()
        fixture.observe = Mock(return_value="instance")
        fixture.fingerprint = "issuer"
        fixture.previous = before
        fixture.original = ("db", "secrets", "config", "pass", "profile")
        for drift in ("policies", "revision", "installation", "issuer", "settings", *fixture.original):
            current = copy.deepcopy(identity)
            if drift in identity:
                current[drift] = "wrong"
            fixture.inspect = Mock(return_value=current)
            fixture.jwks = Mock(return_value="wrong" if drift == "issuer" else "issuer")
            fixture.private_state = Mock(return_value=tuple("wrong" if k == drift else k for k in fixture.original))
            fixture.settings_file = Mock(side_effect=Error("config-drift") if drift == "settings" else None)
            with self.subTest(drift=drift), self.assertRaises(Error):
                fixture.snapshot("upgrade")

    def test_upgrade_failure_blocks_return(self):
        from suite.local_install import STAGES
        from suite.scenarios import Scenarios
        from tests.test_scenarios import Cloud

        with patch("suite.local.VirtualMachine") as constructor, patch("suite.local.Local"), \
                patch("suite.local.capacity"), patch("suite.local.cached"), \
                patch("suite.local_upgrade.load_pair", return_value={"A": Mock(evidence={}), "B": Mock(evidence={})}):
            vm = constructor.return_value
            vm.name, vm.created = "guest", True
            vm.state = dict(node_image="guest")
            vm.verify.return_value = dict(cluster="cluster", nodes=[])
            for failure in ("ownership", "baseline", "upgrade", "interrupt", "persistence", "rollback", "cleanup"):
                seen = []

                def transition(key, app):
                    seen.append(key)
                    if failure == "ownership":
                        fixture.disposable(key)
                    if key == "upgrade" and failure == "interrupt":
                        raise KeyboardInterrupt()
                    if key == "upgrade" and failure == "persistence":
                        app.operation = "history"
                        raise Error("history-loss")
                    if key == failure:
                        raise TimeoutError("private-canary")

                def actions(instance, consumer):
                    nonlocal fixture
                    fixture = instance
                    fixture.transition = transition

                    def execute(key):
                        if key == "check":
                            return {}, 0
                        if key == "isolation":
                            fixture.case("network", lambda: None)
                        if key == "followup":
                            with Scenarios(Cloud(), fixture.report, fixture.steps, "u1-sales") as run:
                                consumer(Mock(scenarios=run))

                    for key in STAGES:
                        yield key, lambda: execute(key)

                fixture = None
                vm.destroy.side_effect = Error("cleanup") if failure == "cleanup" else None
                with self.subTest(failure=failure), patch.object(UpgradeFixture, "actions", actions):
                    report = Report()
                    self.assertEqual(run_cloud(report, "local-upgrade", self.cfg), 1)
                    saved = report.path.read_text()
                    self.assertNotIn("private-canary", saved)
                    group, = json.loads(saved)["environments"]
                    self.assertEqual(group["cleanup"], "failed" if failure == "cleanup" else "destroyed")
                    expected = ["baseline", "upgrade", "rollback"]
                    stop = {"baseline": 1, "ownership": 1, "rollback": 3, "cleanup": 3}.get(failure, 2)
                    self.assertEqual(seen, expected[:stop])
                    if failure != "cleanup":
                        self.assertEqual(group["checks"][seen[-1]]["status"], "fail")
                    for blocked in expected[stop:]:
                        self.assertEqual(group["checks"][blocked]["status"], "skipped")


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE")
                     and os.getenv("LOOMSPAN_UPGRADE"), "requires KVM and two retained builds")
class GuestLive(unittest.TestCase):
    def test_upgrade(self):
        with locked(), TemporaryDirectory() as home:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            a, b = os.environ["LOOMSPAN_CANDIDATE"], os.environ["LOOMSPAN_UPGRADE"]
            cfg.write_text(json.dumps(dict(source="checkout", candidate=a, upgrade=b)))
            sentinel = Path(home)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            report = Report()
            print(report.path, flush=True)
            with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                code = run_cloud(report, "local-upgrade", cfg)
            saved = report.path.read_text()
            group, = json.loads(saved)["environments"]
            self.assertEqual(sentinel.read_bytes(), original)
            self.assertNotRegex(saved, r"PRIVATE KEY|Bearer |owner@|sessionId|CRYPTO_KEY_VALUE")
            failures = [(s["scenario"], s.get("reason")) for s in group["steps"] if s["status"] != "pass"]
            self.assertFalse(VirtualMachine(group["name"]).path.exists())
            self.assertEqual(group["cleanup"], "destroyed", failures)
            self.assertFalse(group["releaseCredit"])
            self.assertEqual(group["connectedGaps"], ["public-control", "supabase", "email"])
            self.assertEqual(code, 0, failures)
            self.assertFalse(failures)
            self.assertEqual(group["steps"][-1]["reset"], "complete")
            evidence = {s["scenario"]: s.get("evidence") for s in group["steps"]}
            builds, targets = evidence["release"], evidence["workloads"]
            self.assertEqual([builds[k]["candidate"] for k in "AB"], [a, b])
            compatible(builds["A"], builds["B"])
            self.assertNotEqual(targets["A"]["images"], targets["B"]["images"])
            self.assertTrue(evidence["database"]["encrypted"])
            checks = group["checks"]
            self.assertEqual(checks["network"]["status"], "pass")
            start = checks["baseline"]
            for count, (action, key) in enumerate(zip(("baseline", "upgrade", "rollback"), "ABA"), 1):
                item = checks[action]
                self.assertEqual(item["status"], "pass")
                self.assertEqual(item["history"], count)
                for field in ("firstInvocation", "guarded", "manager", "variable", "credentials", "storage", "settings"):
                    self.assertTrue(item[field])
                for field in ("application", "revision", "request", "version", "limits"):
                    self.assertEqual(item[field], start[field])
                current = item["after"]
                self.assertEqual(current["images"], targets[key]["images"])
                for field in ("installation", "policies", "guard", "boot"):
                    self.assertEqual(current[field], start["after"][field])
                for role in ("backend", "engine"):
                    platform = targets[key]["oci"][role]["platforms"]["amd64"]
                    self.assertIn(current[role]["imageID"], (current["images"][role].split("@")[1],
                                  platform["configDigest"], platform["manifestDigest"]))
                if count > 1:
                    self.assertEqual(item["heads"], 2)
                    self.assertEqual(item["before"], previous)
                    compare_transition(previous, current)
                previous = current
