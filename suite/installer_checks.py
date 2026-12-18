"""Validate scoped installer evidence, running uncovered workflows on new leases."""
import json
from tempfile import NamedTemporaryFile

from .cloud import CONTROLS
from .docker import Error, ID, UID, check, valid
from .environment import root
from .qualification import authorized, matches, verified
from .release import private
from .report import Report
from .runner import run_cloud


def installation(identity, inventory, release, arch):
    """Require the installed identity recorded by Target.health for each phase."""
    check(matches(identity["release"], release) and identity["cluster"] == inventory["cluster"])
    valid(identity["installation"], UID)
    for key in ("policies", "profile", "revision"):
        valid(identity[key], ID)
    for key in ("loomspan-data", "loomspan-history", "bindings"):
        valid(identity["storage"][key], ID)
    nodes = inventory["nodes"]
    check(identity["nodes"] == sorted(node["uid"] for node in nodes))
    for node in nodes:
        valid(node["uid"], UID)
        check(node["arch"] == arch and node["execution"] in ("native", "emulated")
              and node["kernel"] and node["runtime"] and node["k3s"])
    for role in ("engine", "backend"):
        workload = identity["workloads"][role]
        valid(workload["deployment"], UID)
        valid(workload["pod"], UID)
        valid(workload["imageID"], "sha256:"+ID)
        check(workload["node"] in {node["name"] for node in nodes})


def validate(data, run, release, case, arch, conditions):
    check(data["run"] == run and data["status"] == "pass" and "error" not in data)
    group, = data["environments"]
    check(group["name"] == case and group["cleanup"] == "released" and not group["gaps"])
    for record in [data, group, *group["steps"]]:
        check(record.get("coverage", "installed") == "installed" and
              not record.get("simulated") and "incident" not in record)
    steps = {step["scenario"]: step["evidence"] for step in group["steps"]
             if step["status"] == "pass" and step["reason"] == "verified"}
    check(len(steps) == len(group["steps"]) and matches(steps["release"], release))
    identity = group["identity"]
    inventory = steps["inventory"]
    check(matches(conditions, dict(inventory=inventory, policies=identity["policies"],
                                  revision=identity["revision"], profile=identity["profile"])))
    installation(identity, inventory[0], release, arch)
    revision = identity["revision"]
    check(len(inventory) == (2 if case in ("recover", "fault-recover") else 1))
    for i, environment in enumerate(inventory):
        node, = environment["nodes"]
        valid(environment["cluster"], UID)
        check(environment["family"] == "IPv4" and environment["controls"] == list(CONTROLS))
        prefix = "replacement_" if i else ""
        admin = steps["replacement_admin" if i else "administrator"]
        promotion = steps[prefix+"promote"]
        check(admin["binary"] == release["bundles"][arch]["guard"]
              and admin["revision"] == promotion["revision"] and promotion["guarded"] is True
              and promotion["controls"] == list(CONTROLS) and promotion["publicControl"]
              and promotion["preflight"] == "verify-nodes")
        check({prefix+n for n in ("prepare", "inputs", "check")} <= steps.keys()
              and steps[prefix+"check"] == dict(liveProbes="not-established-by-check"))
        if not i:
            check(admin["revision"] == revision and identity["nodes"] == [node["uid"]])
    for field in ("publication", "revision", "pack"):
        valid(steps["fresh"][field], ID)
    engine = identity["workloads"]["engine"]["pod"]
    if case == "compose":
        valid(steps["reuse"]["session"], ID)
        valid(steps["reconcile"]["session"], ID)
        check(steps["reconcile"]["engine"] == engine)
    if case.startswith("fault-"):
        fault = steps[case]
        check(fault["restored"] is True and fault["path"] == "private"
              and fault["node"] == inventory[-1]["nodes"][0]["name"]
              and fault["revision"] == fault["restoredRevision"] ==
              steps["replacement_admin" if case == "fault-recover" else "administrator"]["revision"]
              and fault["control"] == "inconclusive" and fault["rejection"] == "observed"
              and fault["mutations"] > 0)
    if case.endswith("recover"):
        result = steps["recover"]
        installation(result["identity"], inventory[1], release, arch)
        check(result["identity"]["cluster"] == inventory[1]["cluster"] != identity["cluster"]
              and result["identity"]["release"] == release
              and result["identity"]["revision"] == steps["replacement_admin"]["revision"]
              and result["backup"] == steps["restore"]["backup"] and result["credentials"] == "renewed"
              and result["trace"] == result["history"] == "matched" and result["publication"] == "invoked")
    if case == "retry":
        valid(steps[case]["backup"], ID)
        check(steps[case]["revision"] == revision and
              steps[case]["binary"] == release["bundles"][arch]["guard"])
    if case == "worker":
        result = steps[case]
        joined = result["inventory"]["nodes"]
        check(len(joined) == 2 and node in joined and
              {n["uid"] for n in joined} == {node["uid"], result["quarantined"]} and
              result["quarantined"] != node["uid"] and
              result["promotion"] == steps["promote"] and
              result["before"]["workloads"]["engine"]["pod"] != result["after"]["workloads"]["engine"]["pod"])
        for key in ("before", "after"):
            installation(result[key], result["inventory"], release, arch)
            check(result[key]["revision"] == revision and result[key]["cluster"] == identity["cluster"])
    if case == "maintenance":
        upgrade, rollback = (steps[case][phase] for phase in ("upgrade", "rollback"))
        upgraded = upgrade["identity"]["release"]
        check(upgraded["source"] in ("checkout", "published") and upgraded["version"]
              and upgraded["bundles"][arch] != release["bundles"][arch])
        for phase, selected in ((upgrade, upgraded), (rollback, release)):
            installation(phase["identity"], phase["inventory"], selected, arch)
            check(phase["identity"]["cluster"] == identity["cluster"] and
                  phase["identity"]["nodes"] == identity["nodes"] and
                  phase["inventory"]["nodes"][0]["k3s"] == phase["k3s"])
        check(upgrade["identity"]["revision"] != rollback["identity"]["revision"] == revision
              and upgrade["identity"]["release"] != rollback["identity"]["release"] == release
              and upgrade["identity"]["workloads"]["engine"]["pod"] != engine
              and upgrade["identity"]["workloads"]["engine"]["pod"] !=
              rollback["identity"]["workloads"]["engine"]["pod"]
              and rollback["identity"]["policies"] == identity["policies"]
              and upgrade["k3s"] != rollback["k3s"] == node["k3s"]
              and upgrade["policy"] == rollback["policy"])


def installer(report, cfg, release, key):
    row = report.data["checks"][key]
    case, arch = row["path"], row["variant"]
    spec = cfg.get("installers", {}).get(key, {})
    if not spec:
        return
    row.update(expected="verified-installer-workflow", controller="available")
    for prior in spec.get("prior", []):
        try:
            run = valid(prior["run"], "[0-9a-f]{32}")
            data = json.loads(private(root()/"reports"/(run+".json")).read_bytes())
            validate(data, run, release.evidence, case, arch, prior["conditions"])
            check(data["environments"][0]["steps"] and
                  all(s["evidence"]["publicControl"] == cfg["publicControl"]
                      for s in data["environments"][0]["steps"] if s["scenario"].endswith("promote")))
        except (Error, KeyError, TypeError, ValueError, OSError, IndexError, AttributeError):
            row.update(reason="incompatible-report")
            continue
        row.update(source=run, observed="reused")
        verified(report, key)
        report.save()
        return
    if "site" not in spec:
        return
    site = dict(spec["site"])
    if case == "worker":
        check(site["worker"]["arch"] == arch, "worker-architecture")
    for target in [site] + ([site["replacement"]] if case.endswith("recover") else []):
        authorized(cfg, target)
        check(target["purpose"] == case and len(target["nodes"]) == 1
              and next(iter(target["nodes"].values()))["arch"] == arch, "installer-target")
    for field in ("source", "version", "candidate", "bundles", "archives", "framework", "checkout"):
        check(field not in site or field in cfg and site[field] == cfg[field], "installer-build")
        if field in cfg:
            site[field] = cfg[field]
    child = Report()
    row.update(status="running", source=child.id, reason="installer")
    report.save()
    try:
        with NamedTemporaryFile("w") as file:
            json.dump(site, file)
            file.flush()
            check(run_cloud(child, case, file.name) == 0, "installer-failure")
        group, = child.data["environments"]
        identity = group["identity"]
        conditions = dict(inventory=group["steps"][1]["evidence"], policies=identity["policies"],
                          revision=identity["revision"], profile=identity["profile"])
        validate(child.data, child.id, release.evidence, case, arch, conditions)
        row.update(observed="executed")
        verified(report, key)
    except (Exception, KeyboardInterrupt):
        row.update(status="fail", reason="installer-failure")
        raise
    finally:
        report.save()
