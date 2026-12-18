"""Dedicated deployment and recovery workflows on leased test infrastructure."""
import re

from .cloud import ENGINE, GUARD, MANAGEMENT, POLICY, uid
from .docker import ID, UID, check, valid
from .release import digest


def audit(events):
    """Only temporary probe Pod mutations may occur during failed preflight."""
    probes = {}
    for event in events:
        check(event["resource"] == "pods" and event["namespace"] in (ENGINE, MANAGEMENT)
              and re.fullmatch("loomspan-probe-[0-9a-f]{24}", event["name"]), "unexpected-write")
        key = (event["namespace"], event["name"], valid(event["uid"], UID))
        if event["verb"] == "create":
            check(key not in probes, "duplicate-probe")
            probes[key] = True
        else:
            check(event["verb"] == "delete" and probes.pop(key, False), "unexpected-write")
    check(events and not probes, "probe-cleanup")


def fault(target, operation, app=None, handles=None):
    check(not target.shared, "dedicated")
    node, = target.nodes
    target.promote()
    revision = target.revision
    before = target.site("snapshot")["resources"]
    check(before, "snapshot")
    if app:
        app.verify()
    try:
        target.site("disconnect-private", node=node)
        cursor = target.site("start-audit")["cursor"]
        try:
            output = target.installer(operation, handles, negative=True)
        finally:
            log = target.site("stop-audit", cursor=cursor)
        check(log["from"] == cursor and log["to"] > cursor and not log["gaps"], "audit")
        audit(log["events"])
        expected = f"node {node} control probe: private check failed"
        check(expected.encode() in output, "wrong-preflight-path")
        check(before == target.site("snapshot")["resources"], "state-change")
    finally:
        target.site("restore-private", node=node)
        target.promote()
        check(target.revision == revision, "revision-drift")
        if app:
            app.verify()
    return dict(node=node, path="private", control="inconclusive", rejection="observed",
                revision=revision, restoredRevision=target.revision,
                restored=True, mutations=len(log["events"]))


def interruptions(target):
    node, = target.nodes
    binary = target.release.root / target.nodes[node]["arch"] / "loomspan-guard"
    data = dict(node=node, binary=str(binary), sha256=digest(binary.read_bytes()))
    original = target.site("interrupt-node", **data)
    backup = valid(original["backup"], ID)
    check(original["signal"] == 9 and original["original"] == backup, "interruption")
    try:
        conflict = target.site("conflict-node", **data)
        check(conflict["exit"] != 0 and conflict["backup"] == backup
              and valid(conflict["before"], ID) == conflict["after"] != backup, "template-conflict")
    finally:
        target.site("restore-template", node=node, backup=backup)
    first = target.admin(node)
    check(first == target.admin(node) and target.site("handler", node=node)["backup"] == backup,
          "retry")
    return dict(backup=backup, **first)


def worker(target, app):
    worker = target.config["worker"]
    name = valid(worker["name"], r"[a-z0-9][a-z0-9.-]{0,62}")
    check(name not in target.nodes and worker["execution"] in ("native", "emulated")
          and worker["arch"] in target.release.bundles, "worker")
    joined = target.site("join", node=name)
    observed = target.get("node", name)
    check(GUARD not in observed["metadata"]["labels"]
          and "node-role.kubernetes.io/control-plane" not in observed["metadata"]["labels"]
          and uid(observed) == joined["uid"], "worker-quarantine")
    target.nodes[name] = dict(worker, uid=uid(observed))
    target.set_profile(worker["profile"])
    inventory = target.inventory(clean=False)
    target.admin(name)
    promotion = target.promote()
    before = target.health()
    app.verify()
    old = before["workloads"]["engine"]["pod"]
    target.site("replace-engine", uid=old)
    after = target.health()
    check(after["workloads"]["engine"]["pod"] != old, "engine-not-replaced")
    app.verify()
    return dict(inventory=inventory, before=before, after=after, promotion=promotion,
                quarantined=uid(observed))


def maintenance(target, app, upgrade):
    node, = target.nodes
    policy = uid(target.get("networkpolicy", POLICY, ENGINE))
    original_release = target.release
    original_version = target.nodes[node]["version"]
    original_revision = target.revision
    previous = target.health()
    evidence = {}

    def transition(phase, release, version, profile, old):
        target.site("quiesce", pod=old)
        meta = target.pin(write=True)[0]["metadata"]
        target.kube("label", "node", node, GUARD + "-",
                    "--resource-version=" + valid(meta["resourceVersion"], r"\d+"))
        check(not target.get("pods", namespace=ENGINE)
              and GUARD not in target.pin()[0]["metadata"]["labels"], "maintenance-quarantine")
        target.site("switch-k3s", version=version)
        target.nodes[node]["version"] = version
        target.release = release
        target.set_profile(profile)
        inventory = target.inventory(clean=False)
        prior = target.revision
        target.revision = None
        result = target.installer("verify-nodes", negative=True)
        check(f"node {node} guarded probe: revision check failed".encode() in result,
              "mixed-revision")
        target.admin(node)
        check(target.revision != prior, "unchanged-guard")
        if phase == "rollback":
            check(target.revision == original_revision, "wrong-rollback-guard")
        rendered = target.installer("render-egress").decode()
        target.site("apply-egress", manifest=rendered)
        check(uid(target.get("networkpolicy", POLICY, ENGINE)) == policy, "policy-replaced")
        target.promote()
        target.installer("reconcile")
        return target.health(), inventory

    for phase, release, version, profile in [
            ("upgrade", upgrade, target.config["upgrade"]["k3s"], target.config["upgrade"]["profile"]),
            ("rollback", original_release, original_version, target.config["profile"])]:
        check(version != target.nodes[node]["version"], "same-k3s")
        old = previous["workloads"]["engine"]["pod"]
        cursor = target.site("start-audit")["cursor"]
        try:
            previous, inventory = transition(phase, release, version, profile, old)
        finally:
            trace = target.site("stop-audit", cursor=cursor)
        current = previous["workloads"]["engine"]["pod"]
        check(current != old, "stale-sandbox")
        check(trace["from"] == cursor and trace["to"] > cursor and not trace["gaps"]
              and trace["starts"] == [dict(uid=current, runtime="loomspan-guard",
                                            revision=target.revision)], "unprotected-start")
        app.verify()
        evidence[phase] = dict(identity=previous, k3s=version, policy=policy, inventory=inventory)
    return evidence


def quiescent(pod, namespace):
    if pod.get("status", {}).get("phase") in ("Succeeded", "Failed"):
        return True
    # Cloud keeps the read-only trace share mounted independently of Go.
    labels = pod.get("metadata", {}).get("labels", {})
    spec = pod.get("spec", {})
    containers = spec.get("containers", [])
    if (namespace != MANAGEMENT or labels.get("app.kubernetes.io/name") != "loomspan-storage-keepalive"
            or spec.get("initContainers") or spec.get("ephemeralContainers") or len(containers) != 1):
        return False
    keeper = containers[0]
    return (keeper.get("name") == "keepalive" and keeper.get("command") == ["/bin/sleep", "infinity"]
            and not keeper.get("volumeDevices")
            and all(m.get("readOnly") is True for m in keeper.get("volumeMounts", [])))


def backup(source, replacement, app):
    check(source.cluster != replacement.cluster and not source.shared and not replacement.shared,
          "replacement")
    source.health()
    app.verify()
    snapshot = source.site("quiesce-backup")
    check(snapshot["writers"] == [] and all(
        quiescent(pod, ns) for ns in (ENGINE, MANAGEMENT)
        for pod in source.get("pods", namespace=ns)), "writers")
    group = valid(snapshot["set"], ID)
    for key in ("postgres", "shared", "history"):
        check(snapshot[key]["set"] == group and valid(snapshot[key]["digest"], ID), "backup-set")
    check(snapshot["history"]["files"] == snapshot["sqliteFiles"]
          and snapshot["sqliteFiles"], "sqlite-sidecars")
    restored = replacement.site("restore", backup=group)
    check(restored["postgres"] == snapshot["postgres"], "postgres-restore")
    handles = {}
    for key, access in [("shared", "rwx"), ("history", "rwo")]:
        handle = handles[key] = restored[key]["handle"]
        check(restored[key]["source"] == snapshot[key], "restore-pair")
        volume = replacement.get("volumes.longhorn.io", valid(handle, r"[a-z0-9.-]+"),
                                 "longhorn-system")
        check(volume["status"]["state"] == "detached" and volume["spec"]["encrypted"] is True
              and volume["spec"]["accessMode"] == access, "detached-restore")
    check(handles["shared"] != handles["history"], "same-volume")
    return snapshot, handles


def recovered(target, app, snapshot, handles):
    identity = target.health()
    for claim, key in [("loomspan-data", "shared"), ("loomspan-history", "history")]:
        check(identity["storage"][claim] == digest(handles[key].encode()), "restore-binding")
    actual = target.site("credentials")
    for key in ("console", "tls"):
        check(valid(actual[key], ID) != valid(snapshot[key], ID), "credential-reuse")
    for key in ("protected", "historyRecord", "trace"):
        check(valid(actual[key], ID) == valid(snapshot[key], ID), "restored-data")
    app.verify()
    return dict(identity=identity, backup=snapshot["set"], publication="invoked",
                history="matched", trace="matched", credentials="renewed")
