import json
import os
import subprocess
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from zipfile import ZipFile

from suite.docker import Error
from suite.environment import locked
from suite.local import run_local
from suite.report import Report
from suite.virtual import VirtualMachine


class Cloud:
    def __init__(self):
        self.apps = {"u1-sales", "u2-sales"}
        self.calls = []
        self.deleted = []

    def request(self, role, method, path, body=None):
        self.calls.append((role, method, path, body))
        if path.endswith("/applications"):
            self.app = "u1-" + body["slug"]
            self.apps.add(self.app)
            return 201, dict(applicationId=self.app, namespace=self.app, existing=False)
        app, _, op = path.split("/applications/")[1].partition("/")
        if app not in self.apps or role == "nonowner":
            return 404, {"message": "Application not found."}
        if method == "DELETE":
            self.deleted.append(app)
            self.apps.remove(app)
            return 202, dict(applicationId=app, namespace=app, state="Deleting")
        if op == "status":
            return 200, dict(applicationId=app, servingStatus="serving",
                             latestOperation=getattr(self, "receipt", None))
        if op in ("staging", "validate"):
            if op == "staging":
                assert body == app.encode()
            else:
                assert body == dict(stagedRevisionId=app)
            return 200, dict(stagedRevisionId=app, validation=dict(status="completed",
                             engineReport=dict(valid=True, issues=[]), cloudIssues=[], missingVariables=[]))
        if op == "publish":
            assert body == dict(selectedRevisionId=app, currentStagedRevisionId=app)
            self.receipt = dict(operation="publish", requestId=app, targetVersion=app,
                                status="succeeded", confirmedAt="2026-12-18T10:00:00Z")
            return 200, self.receipt.copy()
        if op == "requests/"+app:
            return 200, self.receipt.copy()
        if op == "packs":
            return 200, dict(published=[dict(current=True, publicationVersion=app)])
        assert op == "invoke"
        return 200, dict(sessionId="private", result=body["input"]["value"])


def workflow(run, value="private"):
    return run.workflow("example", str.encode, "answer", {"value": value}, value)


class Tests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.home = Path(self.directory.name)
        env = patch.dict(os.environ, HOME=self.directory.name)
        env.start()
        self.addCleanup(env.stop)
        self.cloud = Cloud()
        self.report = Report()

    def run_context(self):
        from suite.scenarios import Scenarios
        return Scenarios(self.cloud, self.report, [], "u1-sales")

    def test_two_private_applications(self):
        with self.run_context() as run:
            first, second = workflow(run, "a"), workflow(run, "b")
        self.assertEqual((first.result, second.result), ("a", "b"))
        for key in ("application", "revision", "request", "version"):
            self.assertNotEqual(getattr(first, key), getattr(second, key))
        self.assertEqual(self.cloud.deleted, [first.application, second.application])
        self.assertEqual(self.cloud.apps, {"u1-sales", "u2-sales"})
        for app in self.cloud.deleted:
            calls = [(role, path.split("/")[-1]) for role, _, path, _ in self.cloud.calls
                     if "/"+app+"/" in path]
            self.assertEqual(calls[:2], [("owner", "status"), ("nonowner", "status")])
            self.assertEqual([op for _, op in calls[2:]], [
                "staging", "validate", "publish", app, "status", "packs", "invoke", "status", "packs", "status"])

    def fault(self, operation, change):
        original = self.cloud.request

        def request(role, method, path, body=None):
            code, data = original(role, method, path, body)
            op = path.split("/")[-1]
            if method == "DELETE":
                op = "delete"
            elif "/requests/" in path:
                op = "receipt"
            elif role == "nonowner":
                op = "privacy"
            elif "sales" in path:
                op = "control"
            elif code == 404:
                op = "absence"
            if op == operation:
                return change(code, data)
            return code, data

        self.cloud.request = request

    def test_replacement_failures(self):
        def lost(*args):
            raise OSError("private")

        for op, change in [
                ("privacy", lambda c, d: (200, d)),
                ("staging", lambda c, d: (400, d)),
                ("staging", lambda c, d: (c, dict(d, validation={"status": "unavailable"}))),
                ("validate", lambda c, d: (c, dict(d, stagedRevisionId="old"))),
                ("validate", lambda c, d: (c, dict(d, validation=dict(d["validation"],
                                             engineReport=dict(valid=False, issues=[]))))),
                ("validate", lambda c, d: (c, dict(d, validation=dict(d["validation"],
                                             missingVariables=["private"])))),
                ("publish", lambda c, d: (c, dict(d, code="already_published"))),
                ("publish", lambda c, d: (c, dict(d, requestId="../private"))),
                ("publish", lambda c, d: (c, dict(d, operation="restart"))),
                ("publish", lambda c, d: (c, dict(d, status="outcome_unknown"))),
                ("receipt", lambda c, d: (c, dict(d, requestId="old"))),
                ("receipt", lambda c, d: (c, dict(d, targetVersion="old"))),
                ("receipt", lambda c, d: (c, dict(d, confirmedAt=""))),
                ("receipt", lambda c, d: (c, dict(d, status="failed"))),
                ("status", lambda c, d: (c, dict(d, servingStatus="not_yet_published"))),
                ("packs", lambda c, d: (c, dict(published=d["published"]*2))),
                ("invoke", lambda c, d: (c, dict(d, result="old"))),
                ("invoke", lambda c, d: (c, dict(d, sessionId=""))),
                ("invoke", lost)]:
            self.cloud = Cloud()
            with self.subTest(op=op, line=change.__code__.co_firstlineno), self.run_context() as run:
                workflow(run, "old")
                self.cloud.calls.clear()
                self.fault(op, change)
                with self.assertRaises(Error):
                    workflow(run)
                self.assertEqual(len(self.cloud.deleted), 2)
                self.assertEqual(sum(path.endswith("/invoke") for _, _, path, _ in self.cloud.calls),
                                 int(op == "invoke"))

    @patch("suite.scenarios.time.sleep")
    def test_polling_and_drift(self, sleep):
        with self.run_context() as run:
            self.fault("publish", lambda c, d: (c, dict(d, status="pending")))
            workflow(run)
            self.fault("receipt", lambda c, d: (c, dict(d, status="pending")))
            with self.assertRaisesRegex(Error, "confirm"):
                workflow(run)
            self.assertEqual(sleep.call_count, 30)
        self.cloud = Cloud()
        with self.run_context() as run:
            def drift(code, data):
                self.cloud.receipt["targetVersion"] = "old"
                return code, data

            self.fault("invoke", drift)
            with self.assertRaisesRegex(Error, "serving"):
                workflow(run)

    @patch("suite.scenarios.time.sleep")
    def test_reset_ownership(self, sleep):
        pending = [True]

        def deleting(code, data):
            if pending:
                pending.pop()
                return 200, dict(applicationId=self.cloud.app, state="Deleting")
            return code, data

        self.fault("absence", deleting)
        with self.run_context() as run:
            workflow(run)
            workflow(run)
        sleep.assert_called_once()

        def cancel(*args):
            raise KeyboardInterrupt()

        for op, change in [
                ("applications", lambda c, d: (200, dict(d, existing=True))),
                ("applications", lambda c, d: (201, dict(d, namespace="u1-sales"))),
                ("applications", lambda c, d: (201, None)),
                ("delete", lambda c, d: (202, dict(d, applicationId="u1-sales"))),
                ("delete", lambda c, d: (401, {})),
                ("privacy", lambda c, d: (401, {})),
                ("absence", lambda c, d: (200, None)),
                ("absence", lambda c, d: (200, dict(applicationId=self.cloud.app, state="Deleting"))),
                ("control", lambda c, d: (404, {}) if self.cloud.deleted else (c, d))]:
            self.cloud = Cloud()
            self.fault(op, change)
            with self.subTest(op=op), self.assertRaisesRegex(Error, "unsafe-reuse"):
                with self.run_context() as run:
                    with self.assertRaises(Error):
                        workflow(run)
                    self.assertEqual(len(self.cloud.deleted), int(op != "applications"))
                    with self.assertRaisesRegex(Error, "unavailable"):
                        workflow(run)
        self.cloud = Cloud()
        self.fault("privacy", cancel)
        with self.assertRaises(KeyboardInterrupt), self.run_context() as run:
            workflow(run)
        self.assertEqual(self.cloud.apps, {"u1-sales", "u2-sales"})
        with self.assertRaises(Error):
            workflow(run)

    def test_private_evidence(self):
        self.fault("invoke", lambda c, d: (c, dict(d, result="private-bad")))
        self.fault("delete", lambda c, d: (500, {"error": "private"}))
        run = self.run_context()
        self.report.data["environments"].append(dict(steps=run.steps, cleanup="destroyed"))
        with self.assertRaisesRegex(Error, "scenario-invoke"), run:
            workflow(run)
        self.assertEqual(self.report.finish(), 1)
        raw = self.report.path.read_text()
        self.assertNotIn("private", raw)
        step, = json.loads(raw)["environments"][0]["steps"]
        self.assertEqual((step["reason"], step["resetReason"]), ("invoke", "delete"))
        self.assertEqual(step["reset"], "failed")
        for key in ("application", "revision", "version", "request"):
            self.assertTrue(step[key])

    @patch("suite.scenarios.HTTPSConnection")
    def test_connected_selection(self, https):
        from suite.scenarios import connected

        target = Mock(host="test.invalid", case="fresh", config=dict(purpose="fresh"),
                      shared=False, owned=True)
        identity = dict(installation="installation", origin="https://test.invalid",
                        release=dict(candidate="a"*32))
        target.release.evidence = identity["release"]
        owner, other = self.home/"owner", self.home/"nonowner"
        for path in (owner, other):
            path.touch(mode=0o600)
        conn = https.return_value
        reply = conn.getresponse.return_value

        def send(method, path, body, headers):
            self.assertTrue(headers["Authorization"].startswith("Bearer private-"))
            role = headers["Authorization"][len("Bearer private-"):]
            self.assertIn(role, ("owner", "nonowner"))
            if method != "GET":
                target.pin.assert_called_once_with(write=True)
                target.pin.reset_mock()
            if path.endswith("/staging"):
                self.assertEqual(headers["Content-Type"], "application/zip")
            elif body:
                self.assertEqual(headers["Content-Type"], "application/json")
                body = json.loads(body)
            code, result = self.cloud.request(role, method, path, body)
            if fault == "rotation" and code == 201:
                owner.write_text("private-changed")
            if fault == "drift" and code == 201:
                target.health.return_value = dict(identity, installation="other")
            if code == 404 and fault == "gateway-"+role:
                result = {"message": "private gateway page"}
            reply.status = code
            reply.read.return_value = json.dumps(result).encode()

        conn.request.side_effect = send
        for fault in ("success", "missing", "shared", "allocation", "wrong-release", "duplicate",
                      "drift", "rotation", "redirect", "401", "failure", "unavailable",
                      "command-failed", "timeout", "gateway-owner", "gateway-nonowner"):
            with self.subTest(fault=fault):
                self.cloud = Cloud()
                https.reset_mock()
                report = Report()
                target.run = report.id
                target.owned = fault != "allocation"
                target.shared = fault == "shared"
                target.health.return_value = identity
                target.health.side_effect = OSError("private") if fault == "unavailable" else None
                if fault in ("command-failed", "timeout"):
                    target.health.side_effect = Error(fault)
                owner.write_text("private-owner")
                other.write_text("private-owner" if fault == "duplicate" else "private-nonowner")
                if fault == "missing":
                    owner.chmod(0o644)
                else:
                    owner.chmod(0o600)
                if fault in ("redirect", "401", "failure"):
                    status = {"redirect": 302, "401": 401, "failure": 400}[fault]
                    self.fault("privacy" if fault == "401" else "staging",
                               lambda c, d: (status, dict(private="private")))
                selected = dict(identity, release={}) if fault == "wrong-release" else identity
                context = connected(report, target, selected, owner=owner, nonowner=other, control="u1-sales")
                if fault == "success":
                    with context as run:
                        self.assertEqual(workflow(run).result, "private")
                    self.assertEqual(https.call_args.args, ("test.invalid",))
                    self.assertTrue(https.call_args.kwargs["context"].check_hostname)
                    self.assertEqual(len(self.cloud.deleted), 1)
                else:
                    with self.assertRaises(Error), context as run:
                        workflow(run)
                self.assertEqual(report.finish(), int(fault != "success"))
                self.assertNotIn("private", report.path.read_text())
                setup = report.data["environments"][0]["steps"][0]
                if fault in ("missing", "unavailable", "command-failed", "timeout"):
                    https.assert_not_called()
                    self.assertEqual(setup["status"], "unmet")
                elif fault == "gateway-owner":
                    self.assertEqual(report.data["environments"][0]["cleanup"], "failed")
                elif fault == "gateway-nonowner":
                    self.assertFalse(any(path.endswith("/staging") for _, _, path, _ in self.cloud.calls))
                if fault in ("rotation", "drift"):
                    self.assertEqual(len(self.cloud.calls), 2)
                    self.assertFalse(self.cloud.deleted)
                if fault in ("missing", "shared", "allocation", "wrong-release", "duplicate", "unavailable"):
                    https.assert_not_called()


def fixture_pack(app, model):
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr(app+"/SKILL.md", f"---\nname: {app}\ndescription: Local test\n---\nAnswer.\n")
        archive.writestr(app+"/loomspan/skills/answer.yaml", """name: answer
description: Local test
model: fixture
planning_mode: false
""")
        archive.writestr(app+"/loomspan/execution.yaml", f"""loomspan:
  connections:
    fixture:
      driver: openai
      base-url: http://11.77.88.99:9090/v1
      api-key: dummy
  models:
    fixture:
      connection: fixture
      provider-model: {model}
""")
    return buf.getvalue()


def listener(lab):
    lab.env.verify()
    tool = lab.work/"responses"
    subprocess.run(["go", "build", "-buildvcs=false", "-o", tool,
                    Path(__file__).parent/"fixtures/responses.go"], check=True,
                   env=dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"],
                            CGO_ENABLED="0", GOWORK="off", GOENV="off"), timeout=180)
    lab.execute("ip", "link", "add", "replies", "type", "dummy")
    lab.execute("ip", "addr", "add", "11.77.88.99/32", "dev", "replies")
    lab.execute("ip", "link", "set", "replies", "up")
    route, = json.loads(lab.execute("ip", "-j", "route", "get", "11.77.88.99"))
    if route.get("type") != "local" or route["dst"] != "11.77.88.99":
        raise Error("listener-route")
    lab.execute("sh", "-ec", "umask 077; cat >/usr/local/bin/responses; chmod 700 /usr/local/bin/responses",
                data=tool.read_bytes())
    lab.execute("systemd-run", "--unit=responses", "/usr/local/bin/responses")
    lab.execute("sh", "-ec", "sleep 1; systemctl is-active responses; ss -lnt | grep -F 11.77.88.99:9090")


@unittest.skipUnless(os.getenv("LOOMSPAN_KVM") == "1" and os.getenv("LOOMSPAN_CANDIDATE"),
                     "requires explicit KVM opt-in and retained candidate")
class GuestLive(unittest.TestCase):
    def test_publications(self):
        with locked(), TemporaryDirectory() as directory:
            candidate = os.environ["LOOMSPAN_CANDIDATE"]
            config = Path(directory)/"selection"
            config.touch(mode=0o600)
            config.write_text(json.dumps(dict(source="checkout", candidate=candidate)))
            sentinel = Path(directory)/"kubeconfig"
            original = os.urandom(32)
            sentinel.write_bytes(original)
            results = []

            def consumer(session):
                from suite.scenarios import Scenarios
                try:
                    listener(session.lab)
                except Exception as exc:
                    import traceback
                    print("Listener failed at line", traceback.extract_tb(exc.__traceback__)[1].lineno, flush=True)
                    raise
                # Keep this intentional failure visible in its own report.
                failed = Report()
                print(failed.path, flush=True)
                group = dict(name="invalid-pack", steps=[], cleanup="pending", releaseCredit=False)
                failed.data["environments"].append(group)
                with Scenarios(session, failed, group["steps"], session.application) as negative:
                    with self.assertRaisesRegex(Error, "scenario-stage"):
                        negative.workflow("demo", lambda app: b"invalid", "answer", {}, "never")
                step, = group["steps"]
                self.assertEqual(step["reset"], "complete")
                self.assertEqual(step["operations"][3]["operation"], "privacy")
                self.assertEqual(step["operations"][4]["http"], 400)
                group.update(cleanup="complete")
                self.assertEqual(failed.finish(), 1)
                try:
                    for model in ("fixture-alpha", "fixture-beta"):
                        results.append(session.scenarios.workflow(
                            "demo", lambda app: fixture_pack(app, model), "answer", {}, "answer-"+model))
                except Error:
                    from suite.authenticated import Fixture
                    logs = Fixture(session.lab).logs()
                    for marker in ("Application deletion failed", "writer proof", "history producers",
                                   "creation check", "stage=packs", "saved uploads", "engine traces",
                                   "stage=history", "stage=release", "Original writer unavailable",
                                   "Could not reach original writer"):
                        if marker.encode() in logs:
                            print(marker, flush=True)
                    raise
                self.assertEqual(session.status()[1]["applicationId"], session.application)

            report = Report()
            print(report.path, flush=True)
            with patch.dict(os.environ, KUBECONFIG=str(sentinel)):
                code = run_local(report, config, authenticated=True, consumer=consumer, scenario_grace=True)
            group, = report.data["environments"]
            self.assertEqual(sentinel.read_bytes(), original)
            self.assertEqual(group["cleanup"], "destroyed")
            self.assertFalse(VirtualMachine(group["name"]).path.exists())
            self.assertFalse(group["releaseCredit"])
            self.assertEqual(group["completionGrace"], "5s")
            self.assertNotRegex(report.path.read_text(), r"Bearer |fixture-alpha|fixture-beta|dummy")
            self.assertEqual(code, 0, group["gaps"])
            self.assertEqual(group["steps"][0]["evidence"]["candidate"], candidate)
            self.assertEqual([r.result for r in results], ["answer-fixture-alpha", "answer-fixture-beta"])
            self.assertNotEqual(results[0].application, results[1].application)
            self.assertNotEqual(results[0].version, results[1].version)
            for step in group["steps"][-2:]:
                self.assertEqual(step["reset"], "complete")
