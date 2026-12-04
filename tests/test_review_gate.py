import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CODEX_STUB = """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
Path(os.environ["REVIEW_GATE_ARGS"]).write_text(json.dumps(args))
output_flag = "-o" if "-o" in args else "--output-last-message"
output = Path(args[args.index(output_flag) + 1])
behavior = os.environ["REVIEW_GATE_STUB"]
output.write_text("" if behavior == "empty" else "No material findings.\\n")
if behavior == "move-head":
    subprocess.run([
        "git", "-c", "user.name=Review Gate Test",
        "-c", "user.email=test@example.invalid",
        "commit", "--allow-empty", "-qm", "Concurrent commit",
    ], check=True)
if behavior == "dirty-worktree":
    Path("tracked.txt").write_text("Concurrent tracked edit.\\n")
if behavior == "fail":
    sys.exit(1)
"""

GH_STUB = r"""#!/usr/bin/env python3
import os
import subprocess
import sys
from urllib.parse import unquote

args = sys.argv[1:]
if args[:2] == ["repo", "view"]:
    repository = os.environ.get("REVIEW_GATE_REPOSITORY", "github.com/owner/repo")
    hostname, name = repository.split("/", 1)
    if os.environ.get("GH_REPO") and args[-2:] != ["--", os.environ["GH_REPO"]]:
        sys.exit("Repository override omitted")
    print(f"{name}\nhttps://{hostname}/{name}")
elif args[0] == "api":
    hostname, name = os.environ.get("REVIEW_GATE_REPOSITORY", "github.com/owner/repo").split("/", 1)
    if "--hostname" not in args or args[args.index("--hostname") + 1] != hostname:
        sys.exit("GitHub API hostname mismatch")
    if not args[-1].startswith(f"repos/{name}/git/ref/heads/"):
        sys.exit("GitHub API repository mismatch")
    ref = unquote(args[-1].split("/git/ref/heads/", 1)[1])
    value = os.environ.get("REVIEW_GATE_PUSHED_HEAD") if ref == "feature" else None
    if value:
        print(value)
    else:
        subprocess.run(["git", "rev-parse", f"refs/heads/{ref}"], check=True)
else:
    sys.exit(1)
"""


class ReviewGateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name).resolve()
        self.repo = directory / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "tracked.txt").write_text("Base.\n", encoding="utf-8")
        self.git("add", "tracked.txt")
        self.commit("Base")
        self.git("switch", "-q", "-c", "feature")
        self.commit("Feature")

        stub_dir = directory / "bin"
        stub_dir.mkdir()
        codex = stub_dir / "codex"
        codex.write_text(CODEX_STUB, encoding="utf-8")
        codex.chmod(0o755)
        gh = stub_dir / "gh"
        gh.write_text(GH_STUB, encoding="utf-8")
        gh.chmod(0o755)
        self.args_log = directory / "review-args.json"
        self.env = {
            **os.environ, "PATH": str(stub_dir) + os.pathsep + os.environ["PATH"],
            "REVIEW_GATE_ARGS": str(self.args_log),
        }
        self.reviews = self.repo / ".git" / "codex-reviews"

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, message):
        self.git(
            "-c", "user.name=Review Gate Test", "-c", "user.email=test@example.invalid",
            "commit", "--allow-empty", "-qm", message,
        )

    def head(self):
        return self.git("rev-parse", "HEAD")

    def review(self, *args, behavior="success"):
        return subprocess.run(
            ["bash", str(SCRIPTS / "codex-review.sh"), *args],
            cwd=self.repo,
            env={**self.env, "REVIEW_GATE_STUB": behavior},
            capture_output=True,
            text=True,
        )

    def hook(self, command="gh pr create --head feature --base main --draft", **env):
        return subprocess.run(
            ["bash", str(SCRIPTS / "pr-needs-codex-review.sh")],
            cwd=self.repo,
            env={**self.env, **env},
            input=json.dumps({"cwd": str(self.repo), "tool_input": {"command": command}}),
            capture_output=True,
            text=True,
        )

    def agy_hook(
        self,
        command="gh pr create --head feature --base main --draft",
        tool_name="run_command",
        tool_cwd=None,
        payload_cwd=None,
        **env,
    ):
        args = {"CommandLine": command} if tool_name == "run_command" else {"Path": command}
        if tool_cwd is not None:
            args["Cwd"] = str(tool_cwd)
        payload = {
            "hookEventName": "PreToolUse",
            "cwd": str(payload_cwd or self.repo),
            "toolCall": {
                "id": "toolu_01",
                "name": tool_name,
                "args": args,
            },
        }
        return subprocess.run(
            ["bash", str(SCRIPTS / "pr-needs-codex-review.sh")],
            cwd=self.repo,
            env={**self.env, **env},
            input=json.dumps(payload),
            capture_output=True,
            text=True,
        )

    def test_hook_ignores_unrelated_commands_and_blocks_missing_review(self):
        self.assertEqual(self.hook("printf '%s\\n' 'gh pr create'").returncode, 0)
        self.assertEqual(self.hook().returncode, 2)

    def test_review_marker_matches_only_the_reviewed_head(self):
        reviewed_head = self.head()
        result = self.review("branch", "main")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            "No material findings.", (self.reviews / f"{reviewed_head}.md").read_text()
        )
        self.assertEqual(self.hook().returncode, 0)

        self.commit("New work after review")
        self.assertEqual(self.hook().returncode, 2)

    def test_explicit_skip_matches_only_the_skipped_head(self):
        result = self.review("skip", "Turn Codex review off for this session.")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.hook().returncode, 0)

        self.commit("New work after skip")
        self.assertEqual(self.hook().returncode, 2)

    def test_hook_compares_checked_out_and_pushed_source(self):
        self.assertEqual(self.review("branch", "main").returncode, 0)
        for command in ("gh pr create --head main", "gh pr create --draft"):
            result = self.hook(command)
            self.assertEqual(result.returncode, 2)
            self.assertIn("use gh pr create --head feature", result.stderr)
        stale_head = self.git("rev-parse", "main")
        result = self.hook(REVIEW_GATE_PUSHED_HEAD=stale_head)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Push the reviewed commit", result.stderr)

    def test_review_marker_matches_the_selected_comparison_base(self):
        self.git("branch", "release")
        self.commit("More branch work")
        self.assertEqual(self.review("branch", "main").returncode, 0)
        command = "gh pr create -Hfeature --base=release"
        result = self.hook(command)
        self.assertEqual(result.returncode, 2)
        self.assertIn("needs a Codex review against release", result.stderr)
        self.assertEqual(self.review("branch", "release").returncode, 0)
        self.assertEqual(self.hook(command).returncode, 0)
        result = self.hook("gh pr create --head feature")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Specify the target explicitly", result.stderr)

    def test_hook_handles_values_and_rejects_a_second_shell_command(self):
        self.assertEqual(self.review("branch", "main").returncode, 0)
        good = "gh pr create --body '--head is required' --head feature --base main"
        self.assertEqual(self.hook(good).returncode, 0)
        self.assertEqual(self.hook(f'cd "{self.repo}" && {good}').returncode, 0)
        result = self.hook(good + " && echo done")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Run PR creation as a separate command", result.stderr)

    def test_hook_uses_the_create_repository_and_hostname(self):
        self.assertEqual(self.review("branch", "main").returncode, 0)
        repository = "ghe.example/owner/fork"
        result = self.hook(GH_REPO=repository, REVIEW_GATE_REPOSITORY=repository)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.hook("export GH_REPO=owner/fork && gh pr create --head feature")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Run PR creation as a separate command", result.stderr)

    def test_hook_blocks_unsupported_repo_overrides_and_directory_changes(self):
        commands = (
            'cd "$REVIEW_GATE_CHECKOUT" && gh pr create --head feature --base main',
            "GH_REPO=owner/fork gh pr create --head feature --base main",
            "env GH_REPO=owner/fork gh pr create --head feature --base main",
            "gh -R owner/fork pr create --head feature --base main",
            "gh --repo=owner/fork pr create --head feature --base main",
        )
        for command in commands:
            with self.subTest(command=command):
                result = self.hook(command, REVIEW_GATE_CHECKOUT=str(self.repo))
                self.assertEqual(result.returncode, 2, result.stderr)

    def test_review_disables_ambient_hooks_and_rules(self):
        self.assertEqual(self.review("branch", "main").returncode, 0)
        args = json.loads(self.args_log.read_text())
        self.assertIn("--ignore-rules", args)
        self.assertIn("notify=[]", args)
        self.assertEqual(args[args.index("hooks") - 1], "--disable")

    def test_empty_marker_at_head_does_not_satisfy_hook(self):
        self.reviews.mkdir()
        (self.reviews / f"{self.head()}.md").touch()

        self.assertEqual(self.hook().returncode, 2)

    def test_legacy_marker_with_only_a_header_does_not_satisfy_hook(self):
        self.reviews.mkdir()
        head = self.head()
        (self.reviews / f"{head}.md").write_text(
            f"<!-- codex branch review: base=main head={head} date=2026-11-28 -->\n\n",
            encoding="utf-8",
        )

        self.assertEqual(self.hook().returncode, 2)

    def test_empty_review_does_not_publish_a_marker(self):
        result = self.review("branch", "main", behavior="empty")

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.reviews / f"{self.head()}.md").exists())

    def test_failed_review_does_not_publish_a_marker(self):
        result = self.review("branch", "main", behavior="fail")

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.reviews / f"{self.head()}.md").exists())

    def test_review_refuses_to_publish_if_head_changes(self):
        started_at = self.head()
        result = self.review("branch", "main", behavior="move-head")

        self.assertNotEqual(self.head(), started_at)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse(list(self.reviews.glob("*.md")))

    def test_review_refuses_to_publish_if_tracked_worktree_changes(self):
        result = self.review("branch", "main", behavior="dirty-worktree")

        self.assertEqual(self.git("diff", "--name-only"), "tracked.txt")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.reviews / f"{self.head()}.md").exists())

    def test_agy_hook_allows_unrelated_commands_and_other_tools(self):
        for result in (
            self.agy_hook("git status"),
            self.agy_hook("printf '%s\\n' 'gh pr create'"),
            self.agy_hook("gh pr create --head feature --base main", tool_name="read_file"),
        ):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {"decision": "allow"})

    def test_agy_hook_denies_missing_review_and_allows_reviewed_or_skipped_head(self):
        blocked = self.agy_hook()
        self.assertEqual(blocked.returncode, 0, blocked.stderr)
        decision = json.loads(blocked.stdout)
        self.assertEqual(decision["decision"], "deny")
        self.assertIn("needs a Codex review against main", decision["reason"])
        self.assertIn(str(SCRIPTS / "codex-review.sh"), decision["reason"])

        self.assertEqual(self.review("branch", "main").returncode, 0)
        allowed = self.agy_hook()
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertEqual(json.loads(allowed.stdout), {"decision": "allow"})

        self.commit("New work after review")
        stale = self.agy_hook()
        self.assertEqual(stale.returncode, 0, stale.stderr)
        self.assertEqual(json.loads(stale.stdout)["decision"], "deny")

        self.assertEqual(self.review("skip", "Turn review off for this session.").returncode, 0)
        skipped = self.agy_hook()
        self.assertEqual(skipped.returncode, 0, skipped.stderr)
        self.assertEqual(json.loads(skipped.stdout), {"decision": "allow"})

    def test_agy_hook_denies_chained_commands_and_repo_overrides(self):
        self.assertEqual(self.review("branch", "main").returncode, 0)
        for command in (
            "gh pr create --head feature --base main && echo done",
            "gh -R owner/fork pr create --head feature --base main",
            "GH_REPO=owner/fork gh pr create --head feature --base main",
        ):
            with self.subTest(command=command):
                result = self.agy_hook(command)
                self.assertEqual(result.returncode, 0, result.stderr)
                decision = json.loads(result.stdout)
                self.assertEqual(decision["decision"], "deny")
                self.assertIn("Blocked by dev-workflow:", decision["reason"])

    def test_codex_hook_and_dev_workflow_marker_work_across_hosts(self):
        # Codex PreToolUse payload includes tool_name: "Bash" and tool_input.command
        codex_payload = json.dumps({
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "cwd": str(self.repo),
            "tool_input": {"command": "gh pr create --head feature --base main --draft"},
        })
        run_codex_hook = lambda: subprocess.run(
            ["bash", str(SCRIPTS / "pr-needs-codex-review.sh")],
            cwd=self.repo,
            env=self.env,
            input=codex_payload,
            capture_output=True,
            text=True,
        )

        # Blocked before review
        self.assertEqual(run_codex_hook().returncode, 2)

        # Publish a dev-workflow branch review marker via agents.py (using agy stub)
        stub_dir = Path(self.env["PATH"].split(os.pathsep)[0])
        agy_stub = stub_dir / "agy"
        agy_stub.write_text("#!/usr/bin/env python3\nprint('No material findings.')\n", encoding="utf-8")
        agy_stub.chmod(0o755)
        brief = self.repo / ".git" / "review-brief.md"
        brief.write_text("Review feature against main.", encoding="utf-8")

        result = subprocess.run(
            [
                "python3", str(SCRIPTS / "agents.py"),
                "run", "--host", "codex", "--agent", "agy",
                "--base", "main", "branch-review", str(brief),
            ],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        # Accepted by Codex hook, Claude hook, and agy hook
        self.assertEqual(run_codex_hook().returncode, 0)
        self.assertEqual(self.hook().returncode, 0)
        self.assertEqual(json.loads(self.agy_hook().stdout), {"decision": "allow"})

        # A new commit invalidates the dev-workflow marker on all hosts
        self.commit("Post-review edit")
        self.assertEqual(run_codex_hook().returncode, 2)
        self.assertEqual(json.loads(self.agy_hook().stdout)["decision"], "deny")

    def test_agy_hook_honors_tool_args_cwd_and_relative_script_path(self):
        # Create a second unreviewed checkout on the same branch name
        other = self.repo.parent / "unreviewed-repo"
        other.mkdir()
        for args in (
            ("init", "-q", "-b", "main"),
            ("config", "user.name", "Review Gate Test"),
            ("config", "user.email", "test@example.invalid"),
        ):
            subprocess.run(["git", *args], cwd=other, check=True)
        (other / "tracked.txt").write_text("Base.\n", encoding="utf-8")
        subprocess.run(["git", "add", "tracked.txt"], cwd=other, check=True)
        subprocess.run(["git", "commit", "-qm", "Base"], cwd=other, check=True)
        subprocess.run(["git", "switch", "-q", "-c", "feature"], cwd=other, check=True)
        subprocess.run(["git", "commit", "--allow-empty", "-qm", "Unreviewed"], cwd=other, check=True)

        # Review self.repo only
        self.assertEqual(self.review("branch", "main").returncode, 0)

        # Bypass attempt: payload cwd is reviewed self.repo, but args.Cwd is unreviewed other
        bypass = self.agy_hook(tool_cwd=other, payload_cwd=self.repo)
        self.assertEqual(bypass.returncode, 0, bypass.stderr)
        self.assertEqual(json.loads(bypass.stdout)["decision"], "deny")

        # Valid case: payload cwd is unrelated parent dir, args.Cwd is reviewed self.repo
        valid = self.agy_hook(tool_cwd=self.repo, payload_cwd=self.repo.parent)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        self.assertEqual(json.loads(valid.stdout), {"decision": "allow"})

        # Relative hook invocation still resolves absolute script paths after cd
        relative_block = subprocess.run(
            ["bash", "./scripts/pr-needs-codex-review.sh"],
            cwd=SCRIPTS.parent,
            env=self.env,
            input=json.dumps({
                "hookEventName": "PreToolUse",
                "cwd": str(other),
                "toolCall": {
                    "id": "toolu_02",
                    "name": "run_command",
                    "args": {"CommandLine": "gh pr create --head feature --base main"},
                },
            }),
            capture_output=True,
            text=True,
        )
        self.assertEqual(relative_block.returncode, 0, relative_block.stderr)
        reason = json.loads(relative_block.stdout)["reason"]
        self.assertIn(str(SCRIPTS / "codex-review.sh"), reason)
        self.assertIn(str(SCRIPTS / "agents.py"), reason)

    def test_claude_payload_mentioning_toolcall_is_not_misclassified_as_agy(self):
        result = self.hook(
            """gh pr create --body '{"toolCall":{}}' --head feature --base main"""
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("Blocked by dev-workflow:", result.stderr)

    def test_agy_hook_supports_linked_git_worktrees_and_multiline_continuations(self):
        # Root repo stays on `main`; linked worktree checks out `wt-feature`
        self.git("switch", "-q", "main")
        wt_rel = ".worktrees/wt-feature"
        wt = self.repo / wt_rel
        self.git("worktree", "add", "-q", "-b", "wt-feature", str(wt), "main")
        subprocess.run(
            [
                "git", "-c", "user.name=Review Gate Test",
                "-c", "user.email=test@example.invalid",
                "commit", "--allow-empty", "-qm", "Worktree commit",
            ],
            cwd=wt,
            check=True,
        )

        # Unreviewed worktree PR is denied whether single-line or multiline
        multiline_cmd = (
            f"cd {wt} && \\\n"
            "gh pr create --base \\\n"
            "  main --head wt-feature --title \"Worktree PR\" --body-file /tmp/body.md"
        )
        blocked = self.agy_hook(multiline_cmd, payload_cwd=self.repo)
        self.assertEqual(blocked.returncode, 0, blocked.stderr)
        blocked_json = json.loads(blocked.stdout)
        self.assertEqual(blocked_json["decision"], "deny")
        self.assertIn("needs a Codex review against main", blocked_json["reason"])

        # Run Codex branch review inside the linked worktree (writes to shared common git dir)
        review_res = subprocess.run(
            ["bash", str(SCRIPTS / "codex-review.sh"), "branch", "main"],
            cwd=wt,
            env={**self.env, "REVIEW_GATE_STUB": "success"},
            capture_output=True,
            text=True,
        )
        self.assertEqual(review_res.returncode, 0, review_res.stderr)

        # Allowed: absolute path + multiline continuation (from root repo on `main`)
        allowed_multi = self.agy_hook(multiline_cmd, payload_cwd=self.repo)
        self.assertEqual(allowed_multi.returncode, 0, allowed_multi.stderr)
        self.assertEqual(json.loads(allowed_multi.stdout), {"decision": "allow"})

        # Allowed: relative `cd .worktrees/wt-feature && gh pr create ...` even when payload omits cwd
        no_cwd_payload = {
            "hookEventName": "PreToolUse",
            "toolCall": {
                "id": "toolu_wt",
                "name": "run_command",
                "args": {
                    "CommandLine": f"cd {wt_rel} && gh pr create --head wt-feature --base main"
                },
            },
        }
        allowed_rel = subprocess.run(
            ["bash", str(SCRIPTS / "pr-needs-codex-review.sh")],
            cwd=self.repo,
            env=self.env,
            input=json.dumps(no_cwd_payload),
            capture_output=True,
            text=True,
        )
        self.assertEqual(allowed_rel.returncode, 0, allowed_rel.stderr)
        self.assertEqual(json.loads(allowed_rel.stdout), {"decision": "allow"})

        # Still denied: unquoted newline chaining a second command after gh pr create
        chained = self.agy_hook(
            f"cd {wt} && gh pr create --head wt-feature --base main\necho done",
            payload_cwd=self.repo,
        )
        self.assertEqual(chained.returncode, 0, chained.stderr)
        self.assertEqual(json.loads(chained.stdout)["decision"], "deny")
        self.assertIn("Run PR creation as a separate command", json.loads(chained.stdout)["reason"])

        # Still denied: missing `cd <worktree>` from root checkout on `main`
        wrong_branch = self.agy_hook(
            "gh pr create --head wt-feature --base main",
            payload_cwd=self.repo,
        )
        self.assertEqual(wrong_branch.returncode, 0, wrong_branch.stderr)
        self.assertEqual(json.loads(wrong_branch.stdout)["decision"], "deny")
        self.assertIn("use gh pr create --head main", json.loads(wrong_branch.stdout)["reason"])
