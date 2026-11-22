# Contributing

Useful contributions:

- Log adapters: turn the traces of a common agent framework or tool gateway into the event format
  in docs/format.md, with a synthetic fixture.
- New checks that answer a specific line of the OCC framework or another public supervisory
  source, with the quote and the link, and a test.
- Corrections to the tier conditions, with the passage of the framework that supports them.

Code changes:

- `ruff check .`, `ruff format --check .`, `python scripts/check.py`, `mypy` and `pytest -q` must pass.
- Standard library only at runtime. No network calls.
- Every finding code goes in `src/agentoversight/codes.py` and `docs/codes.md`; a test enforces it.
- Synthetic data only in tests and examples. Never commit a real log, prompt, customer or account.
- No check may rate a person. Reviewer findings describe what the log shows.
