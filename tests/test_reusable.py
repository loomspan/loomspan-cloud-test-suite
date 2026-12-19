import io
import json
import os
import subprocess
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch, Mock

from suite.__main__ import main
from suite.environment import locked, root


def config(path, candidate):
    path.touch(mode=0o600)
    path.write_text(json.dumps(dict(source="checkout", candidate=candidate)))
    return ["--config", str(path)]


class Lifecycle(unittest.TestCase):
    def enterContext(self, manager):
        result = manager.__enter__()
        self.addCleanup(manager.__exit__, None, None, None)
        return result

    def setUp(self):
        home = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home))
        self.cfg = config(Path(home)/"config", "a"*32)
        self.path = root()/"lab.json"
        self.release = SimpleNamespace(evidence=dict(host="amd64", candidate="a"*32, receipt="b"*64),
                                       archives=dict(engine="", backend=""))
        self.enterContext(patch("suite.local.baseline", return_value=self.release))
        self.enterContext(patch("suite.local.cached"))
        self.enterContext(patch("suite.virtual.capacity"))
        self.enterContext(patch("suite.local.capacity"))
        self.enterContext(patch("suite.virtual.build_guest", return_value="sha256:"+"c"*64))
        self.docker = self.enterContext(patch("suite.virtual.docker", return_value=b"d"*64))
        self.vm = self.enterContext(patch("suite.virtual.VirtualMachine.command", return_value=b""))
        seen = dict(nodes=[dict(name="loomspan-lab", uid="1"*36)], cluster="2"*36)
        self.enterContext(patch("suite.virtual.VirtualMachine.observe_guest", return_value=seen))
        self.enterContext(patch("suite.virtual.VirtualMachine.verify", return_value=seen))
        self.boot = self.enterContext(patch("suite.virtual.VirtualMachine.boot_id", return_value="3"*36))
        self.enterContext(patch("suite.virtual.wait"))
        self.enterContext(patch("suite.local.Local.get", return_value=dict(metadata=dict(labels={}))))

    def call(self, action, *options):
        args = [] if action in ("inspect", "destroy") else self.cfg
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(out):
            result = main(["guest", action, "lab", *args, *options])
        self.output = out.getvalue()
        return result

    def state(self):
        return json.loads(self.path.read_text())

    def test_create_clean(self):
        self.assertEqual(self.call("create"), 0, self.output)
        self.assertEqual(self.state()["checkpoint"], "clean")
        self.assertEqual(self.state()["status"], "ready")
        self.assertEqual([c.args[0] for c in self.docker.call_args_list], ["run", "save"])
        self.assertEqual(self.call("create"), 1)
        self.assertEqual(self.call("install"), 1)
        self.assertEqual(self.state()["status"], "ready")


    def test_selection(self):
        from suite.reusable import dispatch
        from suite.docker import Error
        for args in (["create"], ["run", *self.cfg], ["create", *self.cfg, *self.cfg],
                     ["inspect", "--config", "private-canary"],
                     ["run", *self.cfg, "--group", "isolation"],
                     ["run", *self.cfg, "--scenario", "publication", "--scenario", "membership"],
                     ["run", *self.cfg, "--all"], ["reset", *self.cfg, "u1-sales"],
                     *([case] for case in ("local-retry", "maintenance", "upgrade")),
                     *(["run", *self.cfg, "--scenario", case] for case in ("network", "recovery"))):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()) as err:
                main(["guest", args[0], "lab", *args[1:]])
            self.assertNotIn("private-canary", err.getvalue())
        for name, selected in (("../lab", ("membership",)), ("lab", ("recovery",)), ("lab", ())):
            with self.assertRaises(Error):
                dispatch("run", name, self.cfg[1], selected)
        cfg = Path(self.cfg[1])
        orig = cfg.read_bytes()
        cfg.write_text('{"source":"published","candidate":"private-canary"}')
        self.assertEqual(self.call("create"), 1)
        self.assertFalse(self.docker.called)
        cfg.write_bytes(orig)
        self.assertEqual(self.call("create"), 0)
        before = self.path.read_bytes()
        for command in ("inspect", "reset", "install", "destroy"):
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main([command, "lab"]), 1)
            self.assertEqual(self.path.read_bytes(), before)

    def test_lease_and_recovery(self):
        with locked():
            self.assertEqual(self.call("create"), 1)
            self.assertFalse(self.path.exists())
            self.assertFalse((root()/"reports").exists())
        self.boot.side_effect = KeyboardInterrupt
        self.assertEqual(self.call("create"), 1)
        self.assertEqual(self.state()["status"], "partial")
        for status in ("partial", "busy", "dirty", "cleanup-pending"):
            self.path.write_text(json.dumps(dict(self.state(), status=status, checkpoint="clean")))
            before = self.path.read_bytes()
            self.assertEqual(self.call("inspect"), 0)
            self.assertEqual(json.loads(self.output)["status"], status)
            self.assertEqual(self.call("prepare"), 1)
            self.assertEqual(self.path.read_bytes(), before)

    def test_destroy(self):
        from suite.docker import LABEL
        self.assertEqual(self.call("create"), 0)
        state = self.state()
        other = root()/"other.json"
        other.write_text("untouched")
        self.path.chmod(0o644)
        self.assertEqual(self.call("destroy"), 1)
        self.path.chmod(0o600)
        for change in (dict(external=True), dict(name="another"), dict(scope="e"*32),
                       dict(server="e"*64), dict(resources=[])):
            self.path.write_text(json.dumps(dict(state, **change)))
            self.assertEqual(self.call("destroy"), 1)
        self.path.write_text(json.dumps(state))
        image = dict(Id=state["node_image"], Config=dict(Labels={LABEL: state["scope"]}),
                     RepoTags=["foreign"], RepoDigests=[])
        container = dict(Id=state["server"], Name=state["resources"][0]["name"], Config=image["Config"],
                         Image=image["Id"], State=dict(Status="exited"))
        removed = []

        def docker(kind, op, *args):
            obj = image if kind == "image" else container
            if op == "ls":
                return b"" if kind in removed else (obj["Id"]+" "+obj.get("Name", "")).strip().encode()
            if op == "inspect":
                return json.dumps([obj]).encode()
            self.assertEqual(op, "rm")
            self.assertEqual(args[-1], obj["Id"])
            if kind == "image" and len(removed) == 1:
                removed.append("failed")
                raise OSError()
            removed.append(kind)

        with patch("suite.environment.docker", docker):
            self.assertEqual(self.call("destroy"), 1)
            image["RepoTags"] = []
            with patch.dict(container, Id="f"*64):
                self.assertEqual(self.call("destroy"), 1)
            with patch.dict(image["Config"], Labels={}):
                self.assertEqual(self.call("destroy"), 1)
            self.assertEqual(removed, [])
            self.assertEqual(self.call("destroy"), 1)
            self.assertEqual(self.state()["status"], "cleanup-pending")
            self.assertEqual(self.call("destroy"), 0)
        self.assertEqual(removed, ["container", "failed", "image"])
        self.assertFalse(self.path.exists())
        self.assertEqual(other.read_text(), "untouched")

    def test_interrupted_private_files(self):
        from suite.reusable import Guest
        self.fixture()
        guest = Guest("lab")
        scratch = guest.scratch()
        self.assertEqual(scratch.stat().st_mode & 0o777, 0o700)
        leftover = scratch/"interrupted"
        leftover.mkdir()
        (leftover/"passphrase").write_text(self.passphrase)
        with patch("suite.environment.os.replace", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            guest.save()
        self.assertTrue(any(p.is_file() and self.passphrase in p.read_text() for p in scratch.iterdir()))
        other = root()/"other"
        other.mkdir()
        (leftover/"link").symlink_to(other, target_is_directory=True)
        with patch("suite.environment.docker", return_value=b""):
            self.assertEqual(self.call("destroy"), 0)
        self.assertFalse(scratch.exists())
        self.assertTrue(other.is_dir())


    def fixture(self):
        from tests.test_scenarios import Cloud
        from suite.local_install import InstalledFixture
        from suite.reusable import PREPARE, INSTALL
        self.cloud = Cloud()
        self.cloud.status = lambda: self.cloud.request("owner", "GET", "/applications/u1-sales/status")
        self.release.images = dict(engine="engine@sha256:"+"e"*64, backend="backend@sha256:"+"b"*64)
        self.order = []
        self.identity = dict(installation="123")
        self.instance = "12345678-1234-1234-1234-123456789012"
        self.passphrase = "b2"*32
        self.deps = self.enterContext(patch("suite.reusable.prerequisites", return_value=dict(db="healthy")))
        self.health = self.enterContext(patch.object(InstalledFixture, "health"))
        self.enterContext(patch.object(InstalledFixture, "session", return_value=self.cloud))
        self.check = self.enterContext(patch.object(InstalledFixture, "check", return_value=({}, 0)))
        self.enterContext(patch("suite.regressions.membership"))
        self.enterContext(patch("suite.regressions.publication"))

        def installed(f):
            f.identity = self.identity
            return self.identity

        def stage(f, name):
            self.order.append(name)
            if name == getattr(self, "interrupt_stage", None):
                raise KeyboardInterrupt
            if name == "inputs":
                f.lab.profile.write_text("private-profile")
                f.password = f.lab.work/"passphrase"
                f.password.write_text(self.passphrase)
                f.fingerprint, f.revision = "issuer", "guard"
                override = dict(LOOMSPAN_OBSERVABILITY_COMPLETIONGRACETTL="5s")
                engine = dict(platforms=dict(amd64=dict(overrides=override)))
                images = dict(engine="engine@sha256:"+"5"*64, backend="backend@sha256:"+"6"*64)
                f.lab.release = SimpleNamespace(images=images, evidence=dict(source="guest-only",
                    oci=dict(engine=engine), base=self.release.images, images=images))
            elif name == "check":
                from suite.reusable import Guest
                self.assertEqual(f.lab.work.parent, Guest("lab").scratch())
                return f.check()
            elif name == "verify-nodes":
                self.assertEqual(f.lab.profile.read_text(), "private-profile")
                self.assertEqual(f.password.read_text(), self.passphrase)
                self.assertEqual(f.lab.release.images["engine"], "engine@sha256:"+"5"*64)
                self.assertTrue(f.config.read_bytes())
            elif name == "proof":
                f.application, f.instance = "u1-sales", self.instance
                installed(f)

        self.enterContext(patch.object(InstalledFixture, "installed", installed))
        self.enterContext(patch.object(InstalledFixture, "actions", lambda f, consumer:
            ((name, lambda n=name: stage(f, n)) for name in PREPARE+INSTALL)))
        self.assertEqual(self.call("create"), 0)
        self.clean = self.path.read_bytes()
        self.assertEqual(self.call("prepare"), 0)
        self.prepared = self.path.read_bytes()
        self.assertEqual(self.call("install"), 0)
        self.installed = self.path.read_bytes()

    def test_transitions(self):
        from suite.reusable import PREPARE, INSTALL
        self.fixture()
        for case in ("membership", "publication"):
            self.assertEqual(self.call("run", "--scenario", case), 0)
        self.assertEqual(self.call("run", "--group", "applications"), 0)
        self.assertEqual(self.order, list(PREPARE+INSTALL))
        self.assertEqual(len(set(self.cloud.deleted)), 4)
        self.assertEqual(self.cloud.apps, {"u1-sales", "u2-sales"})
        self.assertEqual(self.call("reset"), 0)
        self.assertEqual(len(self.cloud.deleted), 4)
        with patch("suite.local_install.InstalledFixture.regressions"):
            self.assertEqual(self.call("run", "--scenario", "membership"), 1)
        self.assertEqual(self.call("reset"), 1)

    def test_interrupted_stage_reporting(self):
        self.fixture()
        for action, field, checkpoint, stage in (("prepare", "infrastructure", self.clean, "check"),
                                                 ("install", "installationStages", self.prepared, "proof")):
            self.path.write_bytes(checkpoint)
            self.interrupt_stage = stage
            self.assertEqual(self.call(action), 1)
            group, = json.loads(Path(self.output.strip()).read_text())["environments"]
            self.assertEqual(group["steps"][-1]["status"], "fail")
            self.assertEqual(group[field], "started")

    def test_drift(self):
        from suite.docker import Error
        self.fixture()
        with patch.dict(self.release.evidence, receipt="different"):
            self.assertEqual(self.call("reset"), 1)
            self.assertEqual(self.path.read_bytes(), self.installed)
        for mock, change in ((self.boot, "other"), (self.deps, {}), (self.check, ({}, 1))):
            self.path.write_bytes(self.prepared)
            with patch.object(mock, "return_value", change):
                self.assertEqual(self.call("install"), 1)
                self.assertEqual(self.state()["status"], "dirty")
        self.assertEqual(self.order.count("verify-nodes"), 1)
        for failure in ("installation", "credential", "control"):
            self.path.write_bytes(self.installed)
            self.identity = dict(installation="wrong" if failure == "installation" else "123")
            self.health.side_effect = Error("credential") if failure == "credential" else None
            if failure == "control":
                self.cloud.apps.remove("u1-sales")
            self.assertEqual(self.call("run", "--scenario", "membership"), 1)
            self.assertEqual(self.state()["status"], "dirty")
            self.assertFalse(self.cloud.deleted)

    def test_reset(self):
        self.fixture()
        original = self.cloud.request

        def interrupted(role, method, path, body=None):
            if method == "POST":
                self.assertEqual(self.state()["pending"]["slug"], body["slug"])
            if method == "DELETE":
                self.assertTrue(path.endswith("/"+self.state()["pending"]["app"]))
                raise KeyboardInterrupt
            return original(role, method, path, body)

        self.cloud.request = interrupted
        self.assertEqual(self.call("run", "--scenario", "membership"), 1)
        pending = self.state()["pending"]
        app = pending["app"]
        self.assertEqual(self.call("run", "--scenario", "membership"), 1)
        self.cloud.request = original
        for change in (dict(app="u1-sales"), dict(installation="foreign")):
            self.path.write_text(json.dumps(dict(self.state(), status="busy", quarantine=False,
                                                 pending=dict(pending, **change))))
            self.assertEqual(self.call("reset"), 1)
            self.assertFalse(self.cloud.deleted)
        for mode in ("normal", "deleting", "absent"):
            self.path.write_text(json.dumps(dict(self.state(), status="busy", quarantine=False, pending=pending)))
            if mode == "deleting":
                def deleting(role, method, path, body=None):
                    if app in path and method == "GET" and app in self.cloud.apps:
                        self.cloud.apps.remove(app)
                        return 200, dict(applicationId=app, state="Deleting")
                    return original(role, method, path, body)
                self.cloud.apps.add(app)
                self.cloud.request = deleting
            self.assertEqual(self.call("reset"), 0)
            self.assertNotIn("pending", self.state())
            self.assertEqual(self.cloud.deleted, [app])
            self.assertEqual(self.cloud.apps, {"u1-sales", "u2-sales"})

    def test_private_evidence(self):
        self.fixture()
        original = self.cloud.request
        for fault in ("existing", "wrong", "lost"):
            def lost(role, method, path, body=None):
                code, data = original(role, method, path, body)
                if method == "POST":
                    if fault == "lost":
                        raise RuntimeError("private-canary")
                    if fault == "existing":
                        data.update(existing=True)
                    else:
                        data.update(applicationId="u2-sales")
                return code, data

            self.path.write_bytes(self.installed)
            self.cloud.request = lost
            self.assertEqual(self.call("run", "--scenario", "membership"), 1)
            self.assertEqual(self.call("reset"), 1)
            self.assertEqual(self.call("inspect"), 0)
            self.assertFalse(self.cloud.deleted)
            self.assertNotIn("private", self.output)
            self.assertNotIn(self.passphrase, self.output)
        for path in (root()/"reports").glob("*.json"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(self.passphrase, path.read_text())
            self.assertNotIn("private-", path.read_text())
            self.assertFalse(json.loads(path.read_text())["environments"][0]["releaseCredit"])


    def test_dependencies(self):
        from suite.docker import Error
        from suite.reusable import prerequisites, vacant
        from suite.release import digest
        lab = Mock(node=dict(name="loomspan-lab"))
        lab.release.bundles = {"amd64": dict(guard=digest(b"guard"))}
        lab.arch = "amd64"
        lab.profile.read_bytes.return_value = b"profile"
        fixture = Mock(lab=lab, fingerprint="key")
        fixture.jwks.return_value = "key"
        obj = dict(metadata=dict(uid="12345678-1234-1234-1234-123456789012", labels={}),
                   status=dict(conditions=[dict(type="Ready", status="True")], readyReplicas=1),
                   spec=dict(volumeName="db", claimRef=dict(uid="12345678-1234-1234-1234-123456789012")),
                   data=dict(key="private-canary"))
        lab.get.return_value = fixture.pod.return_value = obj
        lab.resources.return_value = [obj]
        lab.kube.return_value = b"1"
        files = {"/etc/loomspan/network": b"profile", "/etc/loomspan/guard": b"guard"}
        lab.execute.side_effect = lambda *args: files.get(args[-1], b"")
        original = prerequisites(fixture)
        self.assertNotIn("private-canary", json.dumps(original))
        for path in files:
            with patch.dict(files, {path: b"other"}), self.assertRaisesRegex(Error, "guard-inputs"):
                prerequisites(fixture)
        with patch.object(fixture, "fingerprint", "other"), self.assertRaisesRegex(Error, "issuer"):
            prerequisites(fixture)
        with patch.dict(obj["status"], readyReplicas=0), self.assertRaisesRegex(Error, "control"):
            prerequisites(fixture)
        with patch.dict(obj["data"], key="other"):
            self.assertNotEqual(prerequisites(fixture), original)
        for clean in (False, True):
            with self.assertRaises(Error):
                vacant(lab, clean)

    def test_failed_case(self):
        self.fixture()
        with patch("suite.regressions.membership", side_effect=RuntimeError("private-canary")):
            self.assertEqual(self.call("run", "--group", "applications"), 1)
        self.assertEqual(len(self.cloud.deleted), 1)
        self.assertEqual(self.cloud.apps, {"u1-sales", "u2-sales"})
        self.assertEqual(self.call("reset"), 1)
        self.assertEqual(self.state()["status"], "dirty")
        self.path.write_bytes(self.installed)
        with patch("suite.regressions.membership", side_effect=RuntimeError()), \
                patch("suite.scenarios._Application.reset", side_effect=RuntimeError()):
            self.assertEqual(self.call("run", "--scenario", "membership"), 1)
        self.assertTrue(self.state()["pending"]["failed"])
        self.assertEqual(self.call("reset"), 1)
        self.path.write_bytes(self.prepared)
        with patch("suite.local_install.InstalledFixture.actions", return_value=[]):
            self.assertEqual(self.call("install"), 1)
        self.assertEqual(self.state()["status"], "dirty")


@unittest.skipUnless(os.environ.get("LOOMSPAN_KVM") == "1" and os.environ.get("LOOMSPAN_CANDIDATE"),
                     "requires local KVM and candidate")
class GuestLive(unittest.TestCase):
    def test_reuse(self):
        from suite.docker import docker
        from suite.reusable import PREPARE, INSTALL
        name = "reuse-"+token_hex(12)
        journal = root()/(name+".json")
        self.assertFalse(journal.exists())
        runs = set()
        with TemporaryDirectory() as directory:
            sentinel = Path(directory)/"sentinel"
            sentinel.write_text("private-canary")
            cfg = config(Path(directory)/"config", os.environ["LOOMSPAN_CANDIDATE"])

            def invoke(action, *args, code=0):
                options = [] if action in ("inspect", "destroy") else cfg
                result = subprocess.run(["python3", "-m", "suite", "guest", action, name, *options, *args],
                                        env=dict(os.environ, KUBECONFIG=str(sentinel)), capture_output=True,
                                        text=True)
                self.assertNotRegex(result.stdout+result.stderr, "private-canary|Bearer |PRIVATE KEY")
                self.assertEqual(result.returncode, code, result.stdout+result.stderr)
                if code:
                    return
                if action == "inspect":
                    return json.loads(result.stdout)
                path = Path(result.stdout.strip())
                print(action, path, flush=True)
                raw = path.read_text()
                self.assertNotRegex(raw, "private-canary|Bearer |PRIVATE KEY|sessionId|CRYPTO_KEY_VALUE|nonowner@")
                data = json.loads(raw)
                self.assertNotIn(data["run"], runs)
                runs.add(data["run"])
                group, = data["environments"]
                self.assertFalse(group["releaseCredit"])
                return group

            try:
                clean = invoke("create")
                self.assertEqual(invoke("inspect")["checkpoint"], "clean")
                prepared = invoke("prepare")
                installed = invoke("install")
                invoke("run", "--scenario", "recovery", code=2)
                cases = [invoke("run", "--scenario", case) for case in ("membership", "publication")]
                reset = invoke("reset")
                self.assertEqual(invoke("inspect")["checkpoint"], "installed")
                self.assertEqual(clean["provision"], "executed")
                for group in (prepared, installed, *cases, reset):
                    self.assertEqual(group["provision"], "reused")
                    self.assertEqual(group["identity"], clean["identity"])
                    self.assertEqual(group["build"], clean["build"])
                    self.assertEqual(group["images"], prepared["images"])
                    if group != prepared:
                        self.assertEqual(group["installation"], installed["installation"])
                    stages = [s["scenario"] for s in group["steps"] if s["scenario"] in PREPARE+INSTALL]
                    self.assertEqual(stages, list(PREPARE if group == prepared else
                                                  INSTALL if group == installed else ()))
                apps = set()
                for group in cases:
                    step, = [s for s in group["steps"] if "application" in s]
                    self.assertEqual(step["reset"], "complete")
                    apps.add(step["application"])
                self.assertEqual(len(apps), 2)
                self.assertEqual(sentinel.read_text(), "private-canary")
            finally:
                if journal.exists():
                    state = json.loads(journal.read_text())
                    invoke("destroy")
                    self.assertFalse(journal.exists())
                    self.assertFalse((root()/(".guest-"+name+"-"+state["scope"])).exists())
                    for kind, key in (("container", "server"), ("image", "node_image")):
                        if key in state:
                            self.assertNotIn(state[key], docker(kind, "ls", "-a", "--no-trunc", "-q").decode())
