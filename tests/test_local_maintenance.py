import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from suite.__main__ import main


class Maintenance(unittest.TestCase):
    @patch("suite.__main__.locked")
    @patch("suite.__main__.Report")
    @patch("suite.local.run_local", return_value=0)
    def test_selection(self, run, report, lock):
        with TemporaryDirectory() as home:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            for case in ("all", "reconcile", "settings", "backend", "engine", "reboot"):
                cfg.write_text(json.dumps(dict(source="checkout", candidate="a"*32, case=case)))
                self.assertEqual(main(["cloud", "local-maintenance", "--config", str(cfg)]), 0)
                run.assert_called_with(report.return_value, str(cfg), installed=True,
                                       authenticated=True, scenario_grace=True, maintenance=json.loads(cfg.read_text()))


    def test_blocking(self):
        from suite.docker import Error
        from suite.local import run_local
        from suite.local_install import STAGES
        from suite.local_maintenance import MaintenanceFixture, sequence
        from suite.report import Report
        from suite.runner import run_cloud
        from suite.scenarios import Scenarios
        from tests.test_scenarios import Cloud

        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local.VirtualMachine") as constructor, patch("suite.local.Local"), \
                patch("suite.local.capacity"), patch("suite.local.cached"), patch("suite.local.baseline") as load:
            cfg = Path(home)/"selection"
            cfg.touch(mode=0o600)
            base = dict(source="checkout", candidate="a"*32)
            vm = constructor.return_value
            vm.name = "guest"
            vm.created = False
            for data in (base, dict(base, case="bad"), dict(base, case=[]), dict(base, case="all", target="other"),
                         dict(base, case="all", source="external")):
                cfg.write_text(json.dumps(data))
                self.assertEqual(run_cloud(Report(), "local-maintenance", cfg), 1)
            cfg.write_text(json.dumps(dict(base, case="all")))
            modes = dict(installed=True, authenticated=True, scenario_grace=True,
                         maintenance=dict(base, case="reboot"))
            self.assertEqual(run_local(Report(), cfg, **modes), 1)
            modes.update(maintenance=dict(base, case="all", candidate="b"*32))
            self.assertEqual(run_local(Report(), cfg, **modes), 1)
            for key in ("qualify", "consumer", "regressions", "retry"):
                with self.assertRaises(Error):
                    run_local(Report(), cfg, **modes, **{key: True})
            vm.provision.assert_not_called()
            load.assert_not_called()
            vm.created = True
            vm.state = dict(node_image="guest")
            vm.verify.return_value = dict(cluster="cluster", nodes=[])
            load.return_value.evidence = dict(host="amd64")
            load.return_value.archives = dict(backend="a", engine="b")
            for failure in ("tools", "network", "baseline", "settings", "interrupt", "cleanup", ""):
                cloud = Cloud()
                seen = []

                def transition(key, app):
                    seen.append(key)
                    if failure == "interrupt" and key == "backend":
                        raise KeyboardInterrupt()
                    if failure == key:
                        raise RuntimeError("private-canary")

                def actions(fixture, consumer):
                    fixture.transition = transition

                    def execute(key):
                        if key == "check":
                            return {}, 0
                        if key == "isolation":
                            fixture.case("network", lambda: transition("network", None))
                        elif key == "followup":
                            with Scenarios(cloud, fixture.report, fixture.steps, "u1-sales") as run:
                                consumer(Mock(scenarios=run))
                        elif failure == key == "tools":
                            raise Error("setup-failure")

                    for key in STAGES:
                        yield key, lambda: execute(key)

                vm.destroy.side_effect = Error("cleanup") if failure == "cleanup" else None
                with self.subTest(failure=failure), patch.object(MaintenanceFixture, "actions", actions):
                    report = Report()
                    self.assertEqual(run_cloud(report, "local-maintenance", cfg), int(bool(failure)))
                    group, = json.loads(report.path.read_text())["environments"]
                    checks = group["checks"]
                    self.assertNotIn("private-canary", report.path.read_text())
                    self.assertEqual(group["cleanup"], "failed" if failure == "cleanup" else "destroyed")
                    expected = sequence("all")
                    blocker = "backend" if failure == "interrupt" else failure
                    stop = 0 if failure == "tools" else (expected.index(blocker)+1 if blocker in expected
                                                          else len(expected))
                    self.assertEqual(tuple(seen), expected[:stop])
                    for key in expected[stop:]:
                        self.assertEqual(checks[key], dict(reason="blocked-by-"+blocker, status="skipped"))
                    if stop > 1:
                        self.assertEqual(group["steps"][-1]["reset"], "complete")
                        self.assertEqual(cloud.deleted, [cloud.app])
                    if blocker in expected:
                        self.assertEqual(checks[blocker]["status"], "fail")

    @patch("suite.scenarios.time.sleep")
    def test_preservation(self, sleep):
        from suite.docker import Error
        from suite.local_maintenance import LIMITS, Persistence
        from suite.regressions import pack
        from suite.report import Report
        from suite.scenarios import Scenarios
        from tests.test_scenarios import Cloud

        for failure in ("", "member", "permission", "variable", "receipt", "version", "revision", "application",
                        "stale", "missing", "cursor", "routing", "session", "reused", "result", "timeout", "quota"):
            rows, calls, tokens, values = [], [], [], []
            cloud = Cloud()
            fault = ""

            def request(role, method, path, body=None):
                op = path.rsplit("/", 1)[-1]
                calls.append(op)
                if method == "PUT":
                    if op == "variables":
                        values.append(body["value"])
                    return 204, None
                if op == "members":
                    return 200, dict(members=[dict(email="owner@example.test", role="Owner"),
                                            dict(email="nonowner@example.test",
                                                 role="Caller" if fault == "member" else "Manager")])
                if op == "variables":
                    self.assertEqual(role, "nonowner")
                    if fault == "permission":
                        return 404, None
                    return 200, dict(variables=[dict(name="suite.release", configured=fault != "variable")])
                if op == "quotas":
                    return 200, {k: dict(effectiveLimitBytes="5" if fault == "quota" else "7",
                                         usedBytes=str(len(calls))) for k in LIMITS}
                if op == "staging":
                    self.assertEqual(body, pack(cloud.app, "{$var: suite.release}"))
                    body = cloud.app.encode()
                if op == "invoke":
                    tokens.append(body["input"]["text"])
                    rows.append(dict(arguments=body["input"], skill="echo", at=str(len(tokens)), interface="REST",
                                     email="owner@example.test", routingDecision="Engine selected"))
                    session = "" if fault == "session" else "session-canary"+str(1 if fault == "reused" else len(rows))
                    result = "result-canary" if fault == "result" else values[0]+"/"+tokens[-1]
                    return 200, dict(sessionId=session, result=result)
                if op.startswith("invocation-history"):
                    if fault == "cursor":
                        return 200, dict(entries=[], nextCursor="loop")
                    if fault == "missing":
                        return 200, dict(entries=[], nextCursor=None)
                    page = [dict(row) for row in rows]
                    if fault == "stale":
                        page[0]["at"] = "other"
                    if fault == "routing" and len(page) > 1:
                        page[-1]["routingDecision"] = "Rejected"
                    if len(page) > 1 and "?" not in op:
                        return 200, dict(entries=page[:1], nextCursor="private+cursor")
                    return 200, dict(entries=page[1:] if "?" in op else page, nextCursor=None)
                code, data = cloud.request(role, method, path, body)
                if op == "packs":
                    data.update(staged=[dict(current=True, stagedRevisionId="bad" if fault == "revision" else cloud.app)])
                    if fault == "version":
                        data["published"][0]["current"] = False
                if "/requests/" in path and fault == "receipt":
                    data.update(status="failed")
                if op == "status" and "sales" not in path and code == 200:
                    if fault == "timeout":
                        data.update(servingStatus="temporarily_unavailable")
                    if fault == "application":
                        data.update(applicationId="other")
                return code, data

            with self.subTest(failure=failure), TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
                report = Report()
                steps = []
                report.data["environments"].append(dict(steps=steps, cleanup="destroyed"))
                with Scenarios(Mock(request=request), report, steps, "u1-sales") as run:
                    with run.application("maintenance") as app:
                        state = Persistence(app)
                        self.assertEqual(state.verify()["history"], 1)
                        fault = failure
                        if failure:
                            with self.assertRaises(Error):
                                state.verify()
                        else:
                            self.assertEqual(state.verify()["history"], 2)
                        self.assertEqual(len(tokens), 2 if failure in ("", "result", "session", "reused", "routing") else 1)
                        self.assertEqual(len(set(tokens)), len(tokens))
                        self.assertEqual(len(values), 1)
                        self.assertEqual(calls.count("publish"), 1)
                for marker in ["session-canary", "result-canary", "owner@", "private+cursor", *tokens, *values]:
                    self.assertNotIn(marker, report.path.read_text())


    @patch("suite.local_maintenance.subprocess.run")
    @patch("suite.scenarios.time.sleep")
    def test_reconcile_settings(self, sleep, run):
        import subprocess
        from uuid import uuid4
        from suite.docker import Error
        from suite.local_maintenance import MaintenanceFixture, LIMITS, MGMT, HOST, CONFIG

        lab = Mock()
        fixture = MaintenanceFixture(lab)
        lab.release.images = dict(backend="derived-backend", engine="derived-engine")
        lab.command.return_value = ["installer"], {}
        lab.execute.side_effect = [b"", b"HH", b"HH", b"HHHH", b"", b"H", b"", b""]
        run.return_value = Mock(returncode=0, stdout=("Context: default\nFull Cloud is ready. Console URL: https://"+
                                                    HOST).encode(), stderr=b"")
        for _ in range(2):
            fixture.reconcile()
        lab.command.assert_called_with("reconcile", "--backend-image", "derived-backend",
                                       "--engine-image", "derived-engine", "--rollout-timeout", "180s")
        run.assert_called_with(["installer"], env={}, capture_output=True, stdin=subprocess.DEVNULL, timeout=600)
        with self.assertRaisesRegex(Error, "reconcile-control"):
            fixture.reconcile()
        run.return_value.stderr = b"installer-canary"
        with self.assertRaisesRegex(Error, "unexpected-readiness"):
            fixture.reconcile()
        run.side_effect = subprocess.TimeoutExpired("private", 600)
        with self.assertRaises(subprocess.TimeoutExpired):
            fixture.reconcile()

        fixture.disposable = Mock()
        identity = str(uuid4())
        pod = dict(metadata=dict(uid=identity), status=dict(conditions=[dict(type="Ready", status="True")]))
        fixture.get = Mock(side_effect=[pod, pod, None]*3)
        seed = CONFIG.encode()
        updated = seed+b"reloadable: {}\n"
        for bad in (False, True):
            fixture.expected = seed
            lab.kube = Mock(side_effect=[json.dumps(pod), seed, b"", seed if bad else updated, b""])
            if bad:
                with self.assertRaisesRegex(Error, "config-write"):
                    fixture.settings_file("settings", updated)
            else:
                fixture.settings_file("settings", updated)
            create, read, write, verify, remove = lab.kube.call_args_list
            payload = json.loads(create.kwargs["data"])
            self.assertEqual(payload["metadata"]["namespace"], MGMT)
            spec = payload["spec"]
            self.assertFalse(spec["automountServiceAccountToken"])
            self.assertEqual(spec["volumes"], [dict(name="data", persistentVolumeClaim=dict(claimName="loomspan-data"))])
            writer, = spec["containers"]
            self.assertEqual(writer["volumeMounts"], [dict(name="data", mountPath="/config", subPath="config",
                                                           readOnly=False)])
            self.assertEqual(writer["imagePullPolicy"], "Never")
            self.assertIn("mktemp ./settings", write.args[-1])
            self.assertIn('chown 0:10001 "$file"; chmod 0640 "$file"; mv "$file" cloud.yaml', write.args[-1])
            self.assertEqual(write.kwargs["data"], updated)
            self.assertEqual(json.loads(remove.kwargs["data"])["preconditions"]["uid"], identity)
        fixture.expected = updated
        lab.kube = Mock(side_effect=[json.dumps(pod), seed, b""])
        with self.assertRaisesRegex(Error, "config-drift"):
            fixture.settings_file("reboot")
        fixture.expected = seed
        fixture.settings_file = Mock()
        initial = dict.fromkeys(LIMITS, "7")
        fixture.state = Mock(limits=initial, app=Mock(app="u1-demo"))
        changed = dict(initial, manualUploads="12345678")
        with patch("suite.local_maintenance.limits", return_value=initial), self.assertRaisesRegex(Error, "timeout"):
            fixture.change()
        with patch("suite.local_maintenance.limits", return_value=dict(changed, eligiblePackHistory="0")), \
                self.assertRaisesRegex(Error, "quota-drift"):
            fixture.change()
        with patch("suite.local_maintenance.limits", side_effect=[initial, changed]):
            fixture.change()
        self.assertEqual(fixture.state.limits, changed)
        fixture.settings_file.assert_called_with("settings", seed+b"reloadable:\n  application-overrides:\n"
                                                 b"    u1-demo:\n      manual-upload-bytes: 12345678\n")

    def test_snapshot(self):
        from suite.local_maintenance import MaintenanceFixture, compare, ROLES
        from suite.docker import Error
        from copy import deepcopy

        old = dict(boot="first", instance="engine1")
        for role in ROLES:
            old[role] = dict(pod=role, container="old", restarts=0)
        for action in ("reconcile-1", "settings", "backend", "engine", "reboot"):
            new = deepcopy(old)
            if action in ("engine", "reboot"):
                new.update(instance="engine2")
            if action == "reboot":
                new.update(boot="second")
                for role in ROLES:
                    new[role].update(container="fresh")
            if action in ROLES:
                new[action].update(container="fresh", pod="replacement")
            compare(old, new, action)
            for field in ("boot", "instance"):
                with patch.dict(new, {field: old[field] if new[field] != old[field] else "wrong"}), \
                        self.assertRaises(Error):
                    compare(old, new, action)
            for role in ROLES:
                fields = ("container",) if action == "reboot" else (("container", "pod") if role == action
                                                                    else ("container", "pod", "restarts"))
                for key in fields:
                    wrong = old[role][key] if role == action or action == "reboot" else "wrong"
                    with patch.dict(new[role], {key: wrong}), self.assertRaises(Error):
                        compare(old, new, action)

        fixture = MaintenanceFixture(Mock())
        fixture.lab.env.boot_id.return_value = old["boot"]
        fixture.previous = old
        fixture.identity = dict(cluster="first", revision="guard", storage="volume",
                                workloads={role: dict(old[role], controller="rs") for role in ROLES})
        fixture.inspect = Mock(return_value=deepcopy(fixture.identity))
        fixture.fingerprint = "issuer"
        fixture.jwks = Mock(return_value="issuer")
        fixture.observe = Mock(return_value=old["instance"])
        fixture.original = ("secret-canary", "database")
        fixture.private_state = Mock(return_value=fixture.original)
        fixture.settings_file = Mock()
        for field in ("cluster", "revision", "storage"):
            with patch.dict(fixture.inspect.return_value, {field: "wrong"}), self.assertRaises(Error):
                fixture.snapshot("settings")
        with patch.object(fixture, "jwks", return_value="wrong"), self.assertRaises(Error):
            fixture.snapshot("settings")
        for wrong in (("changed", "database"), ("secret-canary", "rebound")):
            with patch.object(fixture, "private_state", return_value=wrong), self.assertRaises(Error):
                fixture.snapshot("settings")
        self.assertEqual(fixture.snapshot("settings"), old)

    def guest(self, action):
        from suite.local_maintenance import MaintenanceFixture
        from suite.virtual import VirtualMachine

        env = object.__new__(VirtualMachine)
        env.created, env.name, env.verify = True, "cloud-run", Mock(return_value=True)
        env.state = dict(server="owned", external=False)
        fixture = MaintenanceFixture(Mock(env=env, server="owned"))
        fixture.report = Mock(id="run")
        fixture.checks = {action: dict(status="running")}
        return fixture

    def test_replacement(self):
        from uuid import uuid4
        from suite.local_maintenance import ROLES
        from suite.docker import Error

        for role, (ns, name) in ROLES.items():
            fixture = self.guest(role)
            deployment, controller, target = (str(uuid4()) for _ in range(3))
            fixture.identity = dict(workloads={role: dict(deployment=deployment, controller=controller, pod=target)})
            ref = dict(name="rs", kind="ReplicaSet", uid=controller, apiVersion="apps/v1", controller=True)
            parent = dict(ref, kind="Deployment", name=name, uid=deployment)
            rs = dict(metadata=dict(uid=controller, ownerReferences=[parent]))
            pod = dict(metadata=dict(uid=target, ownerReferences=[ref], name=name+"-abc"),
                       status=dict(conditions=[dict(type="Ready", status="True")]))
            for target_dict, changes in [(parent, dict(name="wrong")), (ref, dict(uid="wrong")),
                                         (pod["metadata"], dict(deletionTimestamp="now")),
                                         (fixture.checks[role], dict(status="skipped"))]:
                fixture.get = Mock(side_effect=[[pod], rs])
                with patch.dict(target_dict, changes), self.assertRaises(Error):
                    fixture.replace_role(role)
                fixture.lab.kube.assert_not_called()
            fixture.get = Mock(side_effect=[[pod], rs, [dict(pod, metadata=dict(uid=str(uuid4())))]])
            fixture.replace_role(role)
            args, kwargs = fixture.lab.kube.call_args
            self.assertEqual(args, ("delete", "--raw=/api/v1/namespaces/"+ns+"/pods/"+name+"-abc", "-f", "-"))
            self.assertEqual(json.loads(kwargs["data"])["preconditions"], dict(uid=target))

    @patch("suite.scenarios.time.sleep")
    def test_reboot(self, sleep):
        from suite.docker import Error
        fixture = self.guest("reboot")
        lab = fixture.lab
        env = lab.env
        env.command = Mock(return_value=b"bad-boot-id")
        with self.assertRaises(Error):
            env.boot_id()
        for target, key, bad in ((env, "created", False), (env, "name", "other"), (lab, "server", "other"),
                                 (lab, "env", Mock()), (env, "verify", Mock(side_effect=Error("node-identity")))):
            with patch.object(target, key, bad), self.assertRaises(Error):
                fixture.reboot()
        with patch.dict(env.state, external=True), self.assertRaises(Error):
            fixture.reboot()
        with patch.dict(fixture.checks["reboot"], status="pass"), self.assertRaises(Error):
            fixture.reboot()
        lab.execute.assert_not_called()
        fixture.previous = dict(boot="first", engine=dict(container="old"), backend=dict(container="old"))
        env.boot_id = Mock(return_value="first")

        with self.assertRaisesRegex(Error, "timeout"):
            fixture.reboot()
        lab.execute.assert_called_once_with("systemd-run", "--on-active=3s", "/usr/bin/systemctl", "reboot")
        env.boot_id.side_effect = ["first", "second"]
        fixture.jwks = Mock(return_value="same")
        fixture.fingerprint = "same"
        fixture.workload = Mock(return_value=dict(status=dict(containerStatuses=[dict(containerID="new")])))
        fixture.receiver = Mock()
        fixture.ingress_trust = Mock()
        fixture.initialize = fixture.database = fixture.promotion = Mock()
        fixture.reboot()
        fixture.receiver.assert_called_once()
        fixture.ingress_trust.assert_called_once()
        fixture.initialize.assert_not_called()
        self.assertIn("/etc/loomspan/issuer/state/ca.pem", lab.execute.call_args_list[-2].args[-1])


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and retained candidate")
class GuestLive(unittest.TestCase):
    def test_maintenance(self):
        from suite.environment import locked
        from suite.local_maintenance import sequence
        from suite.report import Report
        from suite.runner import run_cloud
        from suite.virtual import VirtualMachine

        with locked(), TemporaryDirectory() as home:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            sentinel = Path(home)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            for case in ("all", "reconcile"):
                cfg.write_text(json.dumps(dict(source="checkout", candidate=os.environ["LOOMSPAN_CANDIDATE"],
                                               case=case)))
                report = Report()
                print(report.path, flush=True)
                with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                    code = run_cloud(report, "local-maintenance", cfg)
                group, = report.data["environments"]
                self.assertEqual(sentinel.read_bytes(), original)
                failures = [(step["scenario"], step.get("reason")) for step in group["steps"]
                            if step["status"] in ("unmet", "fail")]
                self.assertEqual(group["cleanup"], "destroyed", failures)
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                self.assertFalse(group["releaseCredit"])
                self.assertNotRegex(report.path.read_text(), r"PRIVATE KEY|Bearer |owner@|sessionId|CRYPTO_KEY_VALUE")
                self.assertEqual(code, 0, failures)
                self.assertEqual(group["steps"][-1]["reset"], "complete")
                checks = group["checks"]
                self.assertEqual(tuple(checks), sequence(case))
                self.assertTrue(all(v["status"] == "pass" for v in checks.values()))
                for count, key in enumerate(sequence(case)[1:], 1):
                    item = checks[key]
                    self.assertEqual(item["history"], count)
                    self.assertTrue(item["firstInvocation"] and item["guarded"])
                    if count > 1:
                        self.assertEqual(item["before"], previous)
                    previous = item["after"]
                if case == "all":
                    self.assertNotEqual(checks["baseline"]["limits"], checks["settings"]["limits"])
                    self.assertEqual(checks["settings"]["limits"], checks["reboot"]["limits"])
                    self.assertNotEqual(checks["baseline"]["after"]["boot"], previous["boot"])
