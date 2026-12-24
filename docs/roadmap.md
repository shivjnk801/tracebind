# Roadmap

Each release is small, tagged and usable on its own. Dates are targets, not promises.

| Release | Scope | Done when |
|---|---|---|
| **0.1 — Spec** | Trace format, JSON Schemas, synthetic example, expected report | Spec and schemas published; example validates against the schemas |
| **0.2 — Validator** | `tracebind check` CLI (Python): parse artifacts and tags, apply all v0.1 rules, coverage report, non-zero exit on errors | The example produces `expected-report.txt` exactly; tests run without network access; installable from PyPI |
| **0.3 — Pull requests** | GitHub Action that runs the check and posts a coverage summary on each pull request, including what changed versus the base branch | Action published and used by the example repository |
| **0.4 — Agent Skill** | An Agent Skill that helps AI coding assistants write valid artifacts and `@trace` tags, and fill in provenance honestly | Skill evaluated on a published set of tasks, with results and failure cases |
| **0.5 — Interop** | Import/export with other traceability formats; JSON graph export for dashboards | At least one round-trip conversion tested |
| **1.0 — Stable** | Frozen v1 format, compatibility guarantees, documentation site | Used by external projects; breaking changes need an RFC |

## Measuring impact

Results will be published with methods and raw data:

- Validator correctness on a labeled corpus of synthetic repositories (precision and recall per rule).
- Time and effort to add Tracebind to an existing repository.
- Share of AI-generated artifacts that reach `approved` without a review record, before and after adopting the AI review gate.

Limitations and failure cases will be reported alongside the results.
