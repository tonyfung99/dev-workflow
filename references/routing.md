# Configure agent routing

Run `python3 <skill>/scripts/agents.py` from the target Git worktree. A
repository has separate profiles for Codex, Claude Code, and other hosts.
Profiles live in `dev-workflow-agents.json` in the Git common directory, so
they are shared by the repository's worktrees. Set up a profile in each clone
where you want external delegation.

## Setup and status

Invoke `/dev-workflow setup` in Claude Code or type `$dev-workflow setup` in
Codex. On another host, load `SKILL.md` and ask for `dev-workflow setup`.

1. Identify the controller as `codex`, `claude`, or `other`. Read its profile
   with `python3 <skill>/scripts/agents.py status --host <host>`. Use another
   host's profile only when the user specifically asks to edit it.
2. Map the user's preferences to the five stages below. If the user gave no
   routing choices, ask whether to keep work local or which agent to use for
   implementation and review. Preserve existing choices they do not mention.
3. Call `setup --host <host>` with only the chosen stage flags. Finish by
   showing the profile and whether the selected external CLIs are installed.
   Installed CLIs may still require a sign-in or have no available quota.

For `dev-workflow status`, show the current host profile and CLI availability
without writing anything.

| Stage | Setup flag | Default for a new profile |
|---|---|---|
| Plan review | `--plan-review` | `current` |
| Test author (Task 1) | `--test-author` | `current` |
| Implementation | `--implementation` | `current` |
| Review of each task | `--task-review` | `current` |
| Final branch review | `--branch-review` | `current` |

Use `current` for the controller, `native` for a fresh subagent on the current
host when authorized and available, or `codex` / `claude` for an external CLI
session. `off` is valid for review stages. It turns off that optional review
step and does not replace a requirement in the target repo.

For example, a Codex profile can delegate reviews to Claude and a Claude
profile can delegate implementation and reviews to Codex:

```bash
python3 <skill>/scripts/agents.py setup --host codex --plan-review claude --branch-review claude
python3 <skill>/scripts/agents.py setup --host claude --test-author codex --implementation codex --branch-review codex
```

## During development

Read `status --host <host>` before planning. With a saved profile, use its
stage routes and disclose any explicit session overrides. With no profile,
use the defaults in `SKILL.md` and the Claude integration, where applicable.

Run an external stage with its brief from the active worktree:

```bash
python3 <skill>/scripts/agents.py run --host <host> <stage> <brief.md>
```

Use hyphens for stage names as in the setup flags. Capture the result in the
task record. Write review briefs with the relevant spec or diff and evidence.
Claude review workers can read files. Include the diff in their brief because
the Claude review worker has no shell. For a Claude Code branch protected by
the existing Codex PR hook, follow the Claude integration.

Keep review read-only. Report who authored the change and who reviewed it.
A fresh session of the same agent is a separate-context review, while a
different agent may provide a different model. Use `self-review` when the
controller reviews its own work.

If a configured worker cannot start, times out, or reports a blocker, record
the reason and check the worktree for partial edits before resuming. For
implementation, the controller can continue the approved task when it can
verify the existing edits. For review, mark the configured review unavailable
and label any controller fallback as self-review. Preserve any repository
rule that requires independent review. Avoid recursive delegation: workers
receive a single task, and the controller owns commits, PRs, and verification.
