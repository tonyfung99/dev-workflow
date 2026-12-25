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
        self.env.pop("DEV_WORKFLOW_ACPX_REVIEW_SANDBOX", None)
        for agent in ("codex", "claude", "agy", "acpx"):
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
        for host, agent in (("codex", "claude"), ("claude", "codex"), ("codex", "agy"), ("claude", "agy")):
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
                    elif agent == "agy":
                        self.assertIn("--disable-slash-commands", task["args"])
                        self.assertEqual(
                            task["args"][task["args"].index("--input-format") + 1], "text"
                        )
                        self.assertEqual(
                            task["args"][task["args"].index("--output-format") + 1], "text"
                        )
                        settings = json.loads(
                            task["args"][task["args"].index("--settings") + 1]
                        )
                        self.assertFalse(settings["allowNonWorkspaceAccess"])
                        self.assertTrue(settings["disableSlashCommands"])
                        deny = settings["permissions"]["deny"]
                        self.assertIn("mcp(*)", deny)
                        self.assertIn("read_url(*)", deny)
                        if stage == "branch-review":
                            self.assertEqual(settings["toolPermission"], "request-review")
                            self.assertIn("write_file(*)", deny)
                            self.assertIn("command(*)", deny)
                            self.assertNotIn("--sandbox", task["args"])
                            self.assertNotIn("--mode", task["args"])
                        else:
                            self.assertEqual(settings["toolPermission"], "proceed-in-sandbox")
                            self.assertTrue(settings["enableTerminalSandbox"])
                            self.assertNotIn("write_file(*)", deny)
                            self.assertNotIn("command(*)", deny)
                            self.assertIn("--sandbox", task["args"])
                            self.assertEqual(
                                task["args"][task["args"].index("--mode") + 1], "accept-edits"
                            )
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

    def test_acpx_saved_and_one_off_routes(self):
        saved = self.route(
            "setup", "--host", "codex", "--implementation", "acpx:gemini"
        )
        task = self.route("run", "--host", "codex", "implementation", str(self.brief))
        self.assertEqual(saved["routes"]["implementation"], "acpx:gemini")
        self.assertEqual(task["agent"], "acpx")
        self.assertEqual(task["cwd"], str(self.repo))
        self.assertEqual(task["args"][-5:], ["--approve-all", "gemini", "exec", "--file", "-"])
        self.assertIn("Inspect order total behaviour.", task["prompt"])
        one_off = self.route(
            "run", "--host", "codex", "--agent", "acpx:custom-agent",
            "test-author", str(self.brief),
        )
        self.assertEqual(one_off["args"][-4:], ["custom-agent", "exec", "--file", "-"])
        self.assertEqual(self.route("status", "--host", "codex"), saved)

    def test_acpx_review_requires_and_uses_read_only_launcher(self):
        args = ("run", "--host", "codex", "--agent", "acpx:deepseek-harness",
                "branch-review", str(self.brief))
        missing = self.route(*args, check=False)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("DEV_WORKFLOW_ACPX_REVIEW_SANDBOX", missing.stderr)
        self.assertEqual(missing.stdout, "")
        # This stub verifies sandbox dispatch and arguments. The launcher
        # installed by the user supplies the OS-level read-only enforcement.
        self.env["DEV_WORKFLOW_ACPX_REVIEW_SANDBOX"] = str(self.repo / "bin" / "codex")
        task = self.route(*args)
        self.assertEqual(task["agent"], "codex")
        self.assertEqual(Path(task["args"][0]).name, "acpx")
        self.assertEqual(task["args"][-6:], [
            "--approve-reads", "--no-terminal", "deepseek-harness", "exec", "--file", "-",
        ])
        self.assertIn("Review read-only", task["prompt"])

    def test_acpx_refuses_checkout_config_and_invalid_aliases(self):
        (self.repo / ".acpxrc.json").write_text("{}", encoding="utf-8")
        for worker, message in (
            ("acpx:gemini", "worktree contains .acpxrc.json"),
            ("acpx:gemini --flag", "invalid worker"),
            ("acpx:--help", "invalid worker"),
        ):
            with self.subTest(worker=worker):
                result = self.route(
                    "run", "--host", "codex", "--agent", worker,
                    "implementation", str(self.brief), check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_agy_model_alone_keeps_host_defaults_and_blank_is_rejected(self):
        for blank in ("", "  "):
            result = self.route("setup", "--host", "claude", "--agy-model", blank, check=False)
            self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.repo / ".git" / "dev-workflow-agents.json").exists())
        saved = self.route("setup", "--host", "claude", "--agy-model", "neon")
        self.assertEqual((saved["configured"], saved["models"]), (False, {"agy": "neon"}))

    def test_saved_agy_model_reaches_every_agy_run_and_nothing_else(self):
        run = ("run", "--host", "claude", "--agent", "agy", "task-review", str(self.brief))
        self.assertNotIn("--model", self.route(*run)["args"])
        self.route("setup", "--host", "claude", "--branch-review", "agy")
        self.assertEqual(self.route("setup", "--host", "claude", "--agy-model", "neon")["models"], {"agy": "neon"})
        self.assertEqual(self.route("status", "--host", "claude")["routes"]["branch-review"], "agy")
        for args in (run, ("run", "--host", "claude", "branch-review", str(self.brief))):
            sent = self.route(*args)["args"]
            self.assertEqual(sent[sent.index("--model") + 1], "neon")
        codex = self.route("run", "--host", "claude", "--agent", "codex", "task-review", str(self.brief))
        self.assertNotIn("neon", codex["args"])

    def test_agy_host_profile_and_cross_model_dispatch(self):
        initial = self.route("status", "--host", "agy")
        self.assertFalse(initial["configured"])
        self.assertEqual(initial["host"], "agy")
        self.assertEqual(initial["routes"]["branch-review"], "current")

        self.route("setup", "--host", "codex", "--branch-review", "off")
        saved = self.route(
            "setup", "--host", "agy",
            "--plan-review", "codex",
            "--branch-review", "claude",
            "--implementation", "native",
        )
        self.assertTrue(saved["configured"])
        self.assertEqual(saved["routes"]["plan-review"], "codex")
        self.assertEqual(saved["routes"]["branch-review"], "claude")
        self.assertEqual(saved["routes"]["implementation"], "native")
        self.assertEqual(
            self.route("status", "--host", "codex")["routes"]["branch-review"], "off"
        )

        plan_review = self.route("run", "--host", "agy", "plan-review", str(self.brief))
        self.assertEqual(plan_review["agent"], "codex")
        self.assertIn("read-only", plan_review["args"])

        branch_review = self.route("run", "--host", "agy", "branch-review", str(self.brief))
        self.assertEqual(branch_review["agent"], "claude")
        self.assertIn("plan", branch_review["args"])

        native_impl = self.route(
            "run", "--host", "agy", "implementation", str(self.brief), check=False
        )
        self.assertNotEqual(native_impl.returncode, 0)
        self.assertIn("handle it in the controller", native_impl.stderr)

        self.assertTrue(initial["cli_on_path"]["agy"])
        one_off = self.route(
            "run", "--host", "claude", "--agent", "agy",
            "plan-review", str(self.brief),
        )
        self.assertEqual(one_off["agent"], "agy")
        settings = json.loads(one_off["args"][one_off["args"].index("--settings") + 1])
        self.assertIn("write_file(*)", settings["permissions"]["deny"])
        self.assertIn("command(*)", settings["permissions"]["deny"])

    def test_branch_review_with_base_publishes_marker_only_when_clean_and_nonempty(self):
        git = lambda *args: subprocess.run(
            ["git", *args], cwd=self.repo, check=True, capture_output=True, text=True
        ).stdout.strip()
        (self.repo / "tracked.txt").write_text("Base.\n", encoding="utf-8")
        git("add", "tracked.txt")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Base")
        base_branch = git("symbolic-ref", "--short", "HEAD")
        git("switch", "-q", "-c", "feature")
        (self.repo / "tracked.txt").write_text("Feature.\n", encoding="utf-8")
        git("add", "tracked.txt")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Feature")
        head = git("rev-parse", "HEAD")
        merge_base = git("merge-base", head, base_branch)

        # --base is rejected on non-branch-review stages and when empty
        for bad_args in (
            ("--base", base_branch, "plan-review"),
            ("--base", "", "plan-review"),
            ("--base", "", "branch-review"),
            ("--base", "   ", "branch-review"),
        ):
            with self.subTest(bad_args=bad_args):
                bad = self.route(
                    "run", "--host", "codex", "--agent", "agy",
                    *bad_args, str(self.brief), check=False,
                )
                self.assertNotEqual(bad.returncode, 0)

        # Dirty tracked worktree refuses to publish marker
        (self.repo / "tracked.txt").write_text("Uncommitted.\n", encoding="utf-8")
        dirty = self.route(
            "run", "--host", "codex", "--agent", "agy",
            "--base", base_branch, "branch-review", str(self.brief), check=False,
        )
        self.assertNotEqual(dirty.returncode, 0)
        marker = self.repo / ".git" / "codex-reviews" / f"{head}.md"
        self.assertFalse(marker.exists())
        git("checkout", "--", "tracked.txt")

        # Refusal paths during review: failure, empty output, concurrent dirty edit, moved HEAD
        agy_bin = self.repo / "bin" / "agy"
        original_stub = agy_bin.read_text(encoding="utf-8")
        for label, stub_body in (
            ("fail", "#!/usr/bin/env python3\nimport sys\nprint('partial')\nsys.exit(1)\n"),
            ("empty", "#!/usr/bin/env python3\nprint('   \\n')\n"),
            ("dirty-during", "#!/usr/bin/env python3\nfrom pathlib import Path\nPath('tracked.txt').write_text('Mutated.\\n')\nprint('Findings.')\n"),
            ("move-head", "#!/usr/bin/env python3\nimport subprocess\nsubprocess.run(['git','-c','user.name=T','-c','user.email=t@e.invalid','commit','--allow-empty','-qm','Moved'],check=True)\nprint('Findings.')\n"),
        ):
            with self.subTest(refusal=label):
                agy_bin.write_text(stub_body, encoding="utf-8")
                agy_bin.chmod(0o755)
                res = self.route(
                    "run", "--host", "codex", "--agent", "agy",
                    "--base", base_branch, "branch-review", str(self.brief), check=False,
                )
                self.assertNotEqual(res.returncode, 0)
                self.assertFalse(marker.exists())
                git("reset", "--hard", "-q", head)
        agy_bin.write_text(original_stub, encoding="utf-8")
        agy_bin.chmod(0o755)

        # Clean worktree publishes marker with merge_base and reviewer
        output = self.route(
            "run", "--host", "codex", "--agent", "agy",
            "--base", base_branch, "branch-review", str(self.brief),
        )
        self.assertEqual(output["agent"], "agy")
        self.assertTrue(marker.is_file())
        content = marker.read_text(encoding="utf-8")
        first_line = content.splitlines()[0]
        self.assertIn("<!-- dev-workflow branch review:", first_line)
        self.assertIn("reviewer=agy", first_line)
        self.assertIn(f"head={head}", first_line)
        self.assertIn(f"merge_base={merge_base}", first_line)
        self.assertIn("Inspect order total behaviour.", content)

        # Linked worktree writes marker into shared git-common-dir
        marker.unlink()
        linked = self.repo / "linked-review"
        git("worktree", "add", "--quiet", "--detach", str(linked), head)
        linked_out = self.route(
            "run", "--host", "codex", "--agent", "agy",
            "--base", base_branch, "branch-review", str(self.brief), cwd=linked,
        )
        self.assertEqual(linked_out["cwd"], str(linked))
        self.assertTrue(marker.is_file())
