# 0002: Phase 6 updates the affected explainer sections, not the whole page

Date: 2026-12-11 · Status: accepted

## Context

The `refresh-explainer` skill rebuilt `docs/explainer/index.html` from scratch
for every change, because patched pages keep stale parts. On a CI-only change in
`alisa-studio/alisa` (D205, PR 292), a full rebuild of a 48 KB, nine-section page
would have held up a PR that unblocked every other PR's CI. Only one section, one
diagram and the decision list described what changed.

## Decision

A branch's Phase 6 refresh rewrites only the sections the change affects, each
one whole from the current code, then searches the page for the names it changed
(`references/explainer.md` step 2). A full rebuild runs for a first build, on
request, when about half the sections or more are affected, or when the page's
structure no longer matches the refresher. The handoff and the PR name the scope
used. This holds even where a repo's own refresher says to rebuild every time.

## Alternatives rejected

- **Always rebuild from scratch**: correct, but its cost grows with the page, not
  with the change, so small changes skip the refresh or wait on it.
- **Patch the sentences that are wrong**: fast, but leaves the rest of the section
  stale. This is how pages drift, and the reason the rebuild rule existed.

## Consequences

Small changes refresh the explainer in minutes. Sections no change touches can
drift from the code over time. The citation check catches deleted symbols, not
claims that became false. Revisit this if a full rebuild finds many errors in
sections that targeted updates left alone. Then add a periodic full rebuild.
