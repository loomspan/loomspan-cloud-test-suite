"""Named, checkpointed KVM guests. The suite lock covers every journal access."""
import copy
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from . import local
from .authenticated import CONFIG, ENGINE, MGMT
from .cloud import GUARD, uid
from .docker import ID, UID, check, ready, valid
from .environment import locked
from .local_install import InstalledFixture, STAGES
from .regressions import GROUPS
from .release import digest, private
from .report import Report, reason
from .virtual import VirtualMachine

START = dict(create=None, prepare="clean", install="prepared", run="installed", reset="installed")
END = dict(create="clean", prepare="prepared", install="installed", run="installed", reset="installed")
PREPARE = STAGES[:STAGES.index("verify-nodes")]
INSTALL = STAGES[len(PREPARE):STAGES.index("isolation")]
ACTIONS = (*START, "inspect", "destroy")


class Guest(VirtualMachine):
    retained = True

    def begin(self):
        super().begin(guest=1, name=self.name, checkpoint=None, last=self.last, build=self.build)

    def scratch(self):
        # A hard kill can strand a passphrase or an unfinished atomic write.
        # Keep both inside this guest's private cleanup boundary.
        scope = valid(self.state["scope"], "[a-f0-9]{32}")
        path = self.path.parent/(".guest-"+self.name+"-"+scope)
        path.mkdir(mode=0o700, exist_ok=True)
        check(not path.is_symlink() and path.stat().st_uid == os.getuid()
              and not path.stat().st_mode & 0o077, "unsafe-scratch")
        return path

    def forget(self):
        shutil.rmtree(self.scratch())
        super().forget()

    def save(self, status=None):
        super().save(status, directory=self.scratch() if "password" in self.state else None)

    def validate(self):
        s = self.state
        check(type(s.get("guest")) is int and s["guest"] == 1
              and s["name"] == self.name and s["external"] is False, "not-owned")
        scope = valid(s["scope"], "[a-f0-9]{32}")
        check(s["status"] in ("partial", "busy", "dirty", "cleanup-pending", "ready")
              and s["checkpoint"] in (None, "clean", "prepared", "installed")
              and s["last"]["action"] in START, "invalid-journal")
        valid(s["last"]["run"], "[a-f0-9]{32}")
        if not s["resources"]:
            check(s["resources"] == [] and s["checkpoint"] is None
                  and "server" not in s and "node_image" not in s)
            return
        item, = s["resources"]
        check(item["kind"] == "container" and item["role"] == "server"
              and item["name"] == "ls-guest-"+scope, "guest-identity")
        valid(s["node_image"], "sha256:"+ID)
        if s["checkpoint"] or "server" in s or "id" in item:
            check(valid(item["id"], ID) == self.server, "guest-identity")

    def inspect(self):
        s = self.state
        recovery = "destroy-and-recreate"
        if s["status"] == "ready":
            recovery = "verify-on-use"
        elif recoverable(s):
            recovery = "reset"
        elif s["status"] == "cleanup-pending":
            recovery = "retry-destroy"
        return dict(name=self.name, checkpoint=s["checkpoint"], status=s["status"],
                    last={k: s["last"][k] for k in ("action", "run")},
                    pending=bool(s.get("pending")), recovery=recovery)

    def destroy(self):
        self.validate()
        self.save("cleanup-pending")
        if "node_image" in self.state:
            self.owned_image()
        super().destroy()


def recoverable(state):
    return (state["status"] in ("busy", "dirty") and state["last"]["action"] in ("run", "reset")
            and bool(state.get("pending", {}).get("app")) and not state.get("quarantine"))


def dispatch(action, name, config=None, selection=()):
    allowed = GROUPS["applications"]
    selections = (allowed,) + tuple((case,) for case in allowed)
    check(action in ACTIONS and (bool(config) if action in START else config is None)
          and (selection in selections if action == "run" else selection == ()),
          "invalid-selection")
    with locked():
        guest = Guest(name)
        if action == "create":
            check(not guest.path.exists(), "name-in-use")
        else:
            guest.validate()
        if action == "inspect":
            print(json.dumps(guest.inspect()))
            return 0
        reports = guest.path.parent/"reports"
        check(not reports.is_symlink() and (not reports.exists() or not reports.stat().st_mode & 0o077),
              "unsafe-reports")
        report = Report()
        print(report.path, flush=True)
        group = dict(name=name, action=action, scope="local-guest", releaseCredit=False,
                     start=guest.state.get("checkpoint"), steps=[], cleanup="preserved")
        report.data["environments"].append(group)
        report.save()
        try:
            if action == "destroy":
                group["cleanup"] = "pending"
                report.save()
                guest.destroy()
                group["cleanup"] = "destroyed"
                return report.finish()
            with TemporaryDirectory(dir=guest.scratch() if guest.state else None) as directory:
                advance(guest, report, group, Path(directory), config, selection)
            group.update(checkpoint=END[action], recovery="verify-on-use")
            check(report.finish() == 0, "incomplete")
            guest.state["checkpoint"] = END[action]
            guest.save("ready")
            return 0
        except (Exception, KeyboardInterrupt) as exc:
            if guest.created or guest.state.get("last", {}).get("run") == report.id:
                guest.save("dirty" if guest.state.get("checkpoint") else "partial")
            if guest.state:
                group.update(recovery=guest.inspect()["recovery"])
            report.data["error"] = reason(exc)
            return report.finish()


def vacant(lab, clean):
    check(GUARD not in lab.get("node", lab.node["name"])["metadata"]["labels"], "premature-promotion")
    if clean:
        check(not lab.kube("get", "namespace", MGMT, ENGINE, "--ignore-not-found", "-oname").strip()
              and not lab.kube("get", "runtimeclass", "loomspan-guard", "--ignore-not-found",
                               "-oname").strip(), "not-clean")
    else:
        for namespace in (MGMT, ENGINE):
            check(not lab.kube("-n", namespace, "get", "deployments,pods,pvc", "-oname").strip()
                  and not lab.kube("-n", namespace, "get", "configmap", "loomspan-storage-state",
                                   "--ignore-not-found", "-oname").strip(), "already-installed")
        check(lab.execute("cat", "/run/heads") == b"", "control-used")


def advance(guest, report, group, work, config, selection):
    action = group["action"]
    s = guest.state
    check(group["start"] == START[action], "wrong-checkpoint")
    if s:
        check((s["status"] == "ready" and not s.get("pending") and not s.get("quarantine"))
              or (action == "reset" and recoverable(s)), "guest-unavailable")
    cfg = json.loads(private(config).read_bytes())
    check(set(cfg) == {"source", "candidate"} and cfg["source"] == "checkout", "checkout-required")
    release = local.baseline(cfg, work)
    check(set(release.archives) == {"backend", "engine"} and release.evidence["host"] == "amd64",
          "guest-platform")
    guest.build = release.evidence
    guest.last = dict(action=action, run=report.id)
    group.update(candidate=valid(cfg["candidate"], "[a-f0-9]{32}"),
                 build=digest(json.dumps(guest.build, sort_keys=True).encode()))
    if not s:
        local.capacity()
        for image in (local.K3S, local.PAUSE):
            local.cached(image)
        guest.provision()
        s = guest.state
        s["boot"] = guest.boot_id()
    else:
        check(s["build"] == guest.build, "build-mismatch")
        s.update(last=guest.last, quarantine=True)
        guest.save("busy")
    seen = guest.verify()
    check(guest.boot_id() == s["boot"], "boot-changed")
    group["identity"] = dict(seen, server=guest.server, boot=s["boot"], image=s["node_image"])
    group.update(provision="executed" if action == "create" else "reused",
                 infrastructure="skipped", installationStages="skipped")
    report.save()
    lab = local.Local(guest, work, release)
    if action in ("create", "prepare"):
        vacant(lab, True)
    if action != "create":
        exercise(guest, lab, report, group, selection)
    check(guest.verify() == seen and guest.boot_id() == s["boot"] and not s.get("pending"),
          "guest-changed")
    s.pop("quarantine", None)


def prerequisites(fixture):
    lab = fixture.lab
    fixture.handler(lab.node["name"])
    check(lab.execute("cat", "/etc/loomspan/network") == lab.profile.read_bytes()
          and digest(lab.execute("cat", "/etc/loomspan/guard")) == lab.release.bundles[lab.arch]["guard"],
          "guard-inputs")
    for role in ("backend", "engine"):
        lab.verify_image(role)
    check(fixture.jwks() == fixture.fingerprint, "issuer-changed")
    lab.execute("systemctl", "is-active", "suite-control")
    lab.verify_volume("db", "default", "rwo")
    check(lab.kube("exec", "deployment/postgres", "--", "sh", "-ec",
                   'export PGPASSWORD="$(cat /auth/backend)"; '
                   'psql "host=postgres.default.svc dbname=postgres user=loomspan_backend '
                   'sslmode=verify-full sslrootcert=/tls/ca.crt" -Atc "select 1"').strip() == b"1",
          "database-tls")
    issuer = lab.get("pod", "test-issuer")
    control = lab.get("deployment", "suite-controls")
    check(ready(issuer) and control["status"].get("readyReplicas") == 1, "control-unhealthy")
    pvc = lab.get("pvc", "db")
    pv = lab.get("pv", pvc["spec"]["volumeName"])
    check(pv["spec"]["claimRef"]["uid"] == uid(pvc), "db-binding")
    secrets = [lab.get("secret", name, ns) for ns, name in
               ((MGMT, "postgres"), (MGMT, "ingress"), ("default", "db-auth"),
                ("default", "suite-key"), ("default", "control"), ("cert-manager", "root"))]
    return dict(resources=[uid(obj) for obj in lab.resources()+[issuer, control, fixture.pod("db"), pvc, pv]],
                secrets=[(uid(obj)+"-"+digest(json.dumps(obj["data"], sort_keys=True).encode()))
                         for obj in secrets],
                files=[digest(lab.execute("cat", path)) for path in
                       ("/run/issuer.pem", "/run/control.pem", "/run/ingress.pem", "/usr/local/bin/client-api")])


def restore(fixture, s):
    lab = fixture.lab
    derived = s["derived"]
    check(derived["base"] == lab.release.images and derived["source"] == "guest-only"
          and derived["oci"]["engine"]["platforms"]["amd64"]["overrides"]
          ["LOOMSPAN_OBSERVABILITY_COMPLETIONGRACETTL"] == "5s", "guest-images")
    lab.release = copy.copy(lab.release)
    lab.release.evidence = derived
    lab.release.images = derived["images"]
    fixture.fingerprint = s["fingerprint"]
    fixture.revision = s["revision"]
    fixture.password = lab.work/"passphrase"
    fixture.config = lab.work/"initial.yaml"
    for path, content in ((fixture.password, valid(s["password"], ID)), (fixture.config, CONFIG),
                          (lab.profile, s["profile"])):
        path.touch(mode=0o600, exist_ok=False)
        path.write_text(content)
    check(prerequisites(fixture) == s["prerequisites"], "dependency-drift")
    check(fixture.check()[1] == 0, "installer-prerequisites")


def exercise(guest, lab, report, group, selection):
    s = guest.state
    action = group["action"]
    fixture = InstalledFixture(lab)
    fixture.report, fixture.steps = report, group["steps"]
    fixture.scenario_grace = True
    group.update(completionGrace="5s")
    if action != "prepare":
        restore(fixture, s)
        group["infrastructure"] = "reused"
    if action == "install":
        vacant(lab, False)
    if action in ("prepare", "install"):
        actions = dict(fixture.actions(None))
        required = PREPARE if action == "prepare" else INSTALL
        check(all(stage in actions for stage in required), "missing-stage")
        fixture.steps.extend(dict(scenario=stage, status="skipped") for stage in required)
        group["infrastructure" if action == "prepare" else "installationStages"] = "started"
        for step in fixture.steps:
            stage = step["scenario"]
            step.update(status="running")
            report.save()
            try:
                result = actions[stage]()
                if stage == "check":
                    check(result[1] == 0, "installer-prerequisites")
                step.update(status="pass")
            except BaseException:
                step.update(status="fail")
                raise
    if action == "prepare":
        vacant(lab, False)
        s.update(derived=lab.release.evidence, profile=lab.profile.read_text(),
                 password=fixture.password.read_text(), revision=fixture.revision,
                 fingerprint=fixture.fingerprint, prerequisites=prerequisites(fixture))
    group["images"] = {role: valid(ref.split("@")[1], "sha256:"+ID)
                       for role, ref in lab.release.images.items()}
    if action == "prepare":
        group["infrastructure"] = "executed"
        return
    if action == "install":
        fixture.followup(None)
        s.update(identity=fixture.identity, instance=fixture.instance, sales=fixture.application)
        group["installationStages"] = "executed"
    else:
        check(fixture.installed() == s["identity"], "installation-changed")
        fixture.application = valid(s["sales"], "u[0-9]+-sales")
        fixture.instance = valid(s["instance"], UID)
        group["installationStages"] = "reused"
        scenarios(guest, fixture, group, selection)
    group["installation"] = dict(uid=fixture.identity["installation"], instance=fixture.instance,
                                 sales=fixture.application)


def scenarios(guest, fixture, group, selection):
    s = guest.state
    fixture.checks = group["checks"] = {case: dict(status="skipped") for case in selection}

    def journal(pending):
        # Only an in-flight, confirmed application can be recovered. Outside
        # this window an interrupted operation needs a new guest.
        if pending:
            s["pending"] = dict(pending, installation=s["identity"]["installation"])
            s["quarantine"] = bool(pending.get("failed"))
        else:
            del s["pending"]
            s["quarantine"] = True
        guest.save()

    def consumer(session):
        run = session.scenarios
        run.journal = journal
        if selection:
            fixture.regressions(session)
        elif s.get("pending"):
            pending = s["pending"]
            check(pending["installation"] == fixture.identity["installation"], "installation-changed")
            run.resume_reset(pending["slug"], pending["app"])
            group["reset"] = "complete"
        else:
            group["reset"] = "nothing-to-reset"

    fixture.followup(consumer)
    check(all(fixture.checks[case]["status"] == "pass" for case in selection)
          and len(fixture.steps) == len(selection) + int(group.get("reset") == "complete")
          and all(step.get("reset") == "complete" for step in fixture.steps)
          and (selection or "reset" in group), "incomplete-scenarios")
