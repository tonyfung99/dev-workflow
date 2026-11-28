# dev-workflow

A development skill for Codex and Claude Code. It keeps small fixes quick and
uses a reviewed spec, test-first plan, and configured reviews for larger or
riskier changes.

## How a task moves through the workflow

```mermaid
flowchart TD
    A["Read the repo guide and inspect the change"]
    B{"Clear, local, reversible, and easy to check?"}
    C["Make the change in the current session"]
    D["Resolve design questions and write the spec"]
    E["Review the plan and get user approval"]
    F["Implement and review each task"]
    G["Run checks and review the diff"]
    H["Update affected docs and follow PR rules"]
    A -->|Scope and repo rules| B
    B -->|Yes, low risk| C
    B -->|No, or a risky path is affected| D
    C -->|New scope or risk| D
    C -->|Local change| G
    D -->|Spec and acceptance criteria| E
    E -->|Approved plan| F
    F -->|Implementation and tests| G
    G -->|Check results and review findings| H
```

| Path | Example | What the agent does |
| --- | --- | --- |
| **Fast** | Fix a typo in CLI help. | State the expected result, edit, run the relevant check, and review the diff. |
| **Full** | Make reservation retries safe after an interrupted write. | Read the code and ask only unresolved design questions. Agree on behavior, get the user's approval of the reviewed plan, then write the regression test before the fix. |

Both paths follow the target repo's rules, including required PR review.
If a small change exposes broader scope or risk, the agent pauses edits and
switches to the full path.

## Verification and docs

- **Verify the outcome.** Reuse the repo's tests or drive the real UI, API, or
  CLI with an executable check. For a reservation retry, assert both the
  response and that inventory moves once.
- **Keep one record.** Record the revision, scenario, command, result, and
  evidence. Reuse that record in review and the PR. A required check that
  fails or cannot run prevents the agent from reporting the change as ready.
- **Update the explainer.** Follow the repo's refresh instructions. Trace
  changed claims to current code and tests, then use
  `explaining-clearly` for the writing pass.

The [verification guide](references/verification-skills.md) explains how to
create and maintain runnable checks. The [principles index](references/pstack-principles.md)
holds the 24 pstack principles. The agent reads the ones relevant to the
decision at hand.

## Start a task or run a command

From your target repo, invoke `$dev-workflow` in Codex or `/dev-workflow` in
Claude Code. Follow it with your request or one of these commands.

| Command after the skill name | Use it to |
| --- | --- |
| `status` | See which agent handles each development and review stage. |
| `setup --session codex-only` | Route eligible stages to Codex native agents for this Codex conversation. |
| `setup --repo` | Save agent choices for this clone. |
| `create-verification-skill` | Add a repo-local verifier when an app journey lacks a runnable check. |
| `maintain-verification-skill` | Run the feature map and fix stale verifier docs or checks. |
| `refresh-explainer` | Refresh an explainer using the repo's instructions. |

See [SKILL.md](SKILL.md) for the workflow rules,
[agent routing](references/routing.md) for delegation settings, and
[Claude Code integration](references/claude-code.md) for optional Superpowers
steps and the PR review hook.
