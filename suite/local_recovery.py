"""Sequential backup and recovery on two independently provisioned KVM guests."""
import json
import os
import shutil
from pathlib import Path
from tempfile import mkdtemp
from types import SimpleNamespace

from .cloud import GUARD, terminal
from .docker import Error, K3S, Missing, PAUSE, check, valid
from .local import HOST, ISSUER, Local, baseline, cached
from .local_install import InstalledFixture, MGMT, STAGES
from .local_maintenance import Persistence
from .release import private, require
from .report import now, reason
from .scenarios import Scenarios, _Application
from .virtual import VirtualMachine, capacity

COMMON = ("release", "cluster") + STAGES[:STAGES.index("initialize")]
AFTER = ("installed", "migrations", "connection")
LEGS = dict(source=COMMON + ("initialize",) + AFTER + ("proof", "isolation", "populate", "capture", "reject"),
            replacement=COMMON + ("restore", "recover") + AFTER + ("isolation", "continuity"))


def selection(path):
    def unique(pairs):
        check(len(dict(pairs)) == len(pairs), "invalid-selection")
        return dict(pairs)

    cfg = json.loads(private(path).read_bytes(), object_pairs_hook=unique)
    check(isinstance(cfg, dict) and set(cfg) == {"source", "candidate"}
          and cfg["source"] == "checkout" and isinstance(cfg["candidate"], str), "invalid-selection")
    valid(cfg["candidate"], "[a-f0-9]{32}")
    return cfg


def exercise(fixture, transfer, source):
    fixture.health()
    session = fixture.session()
    step = dict(operations=[])
    try:
        with Scenarios(session, fixture.report, fixture.steps, transfer.control) as run:
            app = _Application(run, step)
            if source:
                app.create("r"+fixture.report.id)
                transfer.state = Persistence(app)
                transfer.application = app.app
                transfer.publication = {k: step[k] for k in ("revision", "version", "request")}
            else:
                app.app = transfer.application
                app.path = "/"+app.app
                step.update(transfer.publication)
                transfer.state.app = app
            result = transfer.state.verify()
    finally:
        session.lab = None
    fixture.health()
    return dict(result, operations=step["operations"], control=transfer.control, healthy=True)


class Leg:
    def __init__(self, report, role, transfer, config):
        self.report, self.role, self.transfer, self.config = report, role, transfer, config
        self.source = role == "source"
        self.name = role+"-"+report.id
        self.steps = {s: dict(scenario=s, status="skipped", reason="blocked") for s in LEGS[role]}
        self.group = dict(name=self.name, scope="local-recovery", role=role, releaseCredit=False,
                          connectedGaps=["public-control", "supabase", "email"], completionGrace="5s",
                          steps=list(self.steps.values()), cleanup="nothing-created", work="nothing-created",
                          checks=dict(network=dict(status="skipped")))
        report.data["environments"].append(self.group)
        self.vm = self.work = self.owner = self.work_fd = None

    def release(self):
        cfg = selection(self.config)
        self.work = Path(mkdtemp(prefix=self.name+"-"))
        # Keep the inode allocated even if the work path is removed and recreated.
        self.work_fd = os.open(self.work, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self.directory = os.fstat(self.work_fd)
        self.group.update(work="pending", directory=str(self.work),
                          device=self.directory.st_dev, inode=self.directory.st_ino)
        self.report.save()
        self.base = baseline(cfg, self.work)
        require(set(getattr(self.base, "archives", {})) == {"backend", "engine"}, "offline-oci-archives")
        evidence = self.base.evidence
        check(evidence["host"] == "amd64" and evidence["candidate"] == cfg["candidate"], "candidate")
        if self.source:
            self.transfer.base = evidence
        check(evidence == self.transfer.base, "candidate-changed")
        return evidence

    def owned(self):
        vm = self.vm
        check(type(vm) is VirtualMachine and vm.created and vm.name == self.name
              and vm.state["external"] is False and (self.owner is None or
              self.owner == (vm.server, vm.state["scope"])), "requires-disposable")
        return vm.verify()

    def cluster(self):
        capacity()
        for image in (K3S, PAUSE):
            cached(image)
        self.vm = vm = VirtualMachine(self.name)
        self.group["cleanup"] = "pending"
        self.report.save()
        vm.provision()
        identity = self.owned()
        self.owner = (vm.server, vm.state["scope"])
        ids = (*self.owner, identity["cluster"], identity["nodes"][0]["uid"])
        if self.source:
            self.transfer.ids = ids
        else:
            check(set(ids).isdisjoint(self.transfer.ids), "reused-cluster")
        self.fixture = f = InstalledFixture(Local(vm, self.work, self.base))
        f.report, f.steps, f.checks = self.report, self.group["steps"], self.group["checks"]
        f.scenario_grace = True
        self.actions = dict(f.actions(None))
        return dict(identity, scope=vm.state["scope"], isolation="kvm", network="none")

    def perform(self, name):
        if name in ("release", "cluster"):
            return getattr(self, name)()
        f, t = self.fixture, self.transfer
        if name in ("promotion", "initialize", "capture", "restore", "recover"):
            self.owned()
        if name == "populate":
            t.control = f.application
            return exercise(f, t, True)
        if name == "capture":
            from .local_backup import Backup
            t.backup = Backup()
            return t.backup.capture(f, t.base["candidate"])
        if name == "reject":
            return t.backup.reject()
        if not self.source:
            if name == "inputs":
                f.operator_secrets()
                return dict(origin="https://"+HOST, issuer=ISSUER)
            if name == "restore":
                return t.backup.restore(f, t.base["candidate"])
            if name == "recover":
                t.backup.verify(f, t.base["candidate"])
                check(f.pin()[0]["metadata"]["labels"][GUARD] == f.revision[:60], "promotion")
                f.handler(f.lab.node["name"])
                images = f.lab.release.images
                args, env = f.lab.command("recover", "--hostname", HOST, "--cluster-issuer", ISSUER,
                    "--ingress-tls-secret", "ingress", "--postgres-secret", "postgres",
                    "--postgres-ca-key", "ca.crt", "--backend-image", images["backend"],
                    "--engine-image", images["engine"], "--recovered-volume", f.recovered["Shared"]["Handle"],
                    "--recovered-history-volume", f.recovered["History"]["Handle"])
                status, output = terminal(args, env, f.password)
                check(status == 0, "recover-incomplete")
                check(output.strip().splitlines()[-3:] == [b"Cluster recovery complete",
                      ("Console URL: https://"+HOST).encode(),
                      b"Open the Console and verify each application's Serving status."], "recover-output")
                check(f.lab.execute("cat", "/run/heads") == b"HHHH", "recover-control")
                return dict(ready=True, heads=2)
            if name == "continuity":
                t.backup.credentials(f)
                check(not f.get("cronjob", "loomspan-retention", MGMT)["spec"].get("suspend"), "schedule")
                return dict(exercise(f, t, False), renewed=True, variableKey=True)
        result = self.actions[name]()
        if name == "isolation":
            self.group["fixture"] = self.report.data.pop("fixture", {})
            result = dict(result, observations="#/environments/"+("0" if self.source else "1")+"/fixture")
        if name == "check":
            result, status = result
            require(not status, "installer-prerequisites")
        return result

    def cleanup(self):
        vm = self.vm
        if vm and vm.created:
            try:
                check(type(vm) is VirtualMachine and vm.name == self.name and vm.state["external"] is False
                      and (self.owner is None or self.owner == (vm.server, vm.state["scope"])), "ownership")
                vm.destroy()
                self.group["cleanup"] = "destroyed"
            except (Exception, KeyboardInterrupt):
                self.group["cleanup"] = "failed"
        else:
            self.group["cleanup"] = "nothing-created"
        if self.work:
            try:
                check(os.path.samestat(self.directory, self.work.lstat()), "directory-changed")
                # Anchor recursive removal to the original directory on Linux.
                for child in Path("/proc/self/fd", str(self.work_fd)).iterdir():
                    if child.is_symlink() or not child.is_dir():
                        child.unlink()
                    else:
                        shutil.rmtree(child)
                check(os.path.samestat(self.directory, self.work.lstat()), "directory-changed")
                self.work.rmdir()
                self.group["work"] = "removed"
            except (Exception, KeyboardInterrupt):
                self.group["work"] = "failed"
            finally:
                if self.work_fd is not None:
                    os.close(self.work_fd)
                    self.work_fd = None
        self.group["applicationDisposal"] = self.group["cleanup"]

    def run(self):
        try:
            for name, step in self.steps.items():
                step.update(status="running", started=now(), reason="checking")
                self.report.save()
                step.update(evidence=self.perform(name), status="pass", reason="verified", ended=now())
                self.report.save()
        except (Exception, KeyboardInterrupt) as exc:
            step.update(status="unmet" if isinstance(exc, Missing) else "fail", reason=reason(exc), ended=now())
            return name
        finally:
            self.cleanup()
        if "failed" in (self.group["cleanup"], self.group["work"]):
            return "cleanup"


def run_recovery(report, config):
    transfer = SimpleNamespace()
    legs = [Leg(report, role, transfer, config) for role in LEGS]
    report.data["transfer"] = "memory-only"
    try:
        for leg in legs:
            blocker = leg.run()
            report.save()
            if blocker:
                report.data["error"] = "blocked-by-"+blocker
                break
    finally:
        for leg in legs:
            gaps = leg.group["gaps"] = []
            for name, step in leg.steps.items():
                if step["status"] != "pass":
                    gaps.append(name)
                if step["status"] == "skipped":
                    step["reason"] = report.data.get("error", "blocked")
        vars(transfer).clear()
        report.data["transfer"] = "memory-released"
    return report.finish()
