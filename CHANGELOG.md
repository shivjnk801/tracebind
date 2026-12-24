# Changelog

Notable changes to the Tracebind trace format and validator. Until 1.0, minor
versions may introduce breaking changes; each one is listed here.

## Unreleased (0.2.0)

### Breaking changes to the trace format

- YAML aliases (`*name`) and duplicate keys are no longer allowed in artifact
  front matter or `tracebind.yaml`. To migrate, write aliased values out in
  full and remove repeated keys.
- Validators no longer follow symbolic links, including links that stay inside
  the repository. To migrate, replace linked artifacts, code files and
  `tracebind.yaml` with regular files, or point the `artifacts` and `code`
  patterns at the real location.

### Added

- `tracebind check` command: applies every v0.1 rule, prints a coverage report,
  and exits with a non-zero status when an error is reported.

### Clarified

- `stale-link` covers trace tags as well as artifact links, and does not apply
  to `supersedes` links.
- A validator must stop on an invalid `tracebind.yaml` instead of falling back
  to the default settings.

## 0.1

- First draft of the trace format, with JSON Schemas and the synthetic
  `library-lending` example.
