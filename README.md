# Tracebind

**Traceability-as-code for AI-assisted software delivery.**
Link every requirement, decision, code change and test (whether a person or an AI tool wrote it) into one trace that a pull request can check.

> **Status: pre-alpha, specification draft (v0.1).** The trace format and JSON Schemas are published for feedback. The validator CLI runs from source but is not on PyPI yet, and the GitHub Action is not implemented; see the [roadmap](docs/roadmap.md).

---

## The problem

AI coding assistants now draft requirements, architecture decision records (ADRs), code and tests in minutes. Teams lose track of three things:

1. **Links.** Which requirement does this code implement? Which test proves it? Which decision does this change rely on?
2. **Provenance.** Was this artifact written by a person, drafted with AI help, or generated outright?
3. **Review.** Did a person actually review the AI-generated artifact before it was marked approved?

Requirements-traceability tools already exist, and newer tools add traceability or approval gates for AI-assisted work (see [Related work](#related-work)). Tracebind focuses on one part of the problem: recording **where each artifact came from and who reviewed it** as plain, checkable data next to its trace links.

## What Tracebind is

| Part | What it does | Status |
|---|---|---|
| [Trace format spec](docs/spec.md) | Plain Markdown files with YAML front matter for requirements, decisions, designs and risks, plus one-line `@trace` tags in code and tests | Draft v0.1 |
| [JSON Schemas](schema/) | Machine-readable definitions of artifact front matter and the `tracebind.yaml` config | Draft v0.1 |
| Validator CLI | `tracebind check` reports broken links, missing coverage and unreviewed AI artifacts | In development (0.2) |
| GitHub Action | Runs the check on every pull request and posts a coverage summary | Planned (0.3) |
| Agent Skill | Teaches an AI coding assistant to read and write valid trace artifacts | Planned (0.4) |

Tracebind is **tool-agnostic**. It works with any editor, any AI assistant and any language, because it only reads Markdown files and code comments that live in your repository.

## A quick look

A requirement, drafted with AI help and reviewed by a person:

```markdown
---
id: REQ-001
kind: requirement
title: A member can borrow at most 5 items at once
status: approved
provenance:
  origin: ai-assisted
  reviewed_by: "@reviewer"
  reviewed_at: "2026-12-01"
---
When a member already has 5 active loans, a new loan request is refused
with a clear message.
```

Code and tests point back to it with a one-line comment:

```python
# @trace implements REQ-001
def can_borrow(member: Member) -> bool:
    return len(member.active_loans) < MAX_ACTIVE_LOANS
```

```python
# @trace verifies REQ-001
def test_sixth_loan_is_refused():
    ...
```

The validator then reports what is missing:

```text
$ tracebind check examples/library-lending
ERROR  require-verification    REQ-002  approved requirement has no test that verifies it
ERROR  require-verification    REQ-003  approved requirement has no test that verifies it
ERROR  ai-review-gate          REQ-003  ai-generated artifact is approved without reviewed_by / reviewed_at
WARN   require-implementation  REQ-003  approved requirement is not satisfied or implemented

Coverage: 3 requirements (3 approved) | verified 1/3 (33%) | implemented 2/3 (67%) | AI artifacts reviewed 2/3 (67%)
3 errors, 1 warning
```

The full sample project is in [`examples/library-lending`](examples/library-lending), with the report it is expected to produce.

## Try it from source

Requires Python 3.9 or later. From a clone of this repository:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
tracebind check examples/library-lending
```

`tracebind check [PATH]` treats `PATH` (default: the current directory) as the repository root. It exits with `0` when there are no errors (warnings are allowed), `1` when an error is reported, and `2` when it cannot run, for example because `tracebind.yaml` is invalid.

It does not follow symbolic links, skips binary files, and rejects YAML aliases and duplicate keys in front matter.

## Design principles

- **Plain text first.** Artifacts are Markdown in the repository, reviewed in pull requests like code.
- **Humans stay accountable.** An AI-generated artifact cannot be `approved` until a named reviewer signs it off.
- **No lock-in.** No vendor API is required to read, write or check a trace.
- **Honest metrics.** Coverage numbers come from the files, not from estimates.
- **Safe by default.** The validator only reads files. It never executes code, calls a model or sends data anywhere.

## Background

Tracebind grew out of the author's own process for AI-assisted delivery, **Trace-Gated Delivery**: work moves forward only when its requirements, decisions, code, tests and human review are linked.

## Related work

Tracebind builds on ideas from established traceability tools and aims to work alongside them:

- [OpenFastTrace](https://github.com/itsallcode/openfasttrace): requirement tracing with tags in code.
- [Doorstop](https://github.com/doorstop-dev/doorstop): requirements stored as files in version control.
- [StrictDoc](https://github.com/strictdoc-project/strictdoc) and [sphinx-needs](https://github.com/useblocks/sphinx-needs): documentation-based requirements and traceability.
- [TraceLayer](https://pypi.org/project/tracelayer/): trace markers, a trace graph and policy checks designed for AI coding agents.
- [govkit](https://github.com/Accelerated-Innovation/governed-ai-delivery): spec-driven governance for AI coding agents, including an approval gate for decision records.

Tracebind's focus is a small, tool-agnostic format that combines an **origin label** (human, AI-assisted or AI-generated) with a **human review record** for each artifact, and a planned pull-request check that uses both.

## Contributing

Feedback on the specification is the most useful contribution right now. Please open an issue describing your use case, or a gap in the format. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache License 2.0](LICENSE). All examples use synthetic data.
