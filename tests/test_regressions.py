import json
from contextlib import nullcontext
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from suite.docker import Error
from suite.scenarios import Scenarios
from tests.test_scenarios import Cloud


class Tests(unittest.TestCase):
    def test_membership(self):
        for fault in ("", "grant", "access", "revoke", "revoked"):
            cloud = Cloud()
            calls = []
            member = False

            def send(role, method, path, body=None):
                nonlocal member
                calls.append((role, method, path, body))
                if method == "PUT":
                    member = True
                    return 204, {} if fault == "grant" else None
                if "/members?" in path:
                    member = fault == "revoked"
                    return (401 if fault == "revoke" else 204), None
                if member and role == "nonowner":
                    return 200, dict(applicationId="other" if fault == "access" else cloud.app)
                return cloud.request(role, method, path, body)

            run = Scenarios(Mock(request=send), Mock(id="12345678"), [], "u1-sales")
            teardown = self.assertRaisesRegex(Error, "unsafe-reuse") if fault == "revoke" else nullcontext()
            with self.subTest(fault=fault), teardown, run:
                def exercise():
                    with run.application("membership") as app:
                        from suite.regressions import membership
                        membership(app)

                if fault:
                    with self.assertRaises(Error):
                        exercise()
                    self.assertEqual(run.blocked, fault == "revoke")
                else:
                    exercise()
                    prefix = calls[1][2]+"/"+cloud.app
                    status = ("nonowner", "GET", prefix+"/status", None)
                    self.assertEqual(calls[3:8], [status,
                        ("owner", "PUT", prefix+"/members", dict(email="nonowner@example.test", role="Manager")),
                        status, ("owner", "DELETE", prefix+"/members?email=nonowner%40example.test", None),
                        status])
                self.assertEqual(cloud.deleted, [cloud.app])
                self.assertEqual(calls[-1], calls[0])


    @patch("suite.scenarios.time.sleep")
    def test_publication(self, sleep):
        from io import BytesIO
        from zipfile import ZipFile
        from suite.regressions import pack, publication, UNKNOWN
        from suite.report import Report

        data = pack("u1-demo", "A")
        self.assertEqual(data, pack("u1-demo", "A"))
        with ZipFile(BytesIO(data)) as z:
            self.assertEqual(len(z.namelist()), 3)
            self.assertIn("u1-demo/SKILL.md", z.namelist())
            self.assertEqual(z.read("u1-demo/loomspan/execution.yaml"), b"loomspan: {}\n")
            self.assertIn(b"suite-host:echo-release", z.read("u1-demo/loomspan/skills/echo.yaml"))

        for fault in ("", "bad-validation", "wrong-422", "receipt", "duplicate", "rollback", "stale",
                      "session", "timeout", "first", "same", "confirmation", "exception", "restore-timeout"):
            cloud = Cloud()
            calls, invocations = [], []
            index = 0

            def send(role, method, path, body=None):
                nonlocal index
                op = path.split("/")[-1]
                if op == "applications" or "sales" in path or role != "owner" or method == "DELETE" or cloud.deleted:
                    return cloud.request(role, method, path, body)
                calls.append(op)
                if op == "staging":
                    index += 1
                    self.assertEqual(body, pack(cloud.app, ("A", "B", "invalid")[index-1]))
                rejected = index == 3
                if op in ("staging", "validate"):
                    issue = dict(message="private" if fault == "bad-validation" else UNKNOWN,
                                 sourceName="loomspan/skills/echo.yaml", fieldPath="executor", severity="ERROR")
                    issues = [issue] if rejected else []
                    return 200, dict(stagedRevisionId="r"+str(index), validation=dict(status="completed",
                        engineReport=dict(valid=not rejected, issues=issues), cloudIssues=[], missingVariables=[]))
                if op == "publish":
                    version = 1 if fault == "same" else index
                    cloud.receipt = dict(operation="publish", requestId="q"+str(index), targetVersion=str(version))
                    if rejected:
                        cloud.receipt.update(status="failed", message="private" if fault == "wrong-422" else UNKNOWN)
                        return 422, cloud.receipt.copy()
                    cloud.receipt.update(status="succeeded", confirmedAt="t"+str(index))
                    return 200, cloud.receipt.copy()
                if "/requests/" in path:
                    return 200, dict(cloud.receipt, requestId="wrong") if rejected and fault == "receipt" else cloud.receipt.copy()
                if op == "status":
                    unavailable = replaced and fault == "restore-timeout"
                    return 200, dict(applicationId=cloud.app, latestOperation=getattr(cloud, "receipt", None),
                        servingStatus="temporarily_unavailable" if unavailable else "serving",
                        lastConfirmation=dict(operation="publish", confirmedAt="t1" if fault == "confirmation" else "t2"))
                if op == "packs":
                    version = 1 if rejected and fault == "rollback" else min(index, 2)
                    return 200, dict(published=[dict(current=True, publicationVersion=str(version))] *
                                     (2 if fault == "duplicate" else 1))
                self.assertEqual(op, "invoke")
                invocations.append(body["input"]["text"])
                if fault == "exception":
                    raise RuntimeError("private")
                old = fault == "stale" or (fault == "first" and len(invocations) == 4)
                return 200, dict(sessionId="" if fault == "session" else "private",
                                 result=("A/" if index == 1 or old else "B/")+invocations[-1])

            replaced = False

            def replace():
                nonlocal replaced
                replaced = True
                calls.append("replace")
                return {}

            with self.subTest(fault=fault), TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
                report = Report()
                steps = []
                report.data["environments"].append(dict(steps=steps, cleanup="destroyed"))
                with Scenarios(Mock(request=send), report, steps, "u1-sales") as run:
                    def exercise():
                        with run.application("recovery") as app:
                            publication(app, Mock(replace=replace))

                    if fault == "timeout":
                        with patch("suite.scenarios.poll", side_effect=[Error("timeout"), iter([1])]):
                            with self.assertRaisesRegex(Error, "scenario-publish"):
                                exercise()
                    elif fault:
                        with self.assertRaises(Error):
                            exercise()
                    else:
                        exercise()
                        self.assertEqual(calls.count("publish"), 3)
                        self.assertNotIn("publish", calls[calls.index("replace"):])
                        self.assertEqual(len(invocations), 4)
                    if fault == "first":
                        self.assertEqual(len(invocations), 4)
                    self.assertEqual(steps[0]["reset"], "complete")
                    self.assertEqual(report.finish(), int(bool(fault)))
                    for marker in ["private", "nonowner@", *invocations]:
                        self.assertNotIn(marker, report.path.read_text())

    @patch("suite.authenticated.wait")
    def test_recovery(self, wait):
        from suite.authenticated import Fixture
        from suite.virtual import VirtualMachine
        for fault in ("", "attached", "stale", "other", "shared", "verify", "uid", "instance",
                      "issuer", "mount", "database", "readiness", "ip", "inactive"):
            lab = Mock(server="server")
            env = lab.env = object.__new__(VirtualMachine)
            env.created = fault != "attached"
            env.state = dict(external=fault == "shared", server="server")
            env.name = "cloud-other" if fault == "other" else "cloud-id"
            env.verify = Mock(side_effect=Error("verify") if fault == "verify" else None)
            f = Fixture(lab)
            f.report = Mock(id="id")
            f.checks = dict(recovery=dict(status="pass" if fault == "inactive" else "running"))
            f.health = Mock()
            f.instance = "00000000-0000-0000-0000-000000000001"
            f.fingerprint = "key"
            f.jwks = Mock(return_value="wrong" if fault == "issuer" else "key")
            f.uids = dict(db="db", data="backend", traces="old")
            f.volumes = dict(traces="volume")
            lab.get.return_value = dict(metadata=dict(uid="other" if fault == "stale" else "old"))
            if fault == "readiness":
                lab.start_engine.side_effect = Error("unready")
            f.inspect_mounts = Mock(return_value=(dict(f.uids, traces="old" if fault == "uid" else "new",
                db="changed" if fault == "database" else "db"), {} if fault == "mount" else f.volumes))
            f.pod = Mock(return_value=dict(metadata=dict(uid="new"), status=dict(podIP="10.42.0.1")))
            ip = "10.42.0.2" if fault == "ip" else "10.42.0.1"
            instance = f.instance if fault == "instance" else f.instance[:-1]+"2"
            f.logs = Mock(return_value=f"Engine Console connected podUID=new podIP={ip} instanceID={instance}".encode())
            with self.subTest(fault=fault):
                if fault:
                    with self.assertRaises(Error):
                        f.replace()
                    self.assertEqual(f.uids["traces"], "old")
                else:
                    self.assertEqual(f.replace()["after"], dict(pod="new", instance=instance))
                    lab.start_engine.assert_called_once()
                    lab.privileges.assert_called_once()
                if fault in ("attached", "stale", "other", "shared", "verify", "inactive"):
                    lab.kube.assert_not_called()
                else:
                    lab.kube.assert_called_once()
                    self.assertEqual(lab.kube.call_args.args[:5],
                                     ("-n", "loomspan-engine", "delete", "pod", "suite-launcher"))


    @patch("suite.guest_checks.subprocess.run")
    def test_network(self, build):
        from suite.guest_checks import sockets
        from suite.release import digest
        with TemporaryDirectory() as directory:
            work = Path(directory)
            (work/"fixture").write_bytes(b"fixture")
            for fault in ("", "dead", "restart", "echo", "connected", "received", "late", "unknown"):
                report = Mock(data={})
                lab = Mock(work=work, node=dict(name="node"))
                lab.execute.return_value = b"guard"
                lab.get.return_value = dict(metadata={}, status=dict(
                    nodeInfo=dict(architecture="amd64", kernelVersion="linux", containerRuntimeVersion="cri"),
                    podIP="10.42.0.2", conditions=[dict(type="Ready", status="True")],
                    containerStatuses=[dict(restartCount=int(fault == "restart"))]))
                logs, delayed = [], []

                def kube(*args, **kwargs):
                    if "logs" in args:
                        return "\n".join(logs).encode()
                    if "cat" in args:
                        return digest(b"guard").encode()
                    if "/bin-test/test" not in args:
                        return b""
                    protocol, target, token = args[-3:]
                    line = f"{protocol} {target.split(':')[1]} {token}"
                    if "protected" in args:
                        if fault == "received":
                            logs.append(line)
                        if fault == "late":
                            delayed.append(line)
                        return fault.encode() if fault in ("echo", "connected", "unknown") else b"timeout"
                    logs.extend(delayed+[line])
                    return b"timeout" if fault == "dead" else b"echo"

                lab.kube.side_effect = kube
                with self.subTest(fault=fault):
                    if fault:
                        with self.assertRaises(Error):
                            sockets(lab, report)
                        self.assertEqual("incident" in report.data, fault in ("echo", "connected", "received", "late"))
                        self.assertEqual(len(report.data["fixture"]["attempts"]), 1)
                    else:
                        sockets(lab, report)
                        self.assertEqual([(r["protocol"], r["port"], r["capture"])
                                          for r in report.data["fixture"]["attempts"]],
                                         [(p, n, "complete") for p in ("tcp", "udp") for n in ("8080", "2049")])

    def test_selection(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from suite.__main__ import main
        from suite.authenticated import Fixture, STAGES
        from suite.regressions import CASES, GROUPS
        from suite.report import Report
        from suite.runner import run_cloud

        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            config = Path(home)/"config"
            config.touch(mode=0o600)
            args = ["--config", str(config)]
            with patch("suite.__main__.run_cloud", return_value=0) as dispatch:
                for case, extra in [("regressions", []), ("local", ["--all"]),
                                    ("regressions", ["--scenario", "bad"]),
                                    ("regressions", ["--scenario", "network", "--scenario", "recovery"]),
                                    ("regressions", ["--all", "--all"]),
                                    ("regressions", ["--group", "applications", "--all"])]:
                    with self.assertRaises(SystemExit):
                        main(["cloud", case, *args, *extra])
                dispatch.assert_not_called()
                options = [(["--scenario", s], (s,)) for s in CASES]
                options.extend((["--group", k], v) for k, v in GROUPS.items())
                for extra, expected in (options+[(["--all"], CASES)])*2:
                    self.assertEqual(main(["cloud", "regressions", *args, *extra]), 0)
                    self.assertEqual(dispatch.call_args.args[-1], expected)
                self.assertEqual(len({c.args[0].id for c in dispatch.call_args_list}), dispatch.call_count)
            config.write_text('{"shared":true}')
            with patch("suite.local.capacity") as cap:
                self.assertEqual(run_cloud(Report(), "regressions", config, CASES), 1)
                cap.assert_not_called()
            config.write_text("{}")
            release = Mock(evidence=dict(host="amd64"), archives=dict(backend="b", engine="e"))
            for fault in ("setup", "interrupt", "incident", "cleanup", "incomplete", ""):
                report = Report()

                def actions(fixture, consumer):
                    def probe():
                        if fault == "incident":
                            report.data["incident"] = dict(path="fixture")
                            raise Error("private-delivery")
                        if fault == "interrupt":
                            raise KeyboardInterrupt()
                    for name in STAGES:
                        if name == "sandbox":
                            yield name, lambda: fixture.case("network", probe)
                        elif name == "followup" and fault != "incomplete":
                            for label in CASES[1:]:
                                fixture.case(label, lambda: None)
                            yield name, lambda: None
                        else:
                            yield name, lambda: None

                with self.subTest(fault=fault), patch("suite.local.baseline", return_value=release), \
                        patch("suite.local.capacity"), patch("suite.local.cached"), patch("suite.local.Local"), \
                        patch("suite.local.VirtualMachine") as vm, patch.object(Fixture, "actions", actions):
                    env = vm.return_value
                    env.name, env.created, env.state = "guest", True, dict(node_image="image")
                    env.verify.return_value = dict(cluster="cluster", nodes=[])
                    if fault == "setup":
                        env.provision.side_effect = RuntimeError("private")
                    if fault == "cleanup":
                        env.destroy.side_effect = RuntimeError("private")
                    self.assertEqual(run_cloud(report, "regressions", config, CASES), int(bool(fault)))
                    env.destroy.assert_called_once()
                    group, = report.data["environments"]
                    self.assertFalse(group["releaseCredit"])
                    if fault in ("incident", "interrupt"):
                        self.assertEqual(group["checks"]["network"]["status"], "fail")
                        self.assertEqual(group["checks"]["recovery"]["status"], "skipped")
                    self.assertNotIn('"private"', report.path.read_text())

    @patch("suite.local.wait")
    def test_manifest(self, wait):
        from suite.local import Local
        from suite.regressions import compile_fixture
        from suite.release import digest
        lab = object.__new__(Local)
        lab.node = dict(name="node")
        lab.profile = Mock()
        lab.profile.read_text.return_value = '{"DNS":"10.43.0.10"}'
        lab.release = Mock(images=dict(engine="chosen"))
        lab.get = Mock(return_value=dict(spec=dict(nodeName="node", runtimeClassName="loomspan-guard"),
                                         status=dict(containerStatuses=[dict(restartCount=0)])))
        lab.kube = Mock(return_value=digest(b"guard").encode())
        lab.execute = Mock(return_value=b"guard")
        lab.apply = Mock()
        with TemporaryDirectory() as directory:
            lab.work = Path(directory)
            with patch.object(Path, "read_bytes", side_effect=FileNotFoundError), self.assertRaises(Error):
                compile_fixture(lab.work)
            with patch("suite.regressions.compile_fixture", return_value=b"fixture"):
                evidence = lab.engine_probe(persistent=True, scenario_grace=True, executor=True)
        self.assertEqual(evidence["fixture"], digest(b"fixture"))
        lab.start_engine()
        self.assertEqual(lab.apply.call_args_list[-1], lab.apply.call_args_list[-2])
        config = json.loads(lab.kube.call_args_list[0].kwargs["data"])
        self.assertTrue(config["immutable"])
        self.assertIn("PropertiesLauncher", config["data"]["java"])
        spec = lab.apply.call_args.args[2]
        c, = spec["containers"]
        self.assertNotIn("command", c)
        self.assertEqual(c["image"], "chosen")
        self.assertEqual(spec["runtimeClassName"], "loomspan-guard")
        self.assertEqual(c["volumeMounts"][-1], dict(name="executor", readOnly=True, mountPath="/suite"))
        self.assertTrue(c["securityContext"]["readOnlyRootFilesystem"])
        self.assertIn("--loomspan.observability.completion-grace-ttl=5s", c["args"])
        self.assertEqual(spec["volumes"][1]["persistentVolumeClaim"]["claimName"], "traces")


    @patch("suite.regressions.subprocess.run")
    def test_fixture_pins_and_scanning(self, javac):
        from io import BytesIO
        from zipfile import ZipFile
        from suite.regressions import archive, compile_fixture
        from suite.release import digest

        with TemporaryDirectory() as home, patch("suite.regressions.__file__", home+"/suite/suite/regressions.py"):
            root = Path(home)
            target = root/"loomspan-cloud/execution-engine/target"
            target.mkdir(parents=True)
            starter = b"starter"
            wrapper = archive({"BOOT-INF/lib/loomspan-spring-boot-starter-test.jar": starter})
            (target/"loomspan-cloud-execution-engine-test.jar").write_bytes(wrapper)
            proof = dict(wrapperSha256=digest(wrapper), starterSha256=digest(starter), frameworkCommit="ref")
            pin = target/"pinned-framework.json"
            for key in proof:
                pin.write_text(json.dumps(dict(proof, **{key: "other"})))
                with self.assertRaisesRegex(Error, "executor-build"):
                    compile_fixture(root, "ref")
            javac.assert_not_called()
            pin.write_text(json.dumps(proof))
            package = "ai/loomspan/cloud/engine/"
            name = package+"fixture/RegressionConfiguration.class"

            def compile_class(argv, **kwargs):
                self.assertIn("-proc:none", argv)
                self.assertTrue(str(argv[-1]).endswith("/fixtures/RegressionConfiguration.java"))
                output = Path(argv[argv.index("-d")+1])/name
                output.parent.mkdir(parents=True)
                output.write_bytes(b"compiled")

            javac.side_effect = compile_class
            with ZipFile(BytesIO(compile_fixture(root, "ref"))) as jar:
                self.assertIn(package, jar.namelist())
                self.assertEqual(jar.read(name), b"compiled")
                self.assertEqual([n for n in jar.namelist() if not n.endswith("/")], [name])


    def test_selected_actions(self):
        from contextlib import contextmanager
        from suite.authenticated import Fixture
        from suite.regressions import CASES, GROUPS
        for selection in ([(case,) for case in CASES]+list(GROUPS.values())+[CASES])*2:
            lab, session = Mock(), Mock()
            fixture = Fixture(lab)
            fixture.report = Mock()
            fixture.scenario_grace = True
            fixture.checks = {name: dict(status="skipped") for name in selection}
            seen = []

            @contextmanager
            def application(case):
                seen.append(case)
                yield Mock(app=case)

            session.scenarios.application = application
            actions = dict(fixture.actions(fixture.regressions))
            with self.subTest(selection=selection), patch("suite.regressions.membership") as membership, \
                    patch("suite.regressions.publication") as publication:
                actions["sandbox"]()
                actions["engine"]()
                fixture.regressions(session)
                self.assertEqual(lab.qualify.called, "network" in selection)
                self.assertEqual(lab.sandbox.called, "network" not in selection)
                self.assertEqual(lab.engine_probe.call_args.kwargs.get("executor", False),
                                 bool({"publication", "recovery"} & set(selection)))
                self.assertEqual(seen, [s for s in selection if s != "network"])
                self.assertEqual(membership.call_count, int("membership" in selection))
                self.assertEqual([c.args[1] for c in publication.call_args_list],
                                 [fixture if s == "recovery" else None for s in seen if s != "membership"])
                self.assertTrue(all(c["status"] == "pass" for c in fixture.checks.values()))


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and retained candidate")
class GuestLive(unittest.TestCase):
    def test_regressions(self):
        from suite.environment import locked
        from suite.regressions import CASES
        from suite.report import Report
        from suite.runner import run_cloud
        from suite.virtual import VirtualMachine

        with locked(), TemporaryDirectory() as directory:
            config = Path(directory)/"selection"
            config.touch(mode=0o600)
            candidate = os.environ["LOOMSPAN_CANDIDATE"]
            config.write_text(json.dumps(dict(source="checkout", candidate=candidate)))
            sentinel = Path(directory)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            ids, clusters, apps = set(), set(), set()
            for _ in range(2):
                report = Report()
                print(report.path, flush=True)
                with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                    code = run_cloud(report, "regressions", config, CASES)
                group, = report.data["environments"]
                self.assertEqual(sentinel.read_bytes(), original)
                self.assertEqual(group["cleanup"], "destroyed")
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                self.assertFalse(group["releaseCredit"])
                self.assertEqual(group["connectedGaps"], ["public-control", "supabase", "email"])
                self.assertNotRegex(report.path.read_text(), r"PRIVATE KEY|Bearer |nonowner@|sessionId")
                self.assertEqual(code, 0, group["gaps"])
                evidence = {s["scenario"]: s.get("evidence") for s in group["steps"]}
                ids.add(report.id)
                clusters.add(evidence["cluster"]["cluster"])
                self.assertEqual(evidence["release"]["candidate"], candidate)
                self.assertEqual(len(evidence["engine"]["fixture"]), 64)
                self.assertEqual(tuple(group["checks"]), CASES)
                self.assertTrue(all(c["status"] == "pass" for c in group["checks"].values()))
                self.assertEqual([a["capture"] for a in report.data["fixture"]["attempts"]], ["complete"]*4)
                for step in group["steps"][-3:]:
                    self.assertEqual(step["reset"], "complete")
                    apps.add(step["application"])
                for count, step in enumerate(group["steps"][-2:], 3):
                    self.assertEqual([o["matched"] for o in step["operations"] if o["operation"] == "invoke"],
                                     ["A"]+["B"]*(count-1))
                    self.assertEqual([p["outcome"] for p in step["publications"]], ["succeeded", "succeeded", "failed"])
                for key in ("pod", "instance"):
                    transition = group["steps"][-1]["replacement"]
                    self.assertNotEqual(transition["before"][key], transition["after"][key])
            self.assertEqual((len(ids), len(clusters), len(apps)), (2, 2, 6))
