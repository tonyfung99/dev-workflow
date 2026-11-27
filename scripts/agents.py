#!/usr/bin/env python3
"""Configure per-host routes and dispatch one external dev-workflow task."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


HOSTS = ("codex", "claude", "other")
WORKERS = ("current", "native", "codex", "claude")
WRITE_STAGES = ("test-author", "implementation")
STAGES = ("plan-review", *WRITE_STAGES, "task-review", "branch-review")


def git_path(flag):
    result = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", flag],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(result.stdout.strip())


def choices(stage):
    return WORKERS if stage in WRITE_STAGES else (*WORKERS, "off")


def read_profiles(path):
    try:
        profiles = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(profiles, dict):
        raise ValueError(f"Expected profiles keyed by host in {path}")
    for host, profile in profiles.items():
        if host not in HOSTS or not isinstance(profile, dict):
            raise ValueError(f"Invalid host profile {host!r} in {path}")
        for stage, agent in profile.items():
            if stage not in STAGES or agent not in choices(stage):
                raise ValueError(f"Invalid route for {host}.{stage} in {path}")
    return profiles


def save_profile(path, args):
    lock = path.with_suffix(".lock")
    stream = lock.open("x", encoding="utf-8")
    try:
        with stream:
            profiles = read_profiles(path)
            profile = profiles.setdefault(args.host, {})
            for stage in STAGES:
                agent = vars(args)[stage]
                if agent is not None:
                    profile[stage] = agent
            json.dump(profiles, stream, indent=2)
            stream.write("\n")
        lock.replace(path)
    except Exception:
        lock.unlink(missing_ok=True)
        raise


def cli_command(agent, writable):
    binary = shutil.which(agent)
    if binary is None:
        raise ValueError(f"{agent} CLI is not installed or is missing from PATH")

    if agent == "codex":
        command = [binary, "-a", "never", "exec"]
        if writable:
            return [*command, "--sandbox", "workspace-write", "-"]
        return [
            *command, "--sandbox", "read-only", "-c", "mcp_servers={}", "-c", "notify=[]",
            "--disable", "apps", "--disable", "plugins", "--disable", "hooks",
            "--ignore-rules", "-",
        ]

    permission_mode = "acceptEdits" if writable else "plan"
    tools = "Read,Glob,Grep,Edit,Write" if writable else "Read,Glob,Grep"
    return [
        binary, "-p", "--output-format", "text", "--permission-mode",
        permission_mode, "--tools", tools, "--disallowedTools", "mcp__*",
    ]


def run_stage(args, agent):
    if agent not in ("codex", "claude"):
        raise ValueError(f"{args.stage} is set to {agent}; handle it in the controller")

    writable = args.stage in WRITE_STAGES
    boundary = (
        "Edit only files authorized by the brief. Report changes and checks."
        if writable else
        "Review read-only. Report material findings and relevant evidence."
    )
    prompt = (
        f"Handle only this dev-workflow stage: {args.stage}. {boundary}\n"
        "Do not invoke dev-workflow, delegate, commit, push, or open a PR.\n"
        "Report any blocker to the controller.\n\n"
        + args.brief.read_text(encoding="utf-8")
    )
    print(f"dev-workflow: running {args.stage} with {agent}", file=sys.stderr)
    return subprocess.run(
        cli_command(agent, writable),
        cwd=git_path("--show-toplevel"),
        input=prompt,
        text=True,
        timeout=900,
    ).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "setup", "run"):
        command = commands.add_parser(name)
        command.add_argument("--host", choices=HOSTS, required=True)
    for stage in STAGES:
        commands.choices["setup"].add_argument(
            f"--{stage}", dest=stage, choices=choices(stage)
        )
    run = commands.choices["run"]
    run.add_argument("--agent", choices=("codex", "claude"),
                     help="Override the saved route for this invocation")
    run.add_argument("stage", choices=STAGES)
    run.add_argument("brief", type=Path)
    args = parser.parse_args()

    try:
        if args.command == "run" and args.agent:
            return run_stage(args, args.agent)
        path = git_path("--git-common-dir") / "dev-workflow-agents.json"
        if args.command == "setup":
            save_profile(path, args)
        profiles = read_profiles(path)
        saved = profiles.get(args.host, {})
        routes = {stage: saved.get(stage, "current") for stage in STAGES}
        if args.command == "run":
            return run_stage(args, routes[args.stage])
        print(json.dumps({
            "host": args.host,
            "configured": args.host in profiles,
            "config": str(path),
            "routes": routes,
            "cli_on_path": {agent: shutil.which(agent) is not None
                            for agent in ("codex", "claude")},
        }, indent=2))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"dev-workflow: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
