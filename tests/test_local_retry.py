import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from suite.__main__ import main


class Retry(unittest.TestCase):
    @patch("suite.__main__.locked")
    @patch("suite.__main__.Report")
    @patch("suite.local.run_local", return_value=0)
    def test_retry_dispatch(self, run, report, lock):
        with TemporaryDirectory() as home:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            cfg.write_text(json.dumps(dict(source="checkout", candidate="a"*32, case="missing-issuer")))
            self.assertEqual(main(["cloud", "local-retry", "--config", str(cfg)]), 0)
            run.assert_called_once_with(report.return_value, str(cfg), installed=True,
                                        authenticated=True, retry="missing-issuer")

    def test_invalid_selection(self):
        from suite.runner import run_cloud
        from suite.report import Report
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local.VirtualMachine") as vm:
            cfg = Path(home)/"config"
            cfg.touch(mode=0o600)
            data = dict(source="checkout", candidate="a"*32)
            for extra in ({}, dict(case="missing-issuer", target="canary"),
                          dict(case="network", source="published"), dict(case="other"), dict(case=[])):
                cfg.write_text(json.dumps(dict(data, **extra)))
                report = Report()
                self.assertEqual(run_cloud(report, "local-retry", cfg), 1)
                self.assertNotIn("canary", report.path.read_text())
            vm.assert_not_called()

    def test_fault_evidence(self):
        from suite.local_retry import (diagnostic, DIAGNOSTICS, PROMPT, DATABASE, INTERRUPT,
                                       quota_denied, startup, Error)
        for case, cause in DIAGNOSTICS.items():
            prompted = case in (*DATABASE, *INTERRUPT, "storage")
            output = b"Context: default\r\n"+(PROMPT+b"\r\n" if prompted else b"")+cause.encode()
            code = -9 if case in INTERRUPT else 1
            diagnostic(code, output, cause, prompted, case in INTERRUPT)
            if case in DATABASE:
                both = cause.replace(": ", ": loomspan-engine/deployment/execution-engine, ")
                self.assertEqual(diagnostic(code, output.replace(cause.encode(), both.encode()), cause, True), both)
                deadline = output.replace(cause.encode(), b"kubectl get: context deadline exceeded")
                with self.assertRaisesRegex(Error, "^unexpected-kubectl-read-deadline$"):
                    diagnostic(code, deadline, cause, True)
            for wrong, text in [(0, output), (code, output+b"canary"), (1, b"timeout"),
                                (code, b"Context: default\nnode other control probe: DNS check failed")]:
                with self.subTest(case=case), self.assertRaises(Error) as exc:
                    diagnostic(wrong, text, cause, prompted, case in INTERRUPT)
                self.assertNotIn("canary", str(exc.exception))
        line = (b'persistentvolumeclaims "loomspan-history" is forbidden: exceeded quota: suite-capacity, '
                b'requested: requests.storage=1Gi, used: requests.storage=0, limited: requests.storage=512Mi')
        quota_denied(line)
        for match in [b"loomspan-history", b"suite-capacity", b"1Gi", b"512Mi", b"forbidden"]:
            with self.assertRaises(Error):
                quota_denied(line.replace(match, b"other"))
        for case, reason in zip(DATABASE, [b"check PostgreSQL reachability, login and TLS trust",
                                           b"PostgreSQL SQLSTATE 28P01"]):
            line = b'msg="Cloud startup waiting for PostgreSQL" stage=database reason="'+reason+b'"'
            startup(line, case)
            for bad, data in [(case, b"timeout"), (case, line.replace(reason, b"TLS")),
                              (case, line.replace(b"database", b"migration")),
                              (DATABASE[1-DATABASE.index(case)], line)]:
                with self.assertRaises(Error):
                    startup(data, bad)

    def test_pending_backend(self):
        from suite.local_retry import RetryFixture, Error
        from uuid import uuid4
        pod, rs, dep = [str(uuid4()) for _ in range(3)]

        def owned(identity, kind, parent):
            ref = dict(kind=kind, uid=parent, name="rs", controller=True)
            return dict(metadata=dict(uid=identity, name="loomspan-cloud-test", ownerReferences=[ref]),
                        status={})

        fixture = RetryFixture(Mock())
        fixture.selected = "database-offline"
        fixture.database_passwords = {"Y2FuYXJ5"}
        fixture.engine = Mock()
        fixture.offline = Mock(return_value=True)
        fixture.kube = Mock(return_value=b'Cloud startup waiting for PostgreSQL stage=database '
                                         b'reason="check PostgreSQL reachability, login and TLS trust"')
        child = owned(pod, "ReplicaSet", rs)
        parent = owned(rs, "Deployment", dep)
        for target, wrong in [(child, True), (parent, True), (child, False)]:
            fixture.get = Mock(side_effect=[owned(dep, "", ""), [child], parent,
                                            owned(rs if wrong else pod, "", "")])
            if wrong:
                with patch.dict(target["metadata"], uid=str(uuid4())), self.assertRaises(Error):
                    fixture.pending_backend()
            else:
                fixture.pending_backend()
                self.assertEqual(fixture.pending[1], pod)
        for leak in (b"canary", b"Y2FuYXJ5"):
            fixture.get = Mock(side_effect=[owned(dep, "", ""), [child], parent, owned(pod, "", "")])
            with patch.object(fixture, "kube", return_value=fixture.kube.return_value+b"\n"+leak), \
                    self.assertRaisesRegex(Error, "^database-secret-disclosure$"):
                fixture.pending_backend()

    def test_unexpected_prompt_origin(self):
        from suite.local_retry import RetryFixture, Error
        fixture = RetryFixture(Mock())
        fixture.group = {}
        fixture.selected = "network"
        fixture.initialization = Mock(return_value=([], {}))
        with patch("suite.local_retry.terminal", side_effect=Error("unexpected-prompt")), \
                self.assertRaisesRegex(Error, "^unexpected-prompt$"):
            fixture.observe_action(fixture.observe_fault)
        self.assertEqual(fixture.group["origin"], "cloud-contract")

    def test_interrupt(self):
        from suite.local_retry import forwarding, Error, terminal, PROMPT
        import sys
        with TemporaryDirectory() as root:
            work = Path(root)
            proxy = work/"kubectl"
            proxy.write_text("#!/bin/sh\nexec /bin/cat\n")
            proxy.chmod(0o700)
            password = work/"password"
            password.touch(mode=0o600)
            password.write_text("canary")
            env = dict(PATH=root, SUITE_CASE="partial")
            script = f"""import os,subprocess,termios
attrs=termios.tcgetattr(0)
attrs[3] &= ~termios.ECHO
termios.tcsetattr(0,termios.TCSANOW,attrs)
os.write(2,{PROMPT!r})
assert input()=="canary"
subprocess.run(["kubectl","--context","default","create","-f","-"],
 input=b'{{"kind":"Secret","metadata":{{"namespace":"loomspan-management","name":"loomspan-variable-encryption-key"}}}}')
"""
            with forwarding(work, "partial") as trigger:
                code, out = terminal([sys.executable, "-c", script], env, password, trigger=trigger, timeout=5)
                self.assertEqual(code, -9)
                self.assertNotIn(b"canary", out)
            self.assertIn("/bin/cat", proxy.read_text())
            for script, trigger, reason in [("pass", lambda: False, "missed-interruption"),
                                            ("pass", lambda: True, "early-interruption"),
                                            ("import time;time.sleep(2)", lambda: False, "installer-timeout"),
                                            ("print("+repr(PROMPT.decode())+")", None, "unexpected-prompt")]:
                with self.assertRaisesRegex(Error, reason):
                    terminal([sys.executable, "-c", script], env, None, trigger=trigger, timeout=.3)

    def test_preservation(self):
        from copy import deepcopy
        from uuid import uuid4
        from suite.local_retry import ORDER, checkpoints, preservation, Error, RetryFixture
        entries = [dict(Name=name, UID=str(uuid4())) if "/" in name else dict(Name=name, Facts=dict(uid="x"))
                   for name in ORDER]
        objects = {row["Name"]:(row["UID"], b"private") for row in entries if "UID" in row}
        state = dict(metadata=dict(uid=str(uuid4())), data={})

        def read(rows, size):
            state["data"]["bootstrap.json"] = json.dumps(dict(Version=1, Entries=rows, Inputs=dict(x=1),
                                                              Complete=size == len(ORDER)))
            return checkpoints(state, objects, size)

        partial = read(entries[:2], 2)
        partial["objects"] = {k:objects[k] for k in ORDER[:3]}
        del objects[ORDER[3]]
        full = read(entries, len(ORDER))
        preservation(partial, full)
        for rows in [entries[:-1], entries[::-1], entries+entries, entries[1:], entries[:1]*len(ORDER)]:
            with self.assertRaises(Error):
                read(rows, len(ORDER))
        for field in ["state", "inputs", "entries"]:
            with self.assertRaises(Error):
                preservation(partial, dict(full, **{field:None if field != "entries" else []}))
        for key in [ORDER[0], ORDER[1], ORDER[2], ORDER[5]]:
            changed = deepcopy(full)
            changed["objects"][key] = (objects[key][0], b"other")
            with self.assertRaises(Error):
                preservation(full, changed)
        fixture = RetryFixture(Mock())
        for kind in ("Volume", "PersistentVolume", "PersistentVolumeClaim"):
            fixture.kube = Mock(return_value=json.dumps(dict(items=[
                dict(kind=kind, metadata=dict(name="dup", uid=str(uuid4()))) for _ in range(2)])))
            with self.assertRaises(Error):
                fixture.storage_inventory()

    def test_cleanup(self):
        from suite.local_retry import RetryFixture, Contract, Error
        from suite.runner import run_cloud
        from suite.report import Report
        from uuid import uuid4
        fixture = RetryFixture(Mock())
        fixture.owned = Mock()
        fixture.get = Mock(return_value=dict(metadata=dict(uid=str(uuid4()))))
        with self.assertRaisesRegex(Error, "foreign-control"):
            fixture.patch("secret", "ns", "name", str(uuid4()), "/data/key", "a", "b")
        fixture.lab.kube.assert_not_called()
        identity = fixture.get.return_value["metadata"]["uid"]
        fixture.patch("secret", "ns", "name", identity, "/data/key", "a", "b")
        fixture.delete("ns", "pods", "name", identity)
        patch_call, delete_call = fixture.lab.kube.call_args_list
        self.assertEqual(json.loads(patch_call.kwargs["data"])[0]["value"], identity)
        self.assertEqual(json.loads(delete_call.kwargs["data"])["preconditions"]["uid"], identity)
        with TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch("suite.local.VirtualMachine") as vm, patch("suite.local.Local"), \
                patch("suite.local.capacity"), patch("suite.local.cached"), \
                patch("suite.local.baseline") as baseline:
            cfg = Path(home)/"cfg"
            cfg.touch(mode=0o600)
            cfg.write_text(json.dumps(dict(source="checkout", candidate="a"*32, case="network")))
            baseline.return_value.evidence = dict(host="amd64")
            baseline.return_value.archives = dict(backend="a", engine="b")
            vm.return_value.name = "guest"
            vm.return_value.created = True
            vm.return_value.state = dict(node_image="image")
            vm.return_value.verify.return_value = dict(nodes=[], cluster="local")
            for failure in ("interrupt", "restore", "contract", "unreachable"):
                events = []

                def actions(fixture, consumer):
                    from suite.local_retry import stages
                    fixture.selected = "network"
                    for name in stages("network"):
                        if name == "fault":
                            yield name, lambda: fixture.observe_action(fixture.fault)
                        else:
                            yield name, lambda: ({}, 0) if name == "check" else None

                def inject(fixture):
                    def restore():
                        if failure == "restore":
                            self.assertIn("expectedFault", fixture.report.path.read_text())
                            raise RuntimeError("secret-canary")
                        events.append("restore")
                    fixture.restore = restore

                def observe():
                    if failure == "interrupt":
                        raise KeyboardInterrupt()
                    if failure == "contract":
                        raise Contract("preflight-mutation")
                    if failure == "unreachable":
                        raise RuntimeError("secret-canary")
                    return dict(expected=True)

                def destroy():
                    events.append("destroy")
                    if failure == "unreachable":
                        raise RuntimeError("secret-canary")

                vm.return_value.destroy.side_effect = destroy
                with patch.object(RetryFixture, "actions", actions), patch.object(RetryFixture, "inject", inject), \
                        patch.object(RetryFixture, "observe_fault", side_effect=observe):
                    report = Report()
                    self.assertEqual(run_cloud(report, "local-retry", cfg), 1)
                    self.assertNotIn("secret-canary", report.path.read_text())
                    group, = report.data["environments"]
                    self.assertEqual(group["gaps"][:3], ["fault", "correction", "retry"])
                    self.assertEqual(group["origin"] == "cloud-contract", failure == "contract")
                    self.assertEqual(group["cleanup"] == "failed", failure == "unreachable")
                    self.assertEqual(group["restoration"] == "failed", failure == "restore")
                    self.assertEqual(events, ["destroy"] if failure == "restore" else ["restore", "destroy"])

    def test_repeat_receipt(self):
        from unittest.mock import MagicMock
        from suite.local_retry import RetryFixture, Contract
        fixture = RetryFixture(Mock())
        fixture.selected = "repeat"
        fixture.report = Mock()
        fixture.prefix = dict(state="id", inputs={}, entries=[], objects={})
        fixture.snapshot = Mock(return_value=fixture.prefix)
        fixture.inputs_before = {}
        fixture.protected = Mock(return_value={})
        fixture.health = Mock()
        fixture.retry = Mock(return_value=dict(ready=True))
        session = MagicMock()
        app = session.scenarios.application.return_value.__enter__.return_value
        app.path = "/app"
        app.publish.return_value = dict(requestId="original", targetVersion="1")
        with patch("suite.local_retry.verify") as invoke:
            for receipt in (None, dict(requestId="new", targetVersion="1"), dict(requestId="original")):
                fixture.group = {}
                app.call.return_value = receipt
                with self.assertRaisesRegex(Contract, "receipt-changed"):
                    fixture.exercise(session)
                self.assertEqual(fixture.group["origin"], "cloud-contract")
                self.assertEqual(fixture.group["repeat"], "failed")
                invoke.assert_called_once_with(app, "A", app.publish.return_value)
                invoke.reset_mock()

    def test_foreign_checkpoint(self):
        from uuid import uuid4
        from suite.local_retry import RetryFixture, Contract, OWNER
        fixture = RetryFixture(Mock())
        fixture.selected = "partial"
        fixture.get = Mock(side_effect=[
            dict(metadata=dict(uid=str(uuid4()))),
            dict(metadata=dict(uid=str(uuid4()), annotations={OWNER: str(uuid4())}))])
        with self.assertRaisesRegex(Contract, "foreign-object"):
            fixture.snapshot(2)

    def test_guard_and_input_drift(self):
        from suite.local_retry import RetryFixture, Error, GUARD
        fixture = RetryFixture(Mock())
        fixture.revision = "a"*64
        fixture.group = dict(restoration="verified")
        fixture.owned = Mock(return_value=dict(labels={GUARD:"wrong"}))
        fixture.get = Mock(return_value=dict(metadata={}, status=dict(
            conditions=[dict(type="Ready", status="True")])))
        fixture.inputs_before = dict(postgres="old")
        fixture.protected = Mock(return_value=dict(postgres="new"))
        with self.assertRaisesRegex(Error, "correction"):
            fixture.correction()
        fixture.owned.return_value["labels"][GUARD] = fixture.revision[:60]
        with self.assertRaisesRegex(Error, "correction"):
            fixture.correction()


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and retained candidate")
class GuestLive(unittest.TestCase):
    def run_case(self, case):
        from suite.environment import locked
        from suite.report import Report
        from suite.runner import run_cloud
        from suite.virtual import VirtualMachine

        with locked(), TemporaryDirectory() as home:
            cfg = Path(home)/"selection"
            cfg.touch(mode=0o600)
            sentinel = Path(home)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            candidate = os.environ["LOOMSPAN_CANDIDATE"]
            with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                cfg.write_text(json.dumps(dict(source="checkout", candidate=candidate, case=case)))
                report = Report()
                print(case, report.path, flush=True)
                code = run_cloud(report, "local-retry", cfg)
                group, = report.data["environments"]
                self.assertEqual(sentinel.read_bytes(), original)
                self.assertEqual(group["cleanup"], "destroyed")
                self.assertFalse(VirtualMachine(group["name"]).path.exists())
                self.assertFalse(group["releaseCredit"])
                self.assertNotRegex(report.path.read_text(), r"PRIVATE KEY|Bearer |nonowner@|sessionId|CRYPTO_KEY_VALUE")
                self.assertEqual(group["case"], case)
                self.assertEqual(code, 0, [(s["scenario"], s["reason"]) for s in group["steps"]
                                           if s["status"] != "pass"])
                if case == "repeat":
                    self.assertEqual(group["repeat"], "verified")
                else:
                    self.assertIn(group["restoration"], ("verified", "not-required"))
                    self.assertTrue(group["expectedFault"]["suiteAdvice"])
                if case != "conflict":
                    self.assertEqual(group["steps"][-1]["reset"], "complete")
                    self.assertEqual([op["matched"] for op in group["steps"][-1]["operations"]
                                      if op["operation"] == "invoke"], ["A"]*(1+(case == "repeat")))

    def test_missing_issuer(self):
        self.run_case("missing-issuer")

    def test_network(self):
        self.run_case("network")

    def test_conflict(self):
        self.run_case("conflict")

    def test_storage(self):
        self.run_case("storage")

    def test_interrupted(self):
        self.run_case("interrupted")

    def test_partial(self):
        self.run_case("partial")

    def test_database_offline(self):
        self.run_case("database-offline")

    def test_invalid_credentials(self):
        self.run_case("invalid-credentials")

    def test_repeat(self):
        self.run_case("repeat")
