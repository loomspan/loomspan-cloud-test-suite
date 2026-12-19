from dataclasses import dataclass
from secrets import token_hex

from . import fixtures
from .docker import Missing, check
from .environment import Environment
from .report import now, reason


@dataclass(frozen=True)
class Scenario:
    name: str
    group: str
    depends: tuple = ()
    start: str = "installed"
    nodes: int = 1
    shared: bool = True


SCENARIOS = {s.name: s for s in (
    Scenario("fresh", "setup", start="clean"),
    Scenario("data", "basic"),
    Scenario("same", "basic", ("data",)),
    Scenario("cross", "placement", ("same",), nodes=2),
    Scenario("disrupt", "destructive", shared=False),
)}


def select(scenario=None, group=None):
    check(not (scenario and group), "ambiguous-selection")
    chosen = []

    def add(item):
        for dep in item.depends:
            add(SCENARIOS[dep])
        if item not in chosen:
            chosen.append(item)

    for item in SCENARIOS.values():
        if (scenario is None or scenario == item.name) and (group is None or group == item.group):
            add(item)
    check(chosen, "unknown-selection")
    return chosen


def run(report, chosen, name=None, retain=False):
    check(name is None or (name and all(s.shared for s in chosen) and not retain),
          "requires-disposable")
    shared = [s for s in chosen if s.shared]
    batches = ([shared] if shared else []) + [[s] for s in chosen if not s.shared]
    for batch in batches:
        execute(report, batch, name, retain)
    return report.finish()


def execute(report, batch, name, retain):
    env = Environment(name or "run-" + token_hex(12))
    fresh = SCENARIOS["fresh"]
    order = [fresh] + [s for s in batch if s.start == "installed"]
    steps = {s.name: dict(scenario=s.name, status="skipped", reason="blocked") for s in order}
    group = dict(name=env.name, cleanup="pending", steps=list(steps.values()))
    report.data["environments"].append(group)
    report.save()
    setup = False
    interrupted = False
    failed = False
    try:
        for scenario in order:
            step = steps[scenario.name]
            if interrupted or (scenario != fresh and not setup) or any(
                    steps[d]["status"] != "pass" for d in scenario.depends):
                continue
            step.update(started=now(), status="running", reason="checking")
            report.save()
            try:
                if scenario == fresh:
                    if not name:
                        env.provision(max(s.nodes for s in order))
                    group["identity"] = env.verify()
                    group["identity"].pop("placement")
                    if "marker" in env.state:
                        step.update(status="skipped", reason="verified-installation")
                    else:
                        fixtures.install(env)
                        step.update(status="pass", reason="installed")
                    group.update(identity=env.verify(), fixture=fixtures.VERSION)
                    # Inspect includes prior placement history. Only report this run's observations.
                    group["identity"].pop("placement")
                    setup = True
                else:
                    if len(env.state["nodes"]) < scenario.nodes:
                        raise Missing("insufficient-nodes")
                    step["placement"] = fixtures.exercise(env, scenario.name, report.id)
                    step.update(status="pass", reason="verified")
            except (Exception, KeyboardInterrupt) as exc:
                interrupted = isinstance(exc, KeyboardInterrupt)
                failed = True
                step.update(status="unmet" if isinstance(exc, Missing) else "fail",
                            reason=reason(exc))
            finally:
                step["ended"] = now()
                report.save()
                if scenario != fresh and scenario.shared and env.state.get("status") == "busy":
                    try:
                        fixtures.reset(env)
                        step["reset"] = "pass"
                    except (Exception, KeyboardInterrupt) as exc:
                        interrupted |= isinstance(exc, KeyboardInterrupt)
                        failed = True
                        setup = False
                        step.update(reset="failed", reset_reason=reason(exc))
                    report.save()
    finally:
        if name:
            group["cleanup"] = ("failed" if env.state.get("status")
                                in ("busy", "dirty", "partial") else "preserved")
        elif not env.created:
            group["cleanup"] = "nothing-created"
        elif failed and retain:
            group["cleanup"] = "retained"
        else:
            try:
                env.destroy()
                group["cleanup"] = "destroyed"
            except (Exception, KeyboardInterrupt) as exc:
                interrupted |= isinstance(exc, KeyboardInterrupt)
                group.update(cleanup="failed", cleanup_reason=reason(exc))
        report.save()
    if interrupted:
        report.finish()
        raise KeyboardInterrupt()


CLOUD = ("build", "local", "local-install", "local-retry", "local-maintenance", "local-upgrade",
         "local-recovery", "authenticated", "regressions", "qualify", "install", "compose", "attach",
         "fault-initialize", "fault-reconcile", "fault-recover", "retry", "worker", "maintenance", "recover")


def run_cloud(report, case, config, selection=()):
    if case == "regressions":
        from .local import run_local
        from .regressions import CASES, GROUPS
        check(selection == CASES or selection in GROUPS.values() or
              (len(selection) == 1 and selection[0] in CASES), "invalid-selection")
        return run_local(report, config, authenticated=True, scenario_grace=True, regressions=selection)
    check(not selection, "invalid-selection")
    if case == "local-recovery":
        from .local_recovery import run_recovery
        return run_recovery(report, config)
    if case in ("local-retry", "local-maintenance", "local-upgrade"):
        from .docker import Error
        from .local import run_local
        from .local_retry import selection_from
        if case == "local-maintenance":
            from .local_maintenance import selection_from
        elif case == "local-upgrade":
            from .local_upgrade import selection_from
        try:
            selected = selection_from(config)
        except Error as exc:
            report.data["error"] = reason(exc)
            return report.finish()
        if case == "local-upgrade":
            return run_local(report, config, installed=True, authenticated=True,
                             scenario_grace=True, upgrade=selected)
        if case == "local-maintenance":
            return run_local(report, config, installed=True, authenticated=True,
                             scenario_grace=True, maintenance=selected)
        return run_local(report, config, installed=True, authenticated=True, retry=selected)
    if case == "local-install":
        from .local import run_local
        from .regressions import CASES
        return run_local(report, config, installed=True, authenticated=True,
                         scenario_grace=True, regressions=CASES)
    if case == "authenticated":
        from .local import run_local
        return run_local(report, config, authenticated=True)
    if case == "qualify":
        from .qualification import qualify
        return qualify(report, config)
    if case == "local":
        from .local import run_local
        return run_local(report, config)
    from tempfile import TemporaryDirectory
    from .cloud import workflow
    targets = []
    steps = {}
    group = dict(name=case, cleanup="pending", steps=[])
    report.data["environments"].append(group)
    with TemporaryDirectory() as directory:
        try:
            if case == "build":
                import json
                from .candidate import build
                from .release import private
                actions = dict(build=lambda: build(json.loads(private(config).read_bytes()),
                                                   report.id, report))
            else:
                actions = workflow(report.id, case, config, directory, targets, group)
            for name in actions:
                steps[name] = dict(scenario=name, status="skipped", reason="blocked")
            group["steps"] = list(steps.values())
            report.save()
            for name, action in actions.items():
                step = steps[name]
                step.update(status="running", started=now(), reason="checking")
                report.save()
                try:
                    result = action()
                    if result is None and name == "fresh" and case == "attach":
                        step.update(status="skipped", reason="verified-installation")
                    else:
                        step.update(status="pass", reason="verified", evidence=result)
                except (Exception, KeyboardInterrupt) as exc:
                    step.update(status="unmet" if isinstance(exc, Missing) else "fail",
                                reason=reason(exc))
                    break
                finally:
                    step.update(ended=now())
                    report.save()
        except (Exception, KeyboardInterrupt) as exc:
            report.data["error"] = reason(exc)
        finally:
            group["gaps"] = [name for name, step in steps.items()
                             if step["status"] != "pass" and step["reason"] != "verified-installation"]
            if case == "build":
                group["cleanup"] = ("candidate-retained" if not group["gaps"] else
                                    "inspect-build" if report.data.get("buildPhase") else "nothing-created")
            else:
                group["cleanup"] = ("preserved" if case == "attach" or group.get("preserved")
                                    else "nothing-created")
            for target in reversed(targets):
                if target.owned:
                    try:
                        target.site("release")
                        if group["cleanup"] != "failed":
                            group["cleanup"] = "released"
                    except (Exception, KeyboardInterrupt) as exc:
                        group.update(cleanup="failed", cleanup_reason=reason(exc))
                    report.save()
    return report.finish()
