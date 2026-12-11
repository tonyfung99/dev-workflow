# Refresh the explainer

Resolve the repo's existing `refresh-explainer` skill or instructions by
checking `.agents/skills/refresh-explainer/SKILL.md`,
`.claude/skills/refresh-explainer/SKILL.md`, and the docs map in `AGENTS.md`
(or `CLAUDE.md`). Use them for the output path, format, and citation checks.
Resolve and read the installed
[explaining-clearly](https://github.com/tonyfung99/explaining-clearly) skill
for the writing and diagram pass. Give the refresher that instruction
explicitly, or apply the writing pass in the controller if skills cannot
invoke each other. Use the updated skill's prose pass and plain-language
recap for the intended reader.

## When to refresh (Phase 6 trigger)

Refresh the explainer whenever a branch:
- adds, removes, or rewires an architecture component, service, or external provider;
- adds or changes an entry point, route group, module responsibility, or key request/job flow;
- records or supersedes a load-bearing decision; or
- breaks the repo's explainer citation check.

Citation checks only catch deleted symbols, not new undocumented behavior.
If none of the triggers apply, record a one-line skip reason in the handoff
(for example: `Explainer: skipped — internal bugfix, no module/flow/decision change`)
instead of silently omitting Phase 6.

## Steps

1. Identify the sections changed by the task. Trace affected claims through
   current entry points, code, and tests. Reuse the development verification
   record for any claim that requires runtime evidence.
2. Follow the repo's refresher for the output path, format, and checks.
   Keep the existing publication medium and precise terms, citations, and
   guarantees. Choose the scope:
   - **Targeted update (the default for a branch).** Rewrite only the
     sections the change affects, even when the repo's refresher says to
     rebuild every time. Rewrite each affected section whole from the
     current code: its prose, diagram, tables, and citations. Patching a
     sentence leaves the rest of the section stale. Also update the
     decision list and range, the module map, and "Things to know" where
     the change touches them. Then search the whole page for the names the
     change renamed, moved, or removed, and fix any other claim it made
     false. Leave the page's build stamp (commit or date) alone: it
     records the last full rebuild.
   - **Full rebuild.** Rebuild from scratch when the repo has no explainer
     yet, the user asks to regenerate it, the change affects about half of
     the sections or more, or the page's structure no longer matches the
     refresher.

   Say which scope you used, and why, in the handoff and the PR.
   When setting up a repo-local refresher for the first time, place or mirror
   it under `.agents/skills/refresh-explainer/SKILL.md` (not only
   `.claude/skills/`) and list `docs/explainer/index.html` in `AGENTS.md`.
   If a required refresher or writing guide is unavailable, report which part
   of the refresh is pending.
3. Run the repo's citation and rendering checks where provided. Review the
   rendered output when the format or layout changed. Keep one short recap
   that states what changed and what a reader needs to know.
