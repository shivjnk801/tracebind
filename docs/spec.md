# Tracebind Trace Format — v0.1 (draft)

This document defines how a repository records traceability between engineering artifacts, and how a validator checks it. The key words MUST, SHOULD and MAY are used as in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

## 1. Concepts

| Term | Meaning |
|---|---|
| **Artifact** | A Markdown file that describes one requirement, decision, design element, risk or goal. |
| **Trace tag** | A one-line comment in source code or a test that links that code to artifacts. |
| **Link** | A typed, directed relationship from one artifact (or trace tag) to another artifact. |
| **Provenance** | Who or what produced an artifact, and who reviewed it. |
| **Trace** | The graph of all artifacts, trace tags and links in a repository. |

## 2. Artifacts

### 2.1 File format

An artifact is a UTF-8 Markdown file that starts with a YAML front matter block delimited by `---` lines. The body after the front matter is free-form Markdown.

The front matter MUST validate against [`schema/artifact.schema.json`](../schema/artifact.schema.json).

A validator MUST read front matter scalars as strings before schema validation, so that an unquoted value such as `2026-12-01` is not turned into a date object by the YAML loader. Authors SHOULD still quote dates for portability with other tools.

Front matter MUST NOT contain YAML aliases (`*name`) or duplicate keys in a mapping. A validator MUST report either as a `schema` error.

### 2.2 Fields

| Field | Required | Description |
|---|---|---|
| `id` | yes | Unique identifier: an uppercase prefix, a hyphen and a number, such as `REQ-001`. |
| `kind` | yes | One of `goal`, `requirement`, `decision`, `design`, `risk`. |
| `title` | yes | One-line summary. |
| `status` | yes | One of `draft`, `proposed`, `approved`, `deprecated`, `superseded`. |
| `links` | no | List of outgoing links (section 4). |
| `provenance` | no | Origin and review record (section 5). Absent means `origin: human`. |
| `tags` | no | Free-form labels. |

### 2.3 Identifiers

- An `id` MUST match `^[A-Z][A-Z0-9]*-[0-9]+$`.
- An `id` MUST be unique within the trace.
- The prefix SHOULD match the prefix configured for the artifact's `kind` (default prefixes: `GOAL`, `REQ`, `ADR`, `DES`, `RISK`).
- An `id` MUST NOT be reused after its artifact is deleted. Mark the artifact `deprecated` or `superseded` instead.

## 3. Trace tags in code and tests

A trace tag is any line containing:

```text
@trace <relation> <ID>[, <ID> ...]
```

- `<relation>` is `implements` (production code) or `verifies` (tests).
- The tag MAY appear inside any comment syntax (`#`, `//`, `--`, `/* */`, `<!-- -->`), so it works in every language.
- A tag applies to the file it appears in. Finer granularity (function or block) is out of scope for v0.1.

Reference pattern (case-sensitive):

```text
@trace\s+(implements|verifies)\s+([A-Z][A-Z0-9]*-[0-9]+(?:\s*,\s*[A-Z][A-Z0-9]*-[0-9]+)*)
```

## 4. Links

Each entry in `links` has a relation `rel` and a target `to`.

| `rel` | From | To | Meaning |
|---|---|---|---|
| `refines` | requirement | goal or requirement | Breaks a broader item into a more specific one. |
| `satisfies` | decision, design | requirement | This decision or design meets the requirement. |
| `mitigates` | decision, design, requirement | risk | Reduces the risk. |
| `depends-on` | any | any | Cannot be completed without the target. |
| `supersedes` | any | same kind | Replaces the target, which SHOULD then be `superseded`. |
| `implements` | trace tag | requirement, design | Code that realizes the target. |
| `verifies` | trace tag | requirement | Test that checks the target. |

A link target MUST be the `id` of an artifact in the trace.

## 5. Provenance

```yaml
provenance:
  origin: ai-assisted        # human | ai-assisted | ai-generated
  tool: example-assistant    # optional, free text
  model: example-model-1     # optional, free text
  reviewed_by: "@reviewer"   # required before approval when origin is not human
  reviewed_at: "2026-12-01"    # ISO 8601 date
  notes: Edited acceptance criteria after review.   # optional
```

- `human`: written by a person without generative AI.
- `ai-assisted`: a person wrote it with AI help (suggestions, edits, partial drafts).
- `ai-generated`: an AI tool produced the substance, and a person may have edited it.

Provenance is self-reported. Tracebind checks that the record is complete and consistent, not that it is truthful.

## 6. Configuration

A repository MAY contain `tracebind.yaml` at its root. It MUST validate against [`schema/config.schema.json`](../schema/config.schema.json). The YAML restrictions in section 2.1 also apply to this file. If the file is invalid, a validator MUST stop with a non-zero status instead of falling back to the defaults. Without the file, defaults apply:

```yaml
version: "0.1"
artifacts: ["trace/**/*.md"]
code: ["src/**", "tests/**"]
rules: {}        # every rule at its default severity
```

## 7. Rules

Each rule has a default severity that the config can override with `error`, `warn` or `off`.

| Rule id | Default | Check |
|---|---|---|
| `schema` | error | Front matter validates against the artifact schema. |
| `unique-id` | error | No two artifacts share an `id`. |
| `id-prefix` | warn | The `id` prefix matches the configured prefix for its `kind`. |
| `dangling-link` | error | Every link and trace-tag target exists. |
| `require-verification` | error | Every `approved` requirement has at least one `verifies` trace tag. |
| `require-implementation` | warn | Every `approved` requirement is `satisfied` by a decision/design or has an `implements` trace tag. |
| `ai-review-gate` | error | An artifact whose `origin` is `ai-assisted` or `ai-generated` cannot be `approved` without `reviewed_by` and `reviewed_at`. |
| `stale-link` | warn | A link or trace tag points to a `deprecated` or `superseded` artifact. `supersedes` links are exempt, because their target is meant to be `superseded`. |
| `supersede-consistency` | warn | An artifact with status `superseded` is the target of some `supersedes` link. |

## 8. Coverage report

A validator SHOULD report, for the artifacts in scope:

- **Verification coverage:** approved requirements with at least one `verifies` tag ÷ approved requirements.
- **Implementation coverage:** approved requirements that are satisfied or implemented ÷ approved requirements.
- **AI review coverage:** non-human artifacts with a complete review record ÷ non-human artifacts.
- Counts of errors and warnings by rule.

A validator MUST exit with a non-zero status when any `error` is reported, so CI can block a pull request.

## 9. Security considerations

- Artifacts and code are untrusted input. A validator MUST only read files: it MUST NOT execute code, follow symbolic links, or send data over the network.
- Symbolic links are not followed even when they point inside the repository. Linked artifact and code files are skipped, and a `tracebind.yaml` that is a symbolic link MUST be rejected.
- YAML MUST be parsed with a safe loader (no arbitrary object construction). Aliases are rejected because nested aliases can expand exponentially, and duplicate keys because one value would silently replace another.
- Provenance fields MUST NOT contain prompts, secrets or personal data beyond a reviewer handle.

## 10. Versioning

The format uses semantic versioning. Until 1.0, minor versions MAY introduce breaking changes, and each will be listed in the [changelog](../CHANGELOG.md).
