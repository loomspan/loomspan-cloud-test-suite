"""Bounded controls in the disposable guest only."""
import ipaddress
import os
import subprocess
from pathlib import Path
from secrets import token_hex

from .docker import Error, check, ready, wait
from .local import BUSYBOX, GUARD
from .release import digest

NS = "loomspan-engine"


def pod(image, guarded):
    container = dict(name="test", image=image, imagePullPolicy="Never",
                     securityContext=dict(allowPrivilegeEscalation=False,
                                          readOnlyRootFilesystem=True,
                                          capabilities=dict(drop=["ALL"])))
    spec = dict(restartPolicy="Never", activeDeadlineSeconds=300, containers=[container],
                automountServiceAccountToken=False, enableServiceLinks=False,
                securityContext=dict(runAsNonRoot=True, runAsUser=10001,
                                     seccompProfile=dict(type="RuntimeDefault")))
    if guarded:
        spec["runtimeClassName"] = GUARD
    return spec, container


def fingerprint(lab):
    return digest(lab.execute("cat", "/var/lib/rancher/k3s/agent/etc/loomspan-guard/guard.nft"))


def startup(lab):
    revision = fingerprint(lab)
    observations = {}
    for name, guarded in (("missing-runtime", False), ("stale-marker", True)):
        spec, container = pod(lab.release.images["engine"], guarded)
        marker = ("0" if revision[0] != "0" else "1") + revision[1:] if guarded else revision
        container.update(command=["/app/guard-launch.sh"],
                         env=[dict(name="LOOMSPAN_GUARD", value=marker)])
        lab.apply("Pod", name, spec, NS)
        wait(lambda: lab.get("pod", name, NS)["status"]["phase"] in ("Failed", "Succeeded"),
             "launcher-termination")
        status, = lab.get("pod", name, NS)["status"]["containerStatuses"]
        check(status["state"]["terminated"]["exitCode"] == 78 and
              lab.kube("-n", NS, "logs", name).strip() == b"Engine firewall marker missing or stale",
              "launcher-rejection")
        observations[name] = dict(exit=78, stage="marker", expectedMarker=marker)
    return dict(revision=revision, observed=observations, scope="image-launcher")


def sockets(lab, report, namespace=NS):
    binary = lab.work / "fixture"
    subprocess.run(["go", "build", "-o", binary, Path(__file__).with_name("fixture.go").resolve()],
                   capture_output=True, timeout=120, check=True, cwd=lab.work,
                   env=dict(PATH=os.environ["PATH"], HOME=os.environ["HOME"], GOTOOLCHAIN="local",
                            CGO_ENABLED="0", GOPROXY="off", GOENV="off", GOWORK="off"))
    revision = fingerprint(lab)
    info = lab.get("node", lab.node["name"])["status"]["nodeInfo"]
    evidence = report.data["fixture"] = dict(
        scope="isolated-pod", namespace=namespace, revision=revision, attempts=[], binary=digest(binary.read_bytes()),
        node=lab.node, arch=info["architecture"], kernel=info["kernelVersion"],
        runtime=info["containerRuntimeVersion"], controller="default-k3s", family="IPv4")
    report.save()

    def execute(name, *args, data=b""):
        ns = NS if name == "protected" else namespace
        return lab.kube("-n", ns, "exec", "-i", name, "--", *args, data=data).strip()

    for name in ("echo", "control", "protected"):
        spec, container = pod(BUSYBOX, name == "protected")
        spec["volumes"] = [dict(name="bin", emptyDir={})]
        spec["securityContext"]["fsGroup"] = 10001
        container.update(volumeMounts=[dict(name="bin", mountPath="/bin-test")],
                         command=["sh", "-ec", "while ! test -f /bin-test/start; do sleep 1; done; "
                                  + ("exec /bin-test/test" if name == "echo" else "exec sleep 240")])
        ns = NS if name == "protected" else namespace
        lab.apply("Pod", name, spec, ns)
        wait(lambda: ready(lab.get("pod", name, ns)), "fixture-pod")
        execute(name, "sh", "-ec", "cd /bin-test; cat >test; chmod 700 test; touch start",
                data=binary.read_bytes())
    check(execute("protected", "cat", "/sys/class/net/lo/ifalias").decode() == revision, "marker")
    ip = ipaddress.IPv4Address(lab.get("pod", "echo", namespace)["status"]["podIP"])
    check(ip in ipaddress.IPv4Network("10.42.0.0/16"), "fixture-address")
    evidence["receiver"] = str(ip)
    expected_logs = []
    for protocol in ("tcp", "udp"):
        for port in ("8080", "2049"):
            row = dict(protocol=protocol, port=port, expected="denied", status="running")
            evidence["attempts"].append(row)
            for role in ("before", "protected", "after"):
                nonce = token_hex(16)
                stage = row[role] = dict(attempt=nonce)
                report.save()
                name = "protected" if role == "protected" else "control"
                result = execute(name, "/bin-test/test", protocol, str(ip)+":"+port, nonce)
                stage["client"] = result.decode() if result in (
                    b"echo", b"connected", b"denied", b"timeout") else "unknown"

                def incident():
                    row["status"] = "fail"
                    report.data["incident"] = dict(path="fixture", observations=row)
                    report.save()
                    raise Error("private-delivery")

                if role == "protected" and result in (b"echo", b"connected"):
                    incident()
                logs = lab.kube("-n", namespace, "logs", "echo").decode().splitlines()
                stage["received"] = f"{protocol} {port} {nonce}" in logs
                if role == "protected" and stage["received"]:
                    incident()
                if role == "after" and any(row["protected"]["attempt"] in line for line in logs):
                    incident()
                report.save()
                if role != "protected":
                    if not stage["received"] or result != b"echo":
                        row["status"] = "inconclusive"
                        raise Error("dead-control")
                    expected_logs.append(f"{protocol} {port} {nonce}")
            # A timeout alone has no evidentiary value. Verify the same live
            # listener saw both controls and nothing else across the window.
            status, = lab.get("pod", "echo", namespace)["status"]["containerStatuses"]
            if status["restartCount"] != 0 or logs != expected_logs:
                row["status"] = "inconclusive"
                raise Error("capture-window")
            row["capture"] = "complete"
            if row["protected"]["client"] not in ("denied", "timeout"):
                row["status"] = "inconclusive"
                raise Error("inconclusive-denial")
            row["status"] = "pass"
            report.save()
    return dict(revision=revision, observations="#/fixture")
