import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CODEX_STUB = """#!/usr/bin/env python3
import os
from pathlib import Path
import subprocess
import sys

args = sys.argv[1:]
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
        self.env = {**os.environ, "PATH": str(stub_dir) + os.pathsep + os.environ["PATH"]}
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

    def hook(self, command="gh pr create --draft"):
        return subprocess.run(
            ["bash", str(SCRIPTS / "pr-needs-codex-review.sh")],
            cwd=self.repo,
            env=self.env,
            input=json.dumps({"cwd": str(self.repo), "tool_input": {"command": command}}),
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
