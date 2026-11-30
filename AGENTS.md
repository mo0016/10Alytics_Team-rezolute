# Modelling conventions

These rules apply to `backend/careloop/evidence/`, `backend/careloop/planning/`, and their scripts and tests. They do not restrict the web app, API or operations modules.

- Use plain Python and explain non-obvious assumptions.
- Keep modelling dependencies to NumPy, pandas and the standard library; use pytest for tests.
- Read source CSVs with `encoding="utf-8-sig"`. Use seed `2026` when reproducing the demo simulation.
- Derive figures from the source data or the labelled assumptions in `data/demo/thursday_case.json`.
- Run the focused check for the changed module. See the README for commands.
