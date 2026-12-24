# Contributing to Tracebind

Thank you for your interest. The specification is still a draft, so the most
valuable contributions are:

1. **Use cases.** Open an issue describing how your team links requirements, decisions,
   code and tests today, and where AI-generated artifacts make that harder.
2. **Spec feedback.** Point out ambiguities, missing link types or rules that would not
   work in your repository.
3. **Examples.** Synthetic sample projects in other languages or domains.

## Running the tests

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest
```

## Ground rules

- Use synthetic data only. Do not submit proprietary code, customer data or material
  from your employer or clients.
- Keep changes small and explain the problem they solve.
- Changes to `docs/spec.md` or `schema/` must keep the example project valid, or
  update it in the same pull request.
- By contributing you agree that your contribution is licensed under the
  Apache License 2.0.
