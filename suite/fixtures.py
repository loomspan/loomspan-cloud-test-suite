"""A versioned installation and run-scoped checks in the default namespace."""
from secrets import token_hex

from .docker import PAUSE, UID, check, kube, ready, valid, wait

MARKER = "loomspan-fixture"
VERSION = "1"


def get(env, kind, name):
    return kube(env.server, "get", kind, name, "--ignore-not-found", "-ojson")


def create(env, kind, name, labels, **fields):
    body = dict(apiVersion="v1", kind=kind, metadata=dict(name=name, labels=labels), **fields)
    result = kube(env.server, "create", "-f", "-", "-ojson", body=body)
    return valid(result["metadata"]["uid"], UID)


def verify_marker(env):
    obj = get(env, "ConfigMap", MARKER)
    check(obj and obj["metadata"]["uid"] == env.state["marker"]
          and obj["data"] == {"version": VERSION}
          and not obj["metadata"].get("deletionTimestamp"), "fixture-mismatch")


def install(env):
    env.verify()
    check(not env.state["external"] and "marker" not in env.state, "cannot-install")
    env.save("partial")
    env.state["marker"] = create(env, "ConfigMap", MARKER, {}, data={"version": VERSION})
    verify_marker(env)
    env.save("healthy")


def owned(obj, entry):
    meta = obj["metadata"]
    check(meta["name"] == entry["name"] and
          all(meta.get("labels", {}).get(k) == v for k, v in entry["labels"].items())
          and ("uid" not in entry or entry["uid"] == meta["uid"]), "object-mismatch")
    return valid(meta["uid"], UID)


def reset(env):
    env.verify(recovery=True)
    if not env.state["objects"]:
        return
    env.save("dirty")
    for entry in reversed(env.state["objects"]):
        kind, name = entry["kind"], entry["name"]
        obj = get(env, kind, name)
        if not obj:
            continue
        uid = owned(obj, entry)
        path = f"/api/v1/namespaces/default/{kind.lower()}s/{name}"
        kube(env.server, "delete", "--raw", path, "-f", "-",
             body=dict(apiVersion="v1", kind="DeleteOptions", gracePeriodSeconds=0,
                       preconditions=dict(uid=uid)))
        wait(lambda: not get(env, kind, name), "reset-incomplete")
    env.state["objects"].clear()
    env.save("healthy")


def exercise(env, scenario, run):
    env.verify()
    check("marker" in env.state, "fixture-required")
    labels = {"loomspan.run": run, "loomspan.scenario": scenario,
              "loomspan.owner": env.state["scope"]}

    def write(kind, **fields):
        entry = dict(name="ls-" + token_hex(16), kind=kind, labels=labels)
        env.state["objects"].append(entry)
        env.save("busy")
        entry["uid"] = create(env, kind, entry["name"], labels, **fields)
        env.save()
        return entry

    challenge = token_hex(24)
    entry = write("ConfigMap", data={"challenge": challenge})
    obj = get(env, entry["kind"], entry["name"])
    owned(obj, entry)
    check(obj["data"] == {"challenge": challenge}, "stale-data")
    if scenario == "disrupt":
        check(not env.state["external"], "not-owned")
        # Simulate loss of installation by deleting its verified marker.
        env.save("retired")
        kube(env.server, "delete", "--raw", "/api/v1/namespaces/default/configmaps/" + MARKER,
             "-f", "-", body=dict(apiVersion="v1", kind="DeleteOptions",
                                  preconditions=dict(uid=env.state["marker"])))
        check(not get(env, "ConfigMap", MARKER), "marker-remains")
        return []
    if scenario not in ("same", "cross"):
        return []

    placement = []
    wait(lambda: get(env, "ServiceAccount", "default"), "service-account")
    for index in ([0, 0] if scenario == "same" else [0, 0, 1]):
        name = env.state["nodes"][index]["name"]
        entry = write("Pod", spec=dict(nodeName=name, automountServiceAccountToken=False,
                                       terminationGracePeriodSeconds=0,
                                       containers=[dict(name="pause", image=PAUSE,
                                                        imagePullPolicy="Never")]))
        wait(lambda: ready(get(env, "Pod", entry["name"])), "pod-unready")
        pod = get(env, "Pod", entry["name"])
        uid = owned(pod, entry)
        check(ready(pod) and pod["spec"]["nodeName"] == name, "wrong-placement")
        placement.append(dict(uid=uid, node=name))
    check(len(set(p["uid"] for p in placement)) == len(placement), "duplicate-pod")
    env.state["placement"][scenario] = placement
    env.save()
    return placement
