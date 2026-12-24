# Security policy

## Supported versions

Tracebind is pre-release. Only the latest commit on the default branch receives fixes.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub's
**Security → Report a vulnerability** form on this repository. Do not open a public issue.

Include the affected version or commit, steps to reproduce, and the impact you expect.
You can expect an acknowledgement within 7 days.

## Security design

- The validator only reads files in the repository. It does not execute code, call AI
  models or make network requests.
- YAML is parsed with a safe loader.
- Artifact and code files are treated as untrusted input.
- Examples use synthetic data only. Never commit credentials, customer data or
  confidential material to a trace.
