# Example: library lending (synthetic)

A tiny, made-up community-library app used to demonstrate the Tracebind format.
All names and data are synthetic.

| Artifact | Kind | Origin | Status | Implemented | Verified |
|---|---|---|---|---|---|
| GOAL-001 | goal | human | approved | n/a | n/a |
| REQ-001 | requirement | ai-assisted, reviewed | approved | yes | yes |
| REQ-002 | requirement | human | approved | yes | **no** |
| REQ-003 | requirement | ai-generated, **not reviewed** | approved | **no** | **no** |
| ADR-001 | decision | ai-generated, reviewed | approved | n/a | n/a |

The gaps are intentional. [`expected-report.txt`](expected-report.txt) shows what
the validator is expected to report once it is implemented.

Run the example tests with:

```bash
cd examples/library-lending
PYTHONPATH=src python -m pytest tests
```
