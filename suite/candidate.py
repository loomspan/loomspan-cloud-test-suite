"""Build Cloud from a private snapshot, using Cloud's own pre-publication gates."""
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from .docker import ID, Error, check, valid
from .environment import root, save
from .release import Release, require

ARCHES = ("amd64", "arm64")
TOOL = ["go", "-C", "platform", "run", "./internal/buildtool"]


def command(args, cwd, env=None, reason="candidate-command"):
    try:
        output = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=3600)
    except subprocess.TimeoutExpired:
        raise Error("candidate-timeout") from None
    if output.returncode and reason == "build-cloud":
        raw = output.stdout + output.stderr
        for marker, code in [
            (b"--- FAIL: TestHostedFrameworkFetch", "framework-fetch-test"),
            (b"FAIL\tgithub.com/loomspan/loomspan-cloud/platform/internal/buildtool", "buildtool-tests"),
            (b"FAIL\tgithub.com/loomspan/loomspan-cloud/platform/deploy/k3s", "installer-tests"),
            (b"test Go module", "go-tests"),
            (b"loomspan-console build:", "frontend-build"),
            (b"BUILD FAILURE", "engine-build"),
        ]:
            if marker in raw:
                raise Error(code)
    check(output.returncode == 0, reason)
    return output.stdout


def snapshot(source, dest):
    """Copy tracked and non-ignored build inputs, including local changes."""
    def git(*args):
        return command(["git", *args], source, reason="checkout")

    check(source.is_absolute() and not git("rev-parse", "--show-prefix").strip(), "checkout")
    commit = valid(git("rev-parse", "HEAD").decode().strip(), "[a-f0-9]{40}")
    # Cloud's Framework acquisition tests run git archive HEAD in the snapshot.
    # A no-checkout local clone keeps Git metadata independent of the source.
    command(["git", "clone", "--local", "--no-hardlinks", "--no-checkout",
             "--quiet", str(source), str(dest)], dest, reason="snapshot-git")
    check(command(["git", "rev-parse", "HEAD"], dest).decode().strip() == commit,
          "checkout-changed")
    command(["git", "read-tree", "HEAD"], dest)
    inputs = hashlib.sha256()
    roots = ("platform", "execution-engine", "LICENSE", "docs", ".github", ".gitignore",
             ".gitattributes")
    files = git("ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", *roots)
    for name in sorted(set(files.split(b"\0")) - {b""}):
        src = source / os.fsdecode(name)
        check(not src.is_symlink() and source.resolve() in src.resolve().parents, "snapshot-path")
        if not src.exists():
            continue
        check(src.is_file(), "snapshot-input")
        dst = dest / os.fsdecode(name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)
        inputs.update(name + b"\0" + str(dst.stat().st_mode & 0o777).encode()
                      + b"\0" + hashlib.sha256(dst.read_bytes()).digest())
    dirty = git("status", "--porcelain", "--", *roots)
    return dict(commit=commit, modified=bool(dirty), inputs=inputs.hexdigest())


def file_digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def package(work, output, version, run, env, progress):
    """Use a disposable local registry with isolated Docker client state."""
    builder = "ls-builder-" + run
    registry = "ls-registry-" + run
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    addr = "127.0.0.1:" + port
    config = work / "buildkit.toml"
    config.write_text('[registry."' + addr + '"]\n  http = true\n')

    def docker(*args):
        return command(["docker", *args], work, env, "candidate-docker").decode().strip()

    with ExitStack() as cleanup:
        cid = valid(docker("run", "-d", "--name", registry, "--label", "loomspan.suite="+run,
                           "-p", addr+":"+port, "-e", "REGISTRY_HTTP_ADDR=0.0.0.0:"+port,
                           "registry:3"), ID)
        cleanup.callback(docker, "rm", "-fv", cid)
        docker("buildx", "create", "--name", builder, "--driver", "docker-container",
               "--driver-opt", "network=container:"+registry, "--buildkitd-config", str(config))
        cleanup.callback(docker, "buildx", "rm", builder)
        docker("buildx", "inspect", "--bootstrap", builder)
        progress("workload-images")
        command(TOOL + ["workload-images", "--builder", builder, "--registry", addr,
                        "--output", output / "images", "--expected-version", version],
                work, env, "workload-images")
        receipt = json.loads((output / "images/workload-images.json").read_bytes())
        for role in ("backend", "engine"):
            entry = receipt[role]
            # Cloud drops the temporary arm64 reference. Release only the remaining
            # per-build local pull, never a shared tag or an image ID.
            ref = valid(entry["reference"], re.escape(addr) +
                        r"/candidate-[a-z0-9]+/loomspan-[a-z-]+@sha256:" + ID)
            check(ref.endswith("@" + entry["indexDigest"]), "candidate-reference")
            cleanup.callback(docker, "image", "rm", ref)
        progress("engine-image")
        command(["bash", "execution-engine/verify-image.sh", receipt["engine"]["reference"],
                 receipt["frameworkVersion"]], work, env, "engine-image")
    progress("installer-bundles")
    command(TOOL + ["installer-bundles", "--workload-receipt",
                    output / "images/workload-images.json", "--output", output / "bundles",
                    "--expected-version", version], work, env, "installer-bundles")


def candidate_dir(run):
    return root() / "candidates" / valid(run, "[0-9a-f]{32}")


def build(config, run, report):
    check(config.get("source") == "checkout" and set(config) <= {"source", "checkout", "framework"},
          "source-selection")
    source = Path(require(config.get("checkout"), "checkout"))
    output = candidate_dir(run)
    output.mkdir(parents=True, mode=0o700)

    def progress(phase):
        report.data["buildPhase"] = phase
        report.save()

    with TemporaryDirectory() as temporary:
        work = Path(temporary)
        progress("snapshot")
        provenance = snapshot(source, work)
        report.data["checkout"] = provenance
        env = {k: v for k, v in os.environ.items()
               if k in ("HOME", "PATH", "JAVA_HOME", "LANG", "GOPATH", "GOTOOLCHAIN")}
        env.update(DOCKER_HOST="unix:///var/run/docker.sock", DOCKER_CONFIG=str(work / ".docker"),
                   GIT_TERMINAL_PROMPT="0", KUBECONFIG=os.devnull)
        (work / ".docker").mkdir(mode=0o700)
        version = valid(command(TOOL + ["cloud-version"], work, env).decode().strip(),
                        r"v?\d+\.\d+\.\d+[-.a-zA-Z0-9+]*")
        provenance["version"] = version
        progress("build-cloud")
        args = ["bash", "platform/scripts/build-cloud.sh"]
        if "framework" in config:
            check(Path(config["framework"]).is_absolute(), "framework")
            args.extend(["--framework-source", config["framework"]])
        command(args, work, env, "build-cloud")
        progress("registry")
        package(work, output, version, run, env, progress)
        progress("verify")
        pins = {}
        for arch in ARCHES:
            path = output / "bundles" / f"loomspan-installer-{version}-linux-{arch}.tar.gz"
            pins[arch] = dict(archive=str(path), sha256=file_digest(path))
        metadata = dict(version=version, bundles=pins, checkout=provenance,
                        receipt=file_digest(output / "images/workload-images.json"))
        save(output / "candidate.json", metadata)
        report.data["candidateSha256"] = file_digest(output / "candidate.json")
        return load(run, work, report.data["candidateSha256"]).evidence


def load(run, directory, expected):
    output = candidate_dir(run)
    path = output / "candidate.json"
    check(file_digest(path) == expected, "candidate-changed")
    metadata = json.loads(path.read_bytes())
    release = Release(metadata, directory)
    receipt = output / "images/workload-images.json"
    check(file_digest(receipt) == metadata["receipt"], "receipt-changed")
    data = json.loads(receipt.read_bytes())
    check(data["cloudVersion"] == metadata["version"], "candidate-version")
    images = {}
    release.archives = {}
    for role in ("backend", "engine"):
        entry = data[role]
        check(entry["indexDigest"] == release.images[role].split("@")[1], "candidate-index")
        archive = output / "images" / valid(entry["archive"], r"loomspan-[a-z-]+\.oci\.tar")
        check(file_digest(archive) == entry["archiveSha256"], "candidate-archive")
        release.archives[role] = str(archive)
        images[role] = dict(archive=entry["archiveSha256"], platforms={
            arch: {key: valid(entry["platforms"]["linux/"+arch][key], "sha256:"+ID)
                   for key in ("manifestDigest", "configDigest")} for arch in ARCHES})
    release.evidence.update(source="checkout", candidate=run, checkout=metadata["checkout"],
                            framework=valid(data["frameworkCommit"], "[a-f0-9]{40}"),
                            receipt=metadata["receipt"], oci=images)
    return release


def select(config, directory):
    mode = require(config.get("source"), "source")
    check("checkout" not in config and "framework" not in config, "build-first")
    if mode == "published":
        check("candidate" not in config, "source-selection")
        release = Release(config, directory)
        release.evidence["source"] = mode
        return release
    check(mode == "checkout" and "bundles" not in config and "version" not in config,
          "source-selection")
    run = valid(require(config.get("candidate"), "candidate"), "[a-f0-9]{32}")
    report = json.loads((root() / "reports" / (run+".json")).read_bytes())
    check(report["run"] == run and report["status"] == "pass" and
          report["environments"][0]["name"] == "build", "candidate-unverified")
    return load(run, directory, report["candidateSha256"])
