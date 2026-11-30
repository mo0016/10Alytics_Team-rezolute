# Rules for the coding agent
- Plain, beginner-readable Python with a short comment above every step.
- Only numpy, pandas, pytest and the standard library.
- Never change files I didn't mention. Run `PYTHONPATH=backend pytest -q` after each task and fix failures.
- Read the CSV with encoding="utf-8-sig". Use random seed 2026 for anything random.
- All numbers must come from the data or from data/demo/thursday_case.json. Never invent values.
