"""Synchronous, single-consumer authenticated Cloud workflows."""
import json
import re
import ssl
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.client import HTTPSConnection
from secrets import token_hex

from .docker import Error, check
from .release import Missing, digest, private
from .smoke import ROOT


@dataclass(frozen=True)
class Result:
    application: str
    revision: str
    request: str
    version: str
    session: str = field(repr=False)
    result: str = field(repr=False)


def identifier(value):
    check(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_:-]{1,256}", value), "identifier")
    return value


def poll(seconds=60, interval=2):
    deadline = time.monotonic() + seconds
    for _ in range(seconds // interval):
        if time.monotonic() >= deadline:
            break
        yield
        time.sleep(interval)
    raise Error("timeout")


class Scenarios:
    journal = None

    def __init__(self, transport, report, steps, control):
        self._transport, self.report, self.steps = transport, report, steps
        self.control = control
        self.active = self.busy = self.blocked = False

    def __enter__(self):
        check(self._transport and not self.active, "session-closed")
        self.active = True
        return self

    def __exit__(self, kind, exc, tb):
        self.active = False
        self._transport = None
        if self.blocked and kind is None:
            raise Error("unsafe-reuse")

    def workflow(self, scenario, pack, skill, inputs, expected):
        with self.application(scenario) as app:
            revision = app.stage(pack)
            confirmed = app.publish(revision)
            session, result = app.invoke(skill, inputs, expected)
            app.current(confirmed)
            return Result(app.app, revision, confirmed["requestId"], confirmed["targetVersion"], session, result)

    def resume_reset(self, slug, app):
        check(self.active and self.journal and not self.busy and not self.blocked, "scenario-unavailable")
        check(re.fullmatch("s[0-9a-f]{8}-[0-9a-f]{8}-[0-9a-f]{16}", slug)
              and app == self.control.split("-", 1)[0]+"-"+slug, "ownership")
        step = dict(scenario=slug, application=app, status="running", operations=[], reset="pending")
        self.steps.append(step)
        attempt = _Application(self, step)
        attempt.app, attempt.path = app, "/"+app
        try:
            attempt.control()
            status = attempt.call("owner", attempt.path+"/status", codes=(200, 404))
            if status is not None:
                check(status["applicationId"] == app, "owner")
                if status.get("state") == "Deleting":
                    attempt.absence()
                else:
                    attempt.reset()
            else:
                attempt.control()
            self.journal(None)
            step.update(status="pass", reset="complete")
        except BaseException:
            step.update(status="fail", reset="failed")
            raise

    @contextmanager
    def application(self, scenario):
        check(self.active and not self.busy and not self.blocked, "scenario-unavailable")
        slug = "s" + self.report.id[:8] + "-" + digest(scenario.encode())[-8:] + "-" + token_hex(8)
        step = dict(scenario=slug, status="running", operations=[])
        self.steps.append(step)
        attempt = _Application(self, step)
        self.busy = True
        try:
            try:
                attempt.create(slug)
                yield attempt
                step.update(status="pass")
            except BaseException as exc:
                step.update(status="fail", reason=attempt.operation)
                if not isinstance(exc, Exception):
                    raise
                if self.journal and attempt.app:
                    self.journal(dict(slug=slug, app=attempt.app, failed=True))
                raise Error("scenario-" + attempt.operation) from None
            finally:
                if attempt.app:
                    try:
                        attempt.reset()
                        if self.journal:
                            self.journal(None)
                        step.update(reset="complete")
                    except BaseException as exc:
                        self.blocked = True
                        step.update(reset="failed", resetReason=attempt.operation)
                        if step["status"] == "pass" or not isinstance(exc, Exception):
                            raise Error("scenario-reset") from None
                elif attempt.operation == "create":
                    self.blocked = True
                    step.update(reset="unresolved")
        finally:
            attempt.run = None
            self.busy = False
            self.report.save()


class _Application:
    app = None
    operation = "control"

    def __init__(self, run, step):
        self.run, self.step = run, step

    def call(self, operation, path, body=None, *, role="owner", method=None, codes=(200,)):
        check(self.run and self.run.active, "scenario-unavailable")
        self.operation = operation
        method = method or ("POST" if body is not None else "GET")
        event = dict(operation=operation, role=role)
        self.step["operations"].append(event)
        # Save before a write so loss of a reply leaves a recoverable slug.
        if operation not in ("delete", "absence"):
            self.run.report.save()
        code, data = self.run._transport.request(role, method, ROOT+path, body)
        check(type(code) is int and 100 <= code <= 599, "status")
        event.update(http=code)
        if code == 401:
            self.run.blocked = True
        check(code in codes, "http")
        if code == 404 and self.run.journal:
            check(data == {"message": "Application not found."}, "unexpected-404")
        if code == 204:
            check(data is None, "response")
            return None
        check(code == 404 or isinstance(data, dict), "response")
        return None if code == 404 else data

    def control(self):
        app = self.run.control
        data = self.call("control", "/"+app+"/status")
        check(data["applicationId"] == app, "control")

    def create(self, slug):
        self.control()
        if self.run.journal:
            self.run.journal(dict(slug=slug))
        created = self.call("create", "", dict(slug=slug), codes=(201,))
        app = created["applicationId"]
        check(created["existing"] is False and created["namespace"] == app
              and app == self.run.control.split("-", 1)[0]+"-"+slug
              and re.fullmatch(r"u[0-9]+-"+slug, app) and len(app) <= 61, "ownership")
        if self.run.journal:
            self.run.journal(dict(slug=slug, app=app))
        self.app = app
        self.path = "/"+app
        self.step.update(application=app, reset="pending")
        status = self.call("owner", self.path+"/status")
        check(status["applicationId"] == app, "owner")
        self.call("privacy", self.path+"/status", role="nonowner", codes=(404,))

    def stage(self, pack, diagnostic=None):
        self.operation = "pack"
        archive = pack(self.app)
        check(isinstance(archive, bytes) and 0 < len(archive) <= 1_000_000, "pack")
        staged = self.call("stage", self.path+"/staging", archive)
        revision = identifier(staged["stagedRevisionId"])
        self.step.update(revision=digest(revision.encode()))
        self.validation(staged, revision, diagnostic)
        self.validation(self.call("validate", self.path+"/validate",
                                  dict(stagedRevisionId=revision)), revision, diagnostic)
        return revision

    def publish(self, revision, diagnostic=None):
        receipt = self.call("publish", self.path+"/publish",
                            dict(selectedRevisionId=revision, currentStagedRevisionId=revision),
                            codes=(422,) if diagnostic else (200,))
        request = identifier(receipt["requestId"])
        check(re.fullmatch("[A-Za-z0-9_-]+", request), "request")
        version = identifier(receipt["targetVersion"])
        self.step.update(request=digest(request.encode()), version=digest(version.encode()))
        if diagnostic:
            check(receipt["operation"] == "publish" and receipt["status"] == "failed"
                  and "code" not in receipt and "confirmedAt" not in receipt
                  and isinstance(receipt["message"], str) and diagnostic in receipt["message"], "rejection")
            check(self.call("rejected", self.path+"/requests/"+request) == receipt, "receipt")
            return receipt
        self.receipt(receipt, request, version)
        for _ in poll():
            confirmed = self.call("confirm", self.path+"/requests/"+request)
            self.receipt(confirmed, request, version)
            if confirmed["status"] == "succeeded":
                break
            check(receipt["status"] == "pending", "regression")
        self.current(confirmed)
        return confirmed

    def invoke(self, skill, inputs, expected):
        self.operation = "invoke"
        check(isinstance(inputs, dict) and isinstance(expected, str), "invocation")
        response = self.call("invoke", self.path+"/invoke", dict(skill=skill, input=inputs))
        session = response["sessionId"]
        check(not response.get("outcome") and isinstance(session, str) and session.strip()
              and response["result"] == expected, "result")
        return session, response["result"]

    @staticmethod
    def validation(data, revision, diagnostic):
        v = data["validation"]
        engine = v["engineReport"]
        check(data["stagedRevisionId"] == revision and v["status"] == "completed"
              and v["cloudIssues"] == [] and v["missingVariables"] == [], "validation")
        if diagnostic:
            issue, = engine["issues"]
            check(engine["valid"] is False and issue["severity"] == "ERROR"
                  and issue["sourceName"] == "loomspan/skills/echo.yaml" and issue["fieldPath"] == "executor"
                  and isinstance(issue["message"], str) and diagnostic in issue["message"], "diagnostic")
        else:
            check(engine["valid"] is True and engine["issues"] == [], "validation")

    @staticmethod
    def receipt(data, request, version):
        check("code" not in data and data["operation"] == "publish" and data["requestId"] == request
              and data["targetVersion"] == version and (data["status"] == "pending" or
              (data["status"] == "succeeded" and isinstance(data["confirmedAt"], str)
               and data["confirmedAt"].strip())), "receipt")

    def current(self, confirmed, failed=None):
        status = self.call("serving", self.path+"/status")
        check(status["applicationId"] == self.app and status["servingStatus"] == "serving"
              and status["latestOperation"] == (failed or confirmed), "serving")
        if failed:
            check(status["lastConfirmation"] == dict(operation="publish", confirmedAt=confirmed["confirmedAt"]),
                  "confirmation")
        packs = self.call("current", self.path+"/packs")
        check(all(type(p["current"]) is bool for p in packs["published"]), "current")
        versions = [p["publicationVersion"] for p in packs["published"] if p["current"]]
        check(versions == [confirmed["targetVersion"]], "current")

    def reset(self):
        data = self.call("delete", self.path, method="DELETE", codes=(202,))
        check(data["applicationId"] == data["namespace"] == self.app
              and data["state"] == "Deleting", "deleting")
        self.absence()

    def absence(self):
        # Published applications also wait for engine writers and history.
        # The default Framework completion grace is 15 minutes.
        for _ in poll(18 * 60, 10):
            status = self.call("absence", self.path+"/status", codes=(200, 404))
            if status is None:
                self.control()
                return
            check(status["applicationId"] == self.app and status["state"] == "Deleting", "deleting")


class _Connected:
    def __init__(self, target, run, identity, owner, nonowner, ca):
        self.target, self.run, self.host = target, run, target.host
        self.identity = json.loads(json.dumps(identity))
        self.paths = dict(owner=owner, nonowner=nonowner)
        try:
            self.context = ssl.create_default_context(cafile=ca)
            self.tokens = self.read_tokens()
        except Exception:
            raise Missing("connected-prerequisites") from None
        check(self.tokens["owner"] != self.tokens["nonowner"], "duplicate-credentials")
        try:
            self.verify()
        except Error as exc:
            # Target.health uses cloud.process for kubectl and site observations.
            if str(exc) in ("command-failed", "timeout"):
                raise Missing("connected-prerequisites") from None
            raise

    def read_tokens(self):
        tokens = {}
        for role, path in self.paths.items():
            token = private(path).read_text().strip()
            check(re.fullmatch(r"[A-Za-z0-9._~+/=-]+", token), "invalid-token")
            tokens[role] = token
        return tokens

    def verify(self):
        t = self.target
        check(t.owned is True and not t.shared and t.case != "attach" and t.run == self.run
              and t.config["purpose"] == t.case and t.host == self.host, "allocation")
        check(self.identity["installation"] and self.identity["origin"] == "https://"+self.host
              and self.identity["release"] == t.release.evidence, "selection")
        check(t.health() == self.identity, "installation-changed")
        check(self.read_tokens() == self.tokens, "credentials-changed")

    def request(self, role, method, path, body=None):
        self.verify()
        if method != "GET":
            self.target.pin(write=True)
        headers = {"Authorization": "Bearer "+self.tokens[role]}
        if isinstance(body, bytes):
            headers["Content-Type"] = "application/zip"
        elif body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
        conn = HTTPSConnection(self.host, timeout=90, context=self.context)
        try:
            conn.request(method, path, body, headers)
            reply = conn.getresponse()
            raw = reply.read(4_000_001)
            check(len(raw) <= 4_000_000, "response-size")
            if reply.status == 404:
                # A routing failure at ingress proves neither denial nor deletion.
                check(json.loads(raw) == {"message": "Application not found."}, "unexpected-404")
            return reply.status, json.loads(raw) if raw and reply.status < 300 else None
        finally:
            conn.close()


@contextmanager
def connected(report, target, identity, *, owner, nonowner, control, ca=None):
    """Use an already claimed writable test installation and existing private control."""
    setup = dict(scenario="connected", status="running")
    group = dict(scope="connected-authenticated", cleanup="pending", releaseCredit=False,
                 name="connected-"+report.id, steps=[setup])
    report.data["environments"].append(group)
    report.save()
    try:
        check(not any(g.get("scope") == group["scope"] and g["cleanup"] in ("pending", "failed")
                      for g in report.data["environments"] if g is not group), "unsafe-reuse")
        check(re.fullmatch("u[0-9]+-[a-z0-9-]+", control), "control")
        adapter = _Connected(target, report.id, identity, owner, nonowner, ca)
        setup.update(status="pass", evidence=dict(release=target.release.evidence,
                     installation=digest(identity["installation"].encode())))
        report.save()
        with Scenarios(adapter, report, group["steps"], control) as run:
            yield run
            adapter.verify()
    except (Exception, KeyboardInterrupt) as exc:
        if setup["status"] == "running" and isinstance(exc, (Missing, OSError)):
            setup.update(status="unmet", reason="connected-prerequisites")
            raise Missing("connected-prerequisites") from None
        setup.update(status="fail", reason="connected-failed")
        if isinstance(exc, KeyboardInterrupt):
            raise KeyboardInterrupt() from None
        raise Error("connected-failed") from None
    finally:
        unresolved = any(s.get("reset") in ("pending", "failed", "unresolved") for s in group["steps"])
        group.update(cleanup="failed" if unresolved else "complete")
        report.save()
