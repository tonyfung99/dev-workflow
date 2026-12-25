#!/usr/bin/env python3
"""Configure per-host routes and dispatch one external dev-workflow task."""

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


HOSTS = ("codex", "claude", "agy", "other")
EXTERNAL_CLIS = ("codex", "claude", "agy")
WORKERS = ("current", "native", *EXTERNAL_CLIS)
ACP_ROUTE = re.compile(r"acpx:[a-zA-Z0-9][a-zA-Z0-9_-]*")
ACP_REVIEW_SANDBOX = "DEV_WORKFLOW_ACPX_REVIEW_SANDBOX"
WRITE_STAGES = ("test-author", "implementation")
STAGES = ("plan-review", *WRITE_STAGES, "task-review", "branch-review")
# Beside the host profiles: {"models": {"agy": "<name from `agy models`>"}}, for every host in the repo.
MODELS = "models"


def git_path(flag):
    result = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", flag],
        check=True,
        capture_output=True,
        text=True,
    )
    return Path(result.stdout.strip())


def valid_route(stage, agent):
    return isinstance(agent, str) and (
        agent in WORKERS or ACP_ROUTE.fullmatch(agent) is not None
        or (agent == "off" and stage not in WRITE_STAGES)
    )


def model_name(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("model name is blank")
    return value


def route_argument(parser, option, valid, metavar, **kwargs):
    def parse(agent):
        if not valid(agent):
            raise argparse.ArgumentTypeError(f"invalid worker: {agent!r}")
        return agent

    parser.add_argument(option, type=parse, metavar=metavar, **kwargs)


def read_profiles(path):
    try:
        profiles = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(profiles, dict):
        raise ValueError(f"Expected profiles keyed by host in {path}")
    models = profiles.get(MODELS, {})
    if not isinstance(models, dict) or any(
        agent != "agy" or not isinstance(model, str) or not model for agent, model in models.items()
    ):
        raise ValueError(f"Invalid models in {path}")
    for host, profile in profiles.items():
        if host == MODELS:
            continue
        if host not in HOSTS or not isinstance(profile, dict):
            raise ValueError(f"Invalid host profile {host!r} in {path}")
        for stage, agent in profile.items():
            if stage not in STAGES or not valid_route(stage, agent):
                raise ValueError(f"Invalid route for {host}.{stage} in {path}")
    return profiles


def save_profile(path, args):
    lock = path.with_suffix(".lock")
    stream = lock.open("x", encoding="utf-8")
    try:
        with stream:
            profiles = read_profiles(path)
            routes = {stage: vars(args)[stage] for stage in STAGES if vars(args)[stage] is not None}
            # A model alone leaves the host without a profile, so its defaults still apply.
            model = getattr(args, "agy_model", None)
            if routes or not model:
                profiles.setdefault(args.host, {}).update(routes)
            if model:
                profiles.setdefault(MODELS, {})["agy"] = model
            json.dump(profiles, stream, indent=2)
            stream.write("\n")
        lock.replace(path)
    except Exception:
        lock.unlink(missing_ok=True)
        raise


def cli_command(agent, writable, model=None):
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

    if agent == "agy":
        deny = ["mcp(*)", "read_url(*)", "execute_url(*)", "download_url(*)"]
        settings = {
            "disableSlashCommands": True,
            "allowNonWorkspaceAccess": False,
            "toolPermission": "proceed-in-sandbox" if writable else "request-review",
            "permissions": {
                "deny": deny if writable else ["write_file(*)", "command(*)", *deny],
            },
        }
        command = [
            binary, "--input-format", "text", "--output-format", "text",
            "--disable-slash-commands", "--print-timeout", "870s",
        ]
        if model:
            command.extend(["--model", model])
        if writable:
            settings["enableTerminalSandbox"] = True
            command.extend(["--mode", "accept-edits", "--sandbox"])
        return [*command, "--settings", json.dumps(settings, separators=(",", ":"))]

    permission_mode = "acceptEdits" if writable else "plan"
    tools = "Read,Glob,Grep,Edit,Write" if writable else "Read,Glob,Grep"
    return [
        binary, "-p", "--output-format", "text", "--permission-mode",
        permission_mode, "--tools", tools, "--disallowedTools", "mcp__*",
    ]


def acpx_review_sandbox():
    launcher = Path(os.environ.get(ACP_REVIEW_SANDBOX, ""))
    if not launcher.is_absolute() or not launcher.is_file() or not os.access(launcher, os.X_OK):
        return None
    return launcher


def git_output(worktree, *args):
    return subprocess.run(
        ["git", *args],
        cwd=worktree,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def require_clean_tracked(worktree):
    status = git_output(worktree, "status", "--porcelain=v1", "--untracked-files=no")
    if status:
        raise ValueError(
            "Branch review marker requires a clean tracked worktree. "
            "Commit the intended changes and retry."
        )


def write_review_marker(common_dir, reviewer, base, head, merge_base, body):
    reviews_dir = common_dir / "codex-reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    header = (
        f"<!-- dev-workflow branch review: reviewer={reviewer} base={base} "
        f"head={head} merge_base={merge_base} date={now} -->\n"
    )
    target = reviews_dir / f"{head}.md"
    fd, tmp_name = tempfile.mkstemp(prefix=".branch-review.", dir=reviews_dir)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(header)
            stream.write(body)
            if not body.endswith("\n"):
                stream.write("\n")
        tmp_path.replace(target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def run_acpx(agent, writable, worktree, prompt, capture_stdout=False):
    binary = shutil.which("acpx")
    if binary is None:
        raise ValueError("acpx CLI is not installed or is missing from PATH")
    if os.path.lexists(worktree / ".acpxrc.json"):
        raise ValueError("Use trusted user acpx config. The worktree contains .acpxrc.json.")

    prefix = []
    permissions = ["--approve-all"]
    if not writable:
        sandbox = acpx_review_sandbox()
        if sandbox is None:
            raise ValueError(
                f"acpx review needs an executable read-only launcher in {ACP_REVIEW_SANDBOX}"
            )
        prefix = [str(sandbox)]
        permissions = ["--approve-reads", "--no-terminal"]

    # Override inherited ACP permissions and MCP servers. The launcher, when
    # required, protects the checkout from tools implemented inside the agent.
    with tempfile.TemporaryDirectory(prefix="dev-workflow-acpx-") as scratch:
        mcp_config = Path(scratch) / "mcp.json"
        mcp_config.write_text('{"mcpServers":[]}', encoding="utf-8")
        command = [
            *prefix, binary, "--cwd", str(worktree), "--format", "text",
            "--timeout", "870", "--non-interactive-permissions", "fail",
            "--permission-policy", "{}", "--mcp-config", str(mcp_config),
            *permissions, agent, "exec", "--file", "-",
        ]
        return subprocess.run(
            command,
            cwd=worktree,
            input=prompt,
            text=True,
            stdout=subprocess.PIPE if capture_stdout else None,
            timeout=900,
        )


def run_stage(args, agent):
    acpx = ACP_ROUTE.fullmatch(agent)
    if agent not in EXTERNAL_CLIS and not acpx:
        raise ValueError(f"{args.stage} is set to {agent}; handle it in the controller")
    has_base = args.base is not None
    if has_base:
        if args.stage != "branch-review":
            raise ValueError("--base is only valid for branch-review")
        if not args.base.strip():
            raise ValueError("--base must be a non-empty branch or commit")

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
    worktree = git_path("--show-toplevel")
    head = merge_base = None
    if has_base:
        require_clean_tracked(worktree)
        head = git_output(worktree, "rev-parse", "--verify", "HEAD^{commit}")
        base_commit = git_output(
            worktree, "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}"
        )
        merge_base = git_output(worktree, "merge-base", head, base_commit)

    capture = has_base
    if acpx:
        result = run_acpx(
            agent.removeprefix("acpx:"), writable, worktree, prompt, capture_stdout=capture
        )
    else:
        result = subprocess.run(
            cli_command(agent, writable, args.models.get(agent)),
            cwd=worktree,
            input=prompt,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            timeout=900,
        )

    if capture:
        output = result.stdout or ""
        if output:
            sys.stdout.write(output)
        if result.returncode != 0:
            return result.returncode
        if not output.strip():
            raise ValueError("Branch review returned no findings report. Retry the review.")
        require_clean_tracked(worktree)
        if git_output(worktree, "rev-parse", "HEAD") != head:
            raise ValueError("HEAD changed during the branch review. Review the current commit.")
        write_review_marker(
            git_path("--git-common-dir"), agent, args.base, head, merge_base, output
        )
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "setup", "run"):
        command = commands.add_parser(name)
        command.add_argument("--host", choices=HOSTS, required=True)
    for stage in STAGES:
        route_argument(
            commands.choices["setup"], f"--{stage}",
            lambda agent, stage=stage: valid_route(stage, agent),
            "WORKER", dest=stage,
        )
    commands.choices["setup"].add_argument(
        "--agy-model", type=model_name, metavar="MODEL", help="Model agy uses in this repo, for every host (see `agy models`)",
    )
    run = commands.choices["run"]
    route_argument(
        run, "--agent", lambda agent: agent in EXTERNAL_CLIS or ACP_ROUTE.fullmatch(agent),
        "WORKER", help="Override with codex, claude, agy, or acpx:NAME for this invocation",
    )
    run.add_argument(
        "--base",
        help="Target branch or commit for branch-review; publishes the PR hook review marker",
    )
    run.add_argument("stage", choices=STAGES)
    run.add_argument("brief", type=Path)
    args = parser.parse_args()

    try:
        path = git_path("--git-common-dir") / "dev-workflow-agents.json"
        if args.command == "run" and args.agent:
            args.models = read_profiles(path).get(MODELS, {})
            return run_stage(args, args.agent)
        if args.command == "setup":
            save_profile(path, args)
        profiles = read_profiles(path)
        args.models = profiles.get(MODELS, {})
        saved = profiles.get(args.host, {})
        routes = {stage: saved.get(stage, "current") for stage in STAGES}
        if args.command == "run":
            return run_stage(args, routes[args.stage])
        print(json.dumps({
            "host": args.host,
            "configured": args.host in profiles,
            "config": str(path),
            "routes": routes,
            "models": args.models,
            "cli_on_path": {agent: shutil.which(agent) is not None
                            for agent in (*EXTERNAL_CLIS, "acpx")},
            "acpx_review_launcher_configured": acpx_review_sandbox() is not None,
        }, indent=2))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"dev-workflow: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
