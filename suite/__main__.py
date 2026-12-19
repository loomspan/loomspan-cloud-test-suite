import argparse
import json
import signal
import sys

from . import fixtures
from .environment import Environment, locked
from .report import Report, reason
from .regressions import CASES, GROUPS
from .runner import CLOUD, SCENARIOS, run, run_cloud, select


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally quotes rejected arguments verbatim.
        super().error("invalid arguments, see --help")


class SelectOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error("duplicate selection")
        setattr(namespace, self.dest, values if self.nargs != 0 else True)


def main(argv=None):
    parser = Parser(prog="python3 -m suite", description="Manage local disposable K3s fixtures.")
    commands = parser.add_subparsers(dest="operation", required=True)
    guest = commands.add_parser("guest").add_subparsers(dest="action", required=True)
    for action in ("create", "prepare", "install", "run", "reset", "inspect", "destroy"):
        command = guest.add_parser(action, allow_abbrev=False)
        command.add_argument("name")
        if action not in ("inspect", "destroy"):
            command.add_argument("--config", required=True, action=SelectOnce)
        if action == "run":
            choice = command.add_mutually_exclusive_group(required=True)
            choice.add_argument("--scenario", choices=GROUPS["applications"], action=SelectOnce)
            choice.add_argument("--group", choices=["applications"], action=SelectOnce)
    for action in ("provision", "attach", "inspect", "install", "reset", "destroy"):
        command = commands.add_parser(action)
        command.add_argument("name")
        if action == "provision":
            command.add_argument("--nodes", type=int, default=1)
        if action == "attach":
            for key in ("server", "cluster", "marker"):
                command.add_argument("--" + key, required=True)
    command = commands.add_parser("cloud")
    command.add_argument("case", choices=CLOUD)
    command.add_argument("--config", required=True)
    choice = command.add_mutually_exclusive_group()
    choice.add_argument("--scenario", choices=CASES, action=SelectOnce)
    choice.add_argument("--group", choices=GROUPS, action=SelectOnce)
    choice.add_argument("--all", action=SelectOnce, nargs=0)
    command = commands.add_parser("run")
    command.add_argument("--name", help="reuse an existing environment")
    command.add_argument("--retain-on-failure", action="store_true")
    choice = command.add_mutually_exclusive_group(required=True)
    choice.add_argument("--scenario", choices=SCENARIOS)
    choice.add_argument("--group", choices=sorted({s.group for s in SCENARIOS.values()}))
    choice.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)
    if args.operation == "cloud":
        selection = (args.scenario,) if args.scenario else GROUPS.get(args.group, CASES if args.all else ())
        if bool(selection) != (args.case == "regressions"):
            parser.error("invalid selection")
    try:
        if args.operation == "guest":
            from .reusable import dispatch
            selected = ()
            if args.action == "run":
                selected = (args.scenario,) if args.scenario else GROUPS[args.group]
            return dispatch(args.action, args.name, getattr(args, "config", None), selected)
        with locked():
            if args.operation == "cloud":
                report = Report()
                print(report.path, flush=True)
                if selection:
                    return run_cloud(report, args.case, args.config, selection)
                return run_cloud(report, args.case, args.config)
            if args.operation == "run":
                chosen = select(args.scenario, args.group)
                report = Report()
                print(report.path, flush=True)
                try:
                    return run(report, chosen, args.name, args.retain_on_failure)
                except (Exception, KeyboardInterrupt) as exc:
                    report.data["error"] = reason(exc)
                    report.finish()
                    raise
            env = Environment(args.name)
            if args.operation == "provision":
                env.provision(args.nodes)
            elif args.operation == "attach":
                env.attach(args.server, args.cluster, args.marker)
            elif args.operation == "inspect":
                print(json.dumps(env.verify(), indent=2))
            elif args.operation == "install":
                fixtures.install(env)
            elif args.operation == "reset":
                fixtures.reset(env)
            else:
                env.destroy()
            return 0
    except (Exception, KeyboardInterrupt) as exc:
        print(reason(exc), file=sys.stderr)
        return 1


def interrupt(*_):
    raise KeyboardInterrupt()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupt)
    sys.exit(main())
