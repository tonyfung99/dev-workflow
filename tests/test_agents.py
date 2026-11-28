import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "agents.py"
STUB = """#!/usr/bin/env python3
import json, os, sys
print(json.dumps({
    "agent": os.path.basename(sys.argv[0]),
    "args": sys.argv[1:],
    "prompt": sys.stdin.read(),
    "cwd": os.getcwd(),
}))
"""


class AgentRoutingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.brief = self.repo / "brief.md"
        self.brief.write_text("Inspect order total behaviour.", encoding="utf-8")
        binary_dir = self.repo / "bin"
        binary_dir.mkdir()
        self.env = {**os.environ, "PATH": str(binary_dir) + os.pathsep + os.environ["PATH"]}
        for agent in ("codex", "claude"):
            path = binary_dir / agent
            path.write_text(STUB, encoding="utf-8")
            path.chmod(0o755)

    def route(self, *args, check=True, cwd=None):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=cwd or self.repo,
            env=self.env,
            check=check,
            capture_output=True,
            text=True,
        )
        return json.loads(result.stdout) if check else result

    def test_setup_keeps_profiles_and_other_routes(self):
        initial = self.route("status", "--host", "codex")
        self.assertFalse(initial["configured"])
        self.assertFalse(Path(initial["config"]).exists())

        self.route("setup", "--host", "codex", "--plan-review", "claude")
        self.route("setup", "--host", "claude", "--implementation", "codex")
        profile = self.route("setup", "--host", "codex", "--branch-review", "off")

        self.assertEqual(profile["routes"]["plan-review"], "claude")
        self.assertEqual(profile["routes"]["branch-review"], "off")
        other = self.route("status", "--host", "claude")
        self.assertEqual(other["routes"]["implementation"], "codex")

    def test_profile_is_shared_by_linked_worktrees(self):
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "--allow-empty", "-qm", "Initial commit"],
            cwd=self.repo,
            check=True,
        )
        linked = self.repo / "linked"
        subprocess.run(
            ["git", "worktree", "add", "--quiet", "--detach", str(linked)],
            cwd=self.repo,
            check=True,
        )
        saved = self.route("setup", "--host", "codex", "--test-author", "claude")
        self.assertEqual(self.route("status", "--host", "codex", cwd=linked), saved)

    def test_successful_save_preserves_next_writers_lock(self):
        runner = runpy.run_path(str(SCRIPT))
        profile = self.repo / ".git" / "dev-workflow-agents.json"
        lock = profile.with_suffix(".lock")
        replace = Path.replace

        def replace_with_next_writer(path, target):
            result = replace(path, target)
            with lock.open("x", encoding="utf-8") as next_writer:
                next_writer.write("Next writer owns this lock.")
            return result

        args = SimpleNamespace(host="codex", **dict.fromkeys(runner["STAGES"]))
        with patch.object(Path, "replace", replace_with_next_writer):
            runner["save_profile"](profile, args)

        self.assertEqual(json.loads(profile.read_text()), {"codex": {}})
        self.assertEqual(lock.read_text(), "Next writer owns this lock.")

    def test_dispatches_both_directions_with_stage_permissions(self):
        for host, agent in (("codex", "claude"), ("claude", "codex")):
            self.route(
                "setup", "--host", host,
                "--branch-review", agent, "--implementation", agent,
            )
            for stage in ("branch-review", "implementation"):
                with self.subTest(host=host, stage=stage):
                    task = self.route("run", "--host", host, stage, str(self.brief))
                    self.assertEqual(task["agent"], agent)
                    self.assertEqual(task["cwd"], str(self.repo))
                    self.assertIn(self.brief.read_text(encoding="utf-8"), task["prompt"])
                    self.assertIn("Do not invoke dev-workflow", task["prompt"])
                    if agent == "codex":
                        mode = "read-only" if stage == "branch-review" else "workspace-write"
                        self.assertIn(mode, task["args"])
                        if stage == "branch-review":
                            self.assertIn("mcp_servers={}", task["args"])
                            self.assertIn("notify=[]", task["args"])
                            disabled = [value for index, value in enumerate(task["args"])
                                        if index and task["args"][index - 1] == "--disable"]
                            self.assertCountEqual(disabled, ["apps", "plugins", "hooks"])
                            self.assertIn("--ignore-rules", task["args"])
                        else:
                            self.assertNotIn("mcp_servers={}", task["args"])
                            self.assertNotIn("--ignore-rules", task["args"])
                    else:
                        mode = "plan" if stage == "branch-review" else "acceptEdits"
                        self.assertIn(mode, task["args"])
                        tools = task["args"][task["args"].index("--tools") + 1].split(",")
                        self.assertEqual("Edit" in tools, stage == "implementation")

    def test_local_and_invalid_routes_do_not_dispatch(self):
        local = self.route(
            "run", "--host", "codex", "branch-review", str(self.brief), check=False
        )
        self.assertNotEqual(local.returncode, 0)
        self.assertIn("handle it in the controller", local.stderr)
        invalid = self.route(
            "setup", "--host", "codex", "--implementation", "off", check=False
        )
        self.assertNotEqual(invalid.returncode, 0)
        self.assertFalse((self.repo / ".git" / "dev-workflow-agents.json").exists())

    def test_one_off_dispatch_uses_override_and_preserves_saved_profile(self):
        profile = self.route("setup", "--host", "codex", "--branch-review", "claude")
        config = Path(profile["config"])
        before = config.read_bytes()
        one_off = self.route(
            "run", "--host", "codex", "--agent", "codex",
            "branch-review", str(self.brief),
        )
        self.assertEqual(one_off["agent"], "codex")
        self.assertIn("read-only", one_off["args"])
        self.assertEqual(config.read_bytes(), before)
        saved = self.route("run", "--host", "codex", "branch-review", str(self.brief))
        self.assertEqual(saved["agent"], "claude")

    def test_one_off_dispatch_requires_no_saved_profile(self):
        one_off = self.route(
            "run", "--host", "codex", "--agent", "codex",
            "test-author", str(self.brief),
        )
        self.assertEqual(one_off["agent"], "codex")
        self.assertIn("workspace-write", one_off["args"])
        status = self.route("status", "--host", "codex")
        self.assertFalse(status["configured"])
        self.assertFalse(Path(status["config"]).exists())
