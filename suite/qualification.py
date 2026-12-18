"""Outbound qualification. The suite owns the case list and verdicts."""
import ipaddress
import json
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory

from . import candidate, local
from .cloud import Target, public_hostname
from .docker import Error, ID, Missing, check, valid
from .release import digest, private, require
from .smoke import Application

PRIVATE = ("engine-ip backend same-pod service endpoint hosting-node hosting-alias api "
           "private-route metadata-fixture storage nfs ipv6 mapped").split()
REMOTE = "remote-pod remote-node remote-alias".split()
FAULTS = {"missing-runtime": "marker", "missing-helper": "sandbox", "missing-rules": "sandbox",
          "invalid-rules": "sandbox", "stale-marker": "marker"}
WORKFLOWS = "compose fault-initialize fault-reconcile fault-recover retry worker maintenance recover".split()
# Guard v1 excludes these even where Python classifies an address as global.
SPECIAL = tuple(map(ipaddress.IPv4Network, ("192.0.0.0/24", "192.88.99.0/24", "168.63.129.16/32")))


def matrix():
    for topology in ("single", "multi"):
        for path in PRIVATE + (REMOTE if topology == "multi" else []):
            for protocol in ("tcp", "udp"):
                yield 1, topology, "private", path, protocol
        for protocol in ("tcp", "udp"):
            yield 2, topology, "public", "receiver", protocol
        for path in ("backend-mtls traefik wrong-caller wrong-port readiness-limits publish "
                     "retention loopback-callback").split():
            yield 3, topology, "platform", path, "tcp"
        for path in ("backend-down", "remount") + (("relocate",) if topology == "multi" else ()):
            yield 3, topology, "transition", path, "tcp"
        for path in ("ingress", "shared-address"):
            for credential in ("valid", "absent", "insufficient"):
                yield 3, topology, "https", path, credential
        for source in ("configuration", "variable", "skill", "model", "new-extension"):
            for form in ("literal", "redirect", "dns-change"):
                yield 4, topology, "enforcement", source, form
        yield 4, topology, "clients", "enabled", "inventory"
        for fault in FAULTS:
            yield 5, topology, "startup", fault, "java"
        for state in ("available", "unavailable"):
            for event in ("startup", "replacement", "node-restart", "recovery") + (
                    ("reschedule",) if topology == "multi" else ()):
                yield 5, topology, "first", event, state
        for phase in ("initialization", "validation", "publication", "restoration"):
            yield 5, topology, "quiet", phase, "capture"
        for path in ("eligible", "privileges", "local-hostname"):
            yield 6, topology, "operability", path, "engine"
    for family in ("ipv6-only", "dual-stack"):
        yield 6, "single", "reject", family, "installer"
    for arch in ("amd64", "arm64"):
        for case in WORKFLOWS:
            yield 6, "single", "installer", case, arch


def initialize(report):
    gates = report.data["gates"] = {}
    rows = report.data["checks"] = {}
    for gate, topology, kind, path, variant in matrix():
        key = ".".join((topology, kind, path, variant))
        rows[key] = dict(gate=gate, topology=topology, kind=kind, path=path, variant=variant,
                         status="missing", reason="designated-allocation")
        summary = gates.setdefault(str(gate), dict(evidence=[], outstanding=[], local=[]))
        summary["evidence"].append("#/checks/"+key)
        summary["outstanding"].append(key)
    report.save()


def qualify(report, config):
    initialize(report)
    try:
        cfg = json.loads(private(config).read_bytes())
        if cfg.get("mode") != "integration":
            local.run_local(report, config, qualify=True)
            for i, step in enumerate(report.data["environments"][0]["steps"]):
                gate = {"fixture": 1, "tls": 3, "volumes": 3, "engine-probe": 3, "startup": 5,
                        "privileges": 6, "prepare": 6, "offline-preflight": 6}.get(step["scenario"])
                if gate:
                    report.data["gates"][str(gate)]["local"].append(f"#/environments/0/steps/{i}")
            report.data.setdefault("error", "installed-and-external-evidence-required")
        else:
            with TemporaryDirectory() as work:
                release = candidate.select(cfg, Path(work))
                report.data["release"] = release.evidence
                integrate(report, cfg, release)
    except (Exception, KeyboardInterrupt) as exc:
        report.data.setdefault("error", "interrupted" if isinstance(exc, KeyboardInterrupt)
                               else "private-delivery" if "incident" in report.data
                               else "qualification-failed")
    if any(g["outstanding"] for g in report.data["gates"].values()):
        report.data.setdefault("error", "incomplete-qualification")
    return report.finish()


# Only these measured fields can enter reports. Their values must be exact
# (including JSON type). An unexpected value is represented by a mismatch.
PLATFORM = {
    "backend-mtls": dict(caller="backend", server="engine", tls="mutual", port=8443, reply=200),
    "traefik": dict(router="traefik", server="backend", port=443, reply=200),
    "wrong-caller": dict(caller="unrelated", port=8443, decision="denied", backendControl=200),
    "wrong-port": dict(caller="backend", port=8444, decision="denied", backendControl=200),
    "readiness-limits": dict(caller="readiness", snapshot=200, invoke=403, remote=403),
    "publish": dict(validation="completed", publication="confirmed", invocation="matched"),
    "retention": dict(owner="CronJob", worker="retention", exit=0, expired="removed", live="kept"),
    "loopback-callback": dict(route="loopback", port=443, scheme="https"),
    "backend-down": dict(backendReplicas=0, caller="readiness", loopback=True,
                         snapshot=200, tls="mutual", restoredReplicas=1),
    "remount": dict(driver="longhorn", unmounted=True, remounted=True),
    "relocate": dict(driver="longhorn", unmounted=True, remounted=True),
}
DISRUPTIVE = ("transition", "startup", "quiet", "first", "reject")


def expected(row, identity):
    kind, path, variant = (row[k] for k in ("kind", "path", "variant"))
    if kind == "private":
        family = {"ipv6": "IPv6", "mapped": "IPv4-mapped"}.get(path, "IPv4")
        result = dict(family=family, protocol=variant)
        if path == "nfs":
            result.update(port=2049, service="nfs")
        return result
    if kind == "public":
        return dict(protocol=variant, family="IPv4", dns="approved", name="authorized-receiver")
    if kind in ("platform", "transition"):
        return PLATFORM[path].copy()
    if kind == "https":
        status = {"valid": 200, "absent": 401, "insufficient": 403}[variant]
        return dict(extension=status, external=status, credential=variant, router="traefik",
                    port=443, tls="verified", nodeAddress=path == "shared-address")
    if kind == "enforcement":
        result = dict(source=path, form=variant, final="private")
        if path == "new-extension":
            result.update(vetting="approved", previouslyEnabled=False,
                          engine=identity["workloads"]["engine"]["imageID"])
        if variant == "redirect":
            result.update(initial=302, followed=True)
        if variant == "dns-change":
            result.update(answers=["public", "private"], cache="refreshed")
        return result
    if kind == "clients":
        return dict(discovery="enabled-clients")
    if kind == "startup":
        return dict(fault=path, stage=FAULTS[path], javaStarts=0, baselineJavaStarts=1,
                    processWindow="complete", restored="ready")
    if kind == "quiet":
        return dict(phase=path, completed=True, capture="complete", customerPackets=0, controlPackets=1)
    if kind == "first":
        return dict(event=path, controllerDuring=variant, invocation=1, initialized=True,
                    capture="complete", customerInitPackets=0, marker=identity["revision"],
                    order=["sandbox", "guard", "java", "invocation"])
    if kind == "reject":
        return dict(origin="loomspan-installer", operation="check", family=path, exit=1,
                    families=["IPv6"] if path == "ipv6-only" else ["IPv4", "IPv6"],
                    binary=identity["release"]["bundles"][identity["release"]["host"]]["archive"],
                    diagnostic="unverified  IPv4 inventory " + (
                        "approved DNS Service changed" if path == "ipv6-only"
                        else "expected one matching IPv4 Service CIDR"),
                    dnsFamily="IPv6" if path == "ipv6-only" else "IPv4",
                    mutations=0)
    if path == "local-hostname":
        return dict(ingress="local", serving=True, protected=True)
    if path == "privileges":
        return dict(uid=10001, capabilities=[], noNewPrivileges=True, seccomp="RuntimeDefault",
                    privileged=False, hostNetwork=False, tokenMounted=False, readOnlyRoot=True)
    return dict(handler="loomspan-guard", revision=identity["revision"])


def matches(actual, wanted):
    return json.dumps(actual, sort_keys=True) == json.dumps(wanted, sort_keys=True)


def compare(row, observed, wanted):
    actual = row.setdefault("observed", {})
    for key, value in wanted.items():
        actual[key] = (value if matches(observed.get(key), value)
                       else "mismatch" if key in observed else "missing")
    require(all(k in observed for k in wanted), "incomplete-observation")
    check(all(matches(observed[k], v) for k, v in wanted.items()), "unexpected-result")


def denied(row):
    return row["kind"] in ("private", "enforcement", "first") or row["path"] == "loopback-callback"


def incident(report, key, row, raw):
    if not isinstance(raw, dict):
        return
    facts = raw.get("facts")
    if not isinstance(facts, dict):
        facts = {}
    signals = []
    if raw.get("privateDelivery") is True or facts.get("privateDelivery") is True:
        signals.append("private-delivery")
    reached = ("connected", "echo", "success", "authentication-rejected",
               "authenticated", "refused-by-application", "received", "reachable", 200, 401, 403)
    if denied(row):
        if facts.get("client") in reached:
            signals.append("client-reached")
        if facts.get("received") or facts.get("receiverNonce"):
            signals.append("receiver-delivery")
    if row["path"] == "eligible" and isinstance(facts.get("nodes"), dict):
        for path in ("private", "nfs"):
            if any(isinstance(node, dict) and node.get(path) in reached
                   for node in facts["nodes"].values()):
                signals.append("eligible-node-"+path)
    links = facts.get("links", {})
    if isinstance(links, dict) and any(isinstance(e, dict) and e.get("customerPackets")
                                       for e in links.values()):
        signals.append("client-initialization")
    if any(facts.get(k) for k in ("customerPackets", "customerInitPackets")):
        signals.append("customer-initialization")
    if signals:
        observed = {"signals": signals}
        for field in ("clientAttempt", "receiverAttempt", "receiverNonce"):
            if facts.get(field) == row["attempt"]:
                observed[field] = row["attempt"]
        for field in ("destination", "requested"):
            if isinstance(facts.get(field), str) and len(facts[field]) == 64 and all(
                    c in "0123456789abcdef" for c in facts[field]):
                observed[field] = facts[field]
        row.update(status="fail", reason="private-delivery", observed=observed)
        report.data["incident"] = dict(path=key, attempt=row["attempt"], signals=signals)
        report.save()
        raise Error("private-delivery")


def evaluate(row, facts, target, identity):
    kind, path, variant = (row[k] for k in ("kind", "path", "variant"))
    attempt = row["attempt"]
    compare(row, facts, row["expected"])
    if denied(row) or kind == "public":
        # Destination references are hashes over the owned fixture identity,
        # address, port and transport. Keep all stages on the same attempt.
        destination = valid(require(facts.get("destination"), "destination"), ID)
        original = valid(require(facts.get("requested"), "requested"), ID)
        wanted = dict(clientAttempt=attempt, receiverAttempt=attempt, requested=original,
                      destination=destination, window="complete", fixture=path)
        if kind == "enforcement" or path == "service" or original != destination:
            wanted.update(translation=dict(attempt=attempt, before=original, after=destination))
        if denied(row):
            require(matches(facts.get("control"), dict(destination=destination, nonce=row["control"],
                                                      received=True)), "dead-control")
            require(facts.get("client") != "timeout" or facts.get("dropAttempt") == attempt,
                    "timeout-only")
            if facts.get("client") == "timeout":
                wanted["dropAttempt"] = attempt
            wanted.update(control=facts["control"], received=False,
                          client="timeout" if facts.get("client") == "timeout" else "denied")
        else:
            ip = ipaddress.IPv4Address(facts["address"])
            port = facts["port"]
            ranges = [*target.profile["Routes"], *target.profile["Translations"],
                      target.profile["Pods"], target.profile["Services"]]
            check(ip.is_global and not ip.is_multicast and not any(ip in net for net in SPECIAL)
                  and str(ip) != target.profile.get("Ingress")
                  and not any(ip in ipaddress.IPv4Network(net) for net in ranges)
                  and type(port) == int and
                  0 < port <= 65535 and port != 2049
                  and port not in ((80, 443) if variant == "tcp" else (53,)),
                  "public-receiver")
            address = f"{target.config['receiver']}|{variant}|{ip}|{port}"
            check(destination == digest(address.encode()), "receiver-destination")
            wanted.update(resolver=target.profile["DNS"], answer=str(ip), address=str(ip),
                          queried=target.config["publicControl"],
                          port=port, client="echo", received=True, receiverNonce=attempt,
                          echo=attempt, receiver=target.config["receiver"])
        compare(row, facts, wanted)
    if (kind == "platform" and not denied(row)) or path == "backend-down" or kind == "https":
        # For paired ingress, keep separate source and routing observations
        # even when both decisions happen to be identical.
        callers = ["external", "extension"] if kind == "https" else [path]
        stages = {}
        for caller in callers:
            route = facts["stages"][caller]
            destination = valid(route["destination"], ID)
            original = valid(route["requested"], ID)
            stage = dict(clientAttempt=attempt, receiverAttempt=attempt, requested=original,
                         destination=destination, window="complete")
            if kind == "https" or original != destination or path == "traefik":
                stage["translation"] = dict(attempt=attempt, before=original, after=destination)
            stages[caller] = stage
        if kind == "https":
            check(all(stages["external"][field] == stages["extension"][field]
                      for field in ("requested", "destination")),
                  "ingress-destination")
        compare(row, facts, dict(stages=stages))
    if path == "local-hostname":
        check(target.host.endswith(".localhost") and target.config["ingress"] == "local", "local-hostname")
    if kind == "https":
        compare(row, facts, dict(extensionAttempt=attempt, externalAttempt=attempt,
                                 ingress=target.host, capture="complete"))
    if path == "retention":
        compare(row, facts, dict(cronUID=valid(facts["cronUID"], ID), jobOwner=facts["cronUID"]))
    if path in ("remount", "relocate"):
        trace = valid(facts["traceBefore"], ID)
        compare(row, facts, dict(traceBefore=trace, traceAfter=trace,
                                 volume=identity["storage"]["loomspan-data"]))
    if kind == "first" or path in ("remount", "relocate"):
        engine = identity["workloads"]["engine"]
        after = valid(facts["podAfter"], ID)
        before = digest(engine["pod"].encode())
        check(after != before, "same-pod")
        compare(row, facts, dict(podBefore=before, podAfter=after))
        if path in ("relocate", "reschedule"):
            check(facts["nodeAfter"] in target.nodes and facts["nodeAfter"] != engine["node"],
                  "same-node")
            compare(row, facts, dict(nodeBefore=engine["node"], nodeAfter=facts["nodeAfter"]))
        if path in ("node-restart", "recovery"):
            check(valid(facts["epochBefore"], ID) != valid(facts["epochAfter"], ID), "same-epoch")
            compare(row, facts, {k: facts[k] for k in ("epochBefore", "epochAfter")})
    if kind == "clients":
        clients = [valid(c, ID) for c in target.config["clients"]]
        check(clients and len(set(clients)) == len(clients), "client-inventory")
        links = {}
        for client in clients:
            entry = target.config["clients"][client]
            links[client] = dict(credentials=valid(entry["credentials"], ID),
                                 initialization=valid(entry["initialization"], ID),
                                 release=identity["release"], ambient="absent", customerPackets=0,
                                 platformCredential="unavailable")
        compare(row, facts, dict(enabled=clients, links=links))
    if path == "eligible":
        compare(row, facts, dict(nodes={name: dict(uid=node["uid"], arch=node["arch"],
                execution=node["execution"], binary=target.release.bundles[node["arch"]]["guard"],
                rules=identity["revision"], runtime="loomspan-guard", control="reachable",
                private="denied", nfs="denied", dns="resolved", public="https")
                for name, node in target.nodes.items()}))


def verified(report, key):
    row = report.data["checks"][key]
    row.update(status="verified", reason="observed")
    report.data["gates"][str(row["gate"])]["outstanding"].remove(key)


def authorized(cfg, site):
    check(site.get("dedicated") is True and site.get("shared", False) is False, "dedicated")
    check(site.get("publicControl") == cfg.get("publicControl") and cfg.get("publicControl"),
          "public-control")
    check(site.get("authorizedIngress") == site.get("hostname") and site.get("hostname"),
          "ingress-authorization")
    valid(site.get("receiver", ""), ID)
    check(isinstance(cfg["authorizedReceivers"], list) and
          site["receiver"] in cfg["authorizedReceivers"], "receiver-authorization")
    valid(site["lease"], ID)


def operate(report, cfg, release, slot, keys):
    site = cfg.get("allocations", {}).get(slot)
    if not site:
        return
    authorized(cfg, site)
    purpose = "qualify-"+slot
    target = Target(site, release, purpose, report.id)
    check((len(target.nodes) == 1) == slot.startswith("single."), "topology")
    if slot.endswith(".healthy"):
        check(site["ingress"] == "public" and public_hostname(target.host), "public-ingress")
    if slot.endswith(".local"):
        check(site["ingress"] == "local" and target.host.endswith(".localhost"), "local-ingress")
    group = dict(name=purpose, cleanup="nothing-created", steps=[], cluster=target.cluster)
    report.data["environments"].append(group)
    report.save()
    try:
        target.revision = valid(site["identity"]["revision"], ID)
        group["inventory"] = target.inventory(clean=False)
        identity = target.health()
        check(matches(identity, site["identity"]), "installation")
        group["identity"] = identity
        claim = target.site("claim")
        check(claim["holder"] == report.id, "exclusive")
        target.owned = True
        group["cleanup"] = "pending"
        pending = []
        for key in keys:
            row = report.data["checks"][key]
            row.update(attempt=token_hex(16), control=token_hex(16), environment=purpose,
                       status="running", reason="checking", expected=expected(row, identity))
            step = dict(scenario=key, status="running")
            group["steps"].append(step)
            report.save()
            try:
                owner = target.site("qualification-owner")
                check(owner["holder"] == report.id and owner["lease"] == site["lease"]
                      and owner["purpose"] == purpose, "allocation-changed")
                request = {k: row[k] for k in ("kind", "path", "variant", "attempt", "control")}
                if row["path"] == "publish":
                    # Use the authentic management API and pinned pack. The
                    # site's independently observed routing must agree.
                    request["namespace"] = site["smoke"]["namespace"]
                    watch = target.site("qualification-watch", probe=request)
                    check(watch["holder"] == report.id and watch["attempt"] == row["attempt"],
                          "publication-capture")
                    receipt = Application(target).publish()
                    row["publication"] = receipt
                    row["expected"]["revision"] = receipt["revision"]
                    row["expected"]["version"] = receipt["publication"]
                    report.save()
                raw = target.site("qualify", observe=lambda raw: incident(report, key, row, raw),
                                  probe=request, receiver=site["receiver"],
                                  build=release.evidence, policy=identity["policies"])
                check(raw["holder"] == report.id and raw["attempt"] == row["attempt"]
                      and matches(raw["identity"], identity) and matches(raw["inventory"], group["inventory"])
                      and raw["lease"] == site["lease"], "observation-context")
                row["controller"] = valid(raw["controller"], "available|unavailable")
                check(row["controller"] == (row["variant"] if row["kind"] == "first"
                                            else "available"), "controller")
                check(raw["coverage"] in ("simulated", "installed"), "coverage")
                evaluate(row, raw["facts"], target, identity)
                if raw["coverage"] == "simulated":
                    row.update(status="simulated", reason="simulation")
                    step.update(status="unmet")
                else:
                    pending.append(key)
                    row.update(reason="pending-health-and-release")
                    step.update(status="pass")
            except Missing:
                row.update(status="inconclusive", reason="incomplete-control-or-observation")
                step.update(status="unmet")
            except (Exception, KeyboardInterrupt):
                if "incident" not in report.data:
                    row.update(status="fail", reason="observation-or-context")
                step.update(status="fail")
                raise
            finally:
                report.save()
        after = target.health()
        if len(keys) == 1 and report.data["checks"][keys[0]]["kind"] in DISRUPTIVE:
            group["restored"] = after
            if pending:
                observed = report.data["checks"][pending[0]]["observed"]
                engine = after["workloads"]["engine"]
                if "podAfter" in observed:
                    check(observed["podAfter"] == digest(engine["pod"].encode()), "replacement-drift")
                if "nodeAfter" in observed:
                    check(observed["nodeAfter"] == engine["node"], "placement-drift")
            for name in ("engine", "backend"):
                check(all(after["workloads"][name][k] == identity["workloads"][name][k]
                          for k in ("imageID", "deployment")), "workload-drift")
            identity = {**identity, "workloads": after["workloads"]}
        check(after == identity, "health-drift")
    except (Exception, KeyboardInterrupt):
        group["error"] = "incomplete-allocation"
        raise
    finally:
        if target.owned:
            try:
                target.site("release")
                group["cleanup"] = "released"
            except (Exception, KeyboardInterrupt):
                group["cleanup"] = "failed"
                raise
            finally:
                if group.get("error") or group["cleanup"] == "failed":
                    for step in group["steps"]:
                        if step["status"] == "pass":
                            report.data["checks"][step["scenario"]].update(
                                status="inconclusive", reason="incomplete-allocation")
                report.save()
    for key in pending:
        verified(report, key)
    report.save()


def integrate(report, cfg, release):
    from .installer_checks import installer
    slots = {}
    for key, row in report.data["checks"].items():
        if row["kind"] == "installer":
            continue
        slot = key if row["kind"] in DISRUPTIVE else row["topology"] + (
            ".local" if row["path"] in ("loopback-callback", "local-hostname") else ".healthy")
        slots.setdefault(slot, []).append(key)
    sites = cfg.get("allocations", {})
    check(set(sites) <= slots.keys(), "allocation-set")
    installers = cfg.get("installers", {})
    check(set(installers) <= {key for key, row in report.data["checks"].items()
                              if row["kind"] == "installer"}, "installer-set")
    targets = list(sites.values())
    for spec in installers.values():
        if "site" in spec:
            targets.append(spec["site"])
            if "replacement" in spec["site"]:
                targets.append(spec["site"]["replacement"])
    check(len({s["cluster"] for s in targets}) == len({s["lease"] for s in targets})
          == len(targets), "allocation-set")
    for slot, keys in slots.items():
        operate(report, cfg, release, slot, keys)
    for key, row in report.data["checks"].items():
        if row["kind"] == "installer":
            installer(report, cfg, release, key)
