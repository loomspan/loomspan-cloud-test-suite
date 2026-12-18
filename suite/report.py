from datetime import datetime, timezone
from secrets import token_hex

from .docker import Error
from .environment import root, save


def now():
    return datetime.now(timezone.utc).isoformat()


def reason(exc):
    if isinstance(exc, KeyboardInterrupt):
        return "interrupted"
    return str(exc) if isinstance(exc, Error) else "unexpected-error"


class Report:
    def __init__(self):
        directory = root() / "reports"
        directory.mkdir(mode=0o700, exist_ok=True)
        self.id = token_hex(16)
        self.path = directory / (self.id + ".json")
        self.data = dict(run=self.id, started=now(), environments=[], status="running")
        self.save()

    def save(self):
        save(self.path, self.data)

    def finish(self):
        failed = "error" in self.data or any(
            group["cleanup"] in ("pending", "failed", "retained")
            or any(step["status"] in ("fail", "unmet", "running") or step.get("reset") == "failed"
                   for step in group["steps"])
            for group in self.data["environments"])
        self.data.update(status="fail" if failed else "pass", ended=now())
        self.save()
        return int(failed)
