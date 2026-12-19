"""Local-only authenticated checks and deterministic guarded executor."""
import base64
import json
import os
import subprocess
from io import BytesIO
from pathlib import Path
from secrets import token_hex
from urllib.parse import urlencode
from zipfile import ZipFile, ZipInfo

from .docker import Error, check
from .release import digest
from .scenarios import poll

CASES = ("network", "membership", "publication", "recovery")
GROUPS = {"applications": ("membership", "publication"), "isolation": ("network", "recovery")}
UNKNOWN = "Unknown executor 'suite-host:unknown'"


def membership(app):
    email = "nonowner@example.test"
    path = app.path+"/members"
    app.call("grant", path, dict(email=email, role="Manager"), method="PUT", codes=(204,))
    check(app.call("access", app.path+"/status", role="nonowner")["applicationId"] == app.app, "access")
    app.call("revoke", path+"?"+urlencode(dict(email=email)), method="DELETE", codes=(204,))
    app.call("revoked", app.path+"/status", role="nonowner", codes=(404,))


def archive(files):
    buf = BytesIO()
    with ZipFile(buf, "w") as out:
        for name, content in files.items():
            out.writestr(ZipInfo(name), content)
    return buf.getvalue()


def pack(app, release):
    executor = "unknown" if release == "invalid" else "echo-release"
    return archive({
        app+"/SKILL.md": f"---\nname: {app}\ndescription: Suite echo\n---\nEcho.\n",
        app+"/loomspan/execution.yaml": "loomspan: {}\n",
        app+"/loomspan/skills/echo.yaml": f"""name: echo
description: Echo the publication label and input
executor: suite-host:{executor}
input_schema:
  type: object
  required: [text]
  properties:
    text: {{type: string}}
config: {{release: {release}}}
"""})


def verify(app, release, confirmed, failed=None):
    text = token_hex(12)
    app.invoke("echo", dict(text=text), release+"/"+text)
    app.step["operations"][-1].update(matched=release)
    app.current(confirmed, failed)


def publication(app, fixture=None):
    history = app.step["publications"] = []
    for label in ("A", "B", "invalid"):
        diagnostic = UNKNOWN if label == "invalid" else None
        revision = app.stage(lambda name: pack(name, label), diagnostic)
        receipt = app.publish(revision, diagnostic)
        entry = {k: app.step[k] for k in ("revision", "request", "version")}
        check(all(old[k] != entry[k] for old in history for k in entry), "duplicate")
        history.append(dict(entry, label=label, outcome=receipt["status"]))
        if not diagnostic:
            confirmed = receipt
            verify(app, label, confirmed)
    app.current(confirmed, receipt)
    verify(app, "B", confirmed, receipt)
    if fixture:
        app.operation = "replacement"
        app.step["replacement"] = fixture.replace()
        for _ in poll(120):
            status = app.call("restore", app.path+"/status")
            check(status["applicationId"] == app.app and status["latestOperation"] == receipt, "restore")
            if status["servingStatus"] == "serving":
                break
            check(status["servingStatus"] == "temporarily_unavailable", "restore")
        app.current(confirmed, receipt)
        verify(app, "B", confirmed, receipt)
        fixture.health()


WRAPPER = """#!/bin/sh
set -eu
[ "$1" = -jar ] && [ "$2" = /app/execution-engine.jar ] || exit 78
shift 2
exec /opt/java/openjdk/bin/java -Dloader.path=/suite/fixture.jar -cp /app/execution-engine.jar org.springframework.boot.loader.launch.PropertiesLauncher "$@"
"""


def compile_fixture(work, framework=None):
    source = Path(__file__).resolve()
    target = source.parents[2]/"loomspan-cloud/execution-engine/target"
    try:
        pin = json.loads((target/"pinned-framework.json").read_bytes())
        if framework:
            check(pin["frameworkCommit"] == framework, "framework-pin")
        wrapper, = target.glob("loomspan-cloud-execution-engine-*.jar")
        data = wrapper.read_bytes()
        check(digest(data) == pin["wrapperSha256"], "wrapper-pin")
        with ZipFile(BytesIO(data)) as jar:
            libs = [n for n in jar.namelist() if n.startswith("BOOT-INF/lib/") and n.endswith(".jar")]
            starter, = [n for n in libs if n.startswith("BOOT-INF/lib/loomspan-spring-boot-starter-")]
            check(digest(jar.read(starter)) == pin["starterSha256"], "starter-pin")
            for i, name in enumerate(libs):
                (work/f"{i}.jar").write_bytes(jar.read(name))
        classes = work/"classes"
        subprocess.run(["javac", "--release", "21", "-proc:none", "-cp", str(work/"*"),
                        "-d", classes, source.parent/"fixtures/RegressionConfiguration.java"],
                       cwd=work, env=dict(PATH=os.environ["PATH"]), capture_output=True, check=True, timeout=60)
        # Spring locates the package directory before scanning class entries.
        entries = {str(p.relative_to(classes))+"/": b"" for p in sorted(classes.rglob("*")) if p.is_dir()}
        entries.update({str(p.relative_to(classes)): p.read_bytes() for p in sorted(classes.rglob("*.class"))})
        check("ai/loomspan/cloud/engine/fixture/RegressionConfiguration.class" in entries, "executor-class")
        return archive(entries)
    except Exception:
        raise Error("executor-build") from None


def install(lab, spec):
    work = lab.work/"executor"
    work.mkdir(mode=0o700)
    jar = compile_fixture(work, lab.release.evidence.get("framework"))
    config = dict(apiVersion="v1", kind="ConfigMap", immutable=True,
                  metadata=dict(name="suite-executor", namespace="loomspan-engine"),
                  data=dict(java=WRAPPER), binaryData={"fixture.jar": base64.b64encode(jar).decode()})
    lab.kube("create", "-f", "-", data=json.dumps(config).encode())
    spec["volumes"].append(dict(name="executor", configMap=dict(name="suite-executor", defaultMode=0o555)))
    container, = spec["containers"]
    container["volumeMounts"].append(dict(name="executor", mountPath="/suite", readOnly=True))
    container["env"].append(dict(name="PATH", value="/suite:/usr/local/bin:/usr/bin:/bin"))
    return dict(launch="guard-properties-launcher", fixture=digest(jar), wrapper=digest(WRAPPER.encode()))
