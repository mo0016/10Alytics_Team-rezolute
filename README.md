# CareLoop | Team Rezolute

## Thursday case workspace

Run the [fictional THU-001 fixture](data/demo/THU-001.md) from this repo. The case screen compares local stock, purchase and transfer options as alternatives against the same opening inventory. **Supply status** evaluates packs and arrival dates. **Projected session readiness** also considers the room, staff, capacity and budget. The handoff records a separate fact: offered, reserved or received. This slice does not place orders, record treatments or display forecast/risk estimates.

### Local setup

Requires Python 3.11+, Node 22.12+, npm, and Docker Compose. From the repo root, create a local `.env` **once** (do not overwrite an existing configuration). Keep it private; the database volume retains its initial password.

```sh
(umask 077; set -C; {
  printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 16)"
  printf 'CARELOOP_COORDINATOR_PASSWORD=%s\n' "$(openssl rand -hex 16)"
  printf 'CARELOOP_STORES_PASSWORD=%s\n' "$(openssl rand -hex 16)"
} > .env)
set -a; . ./.env; set +a
docker compose up -d --wait db
export DATABASE_URL="postgresql://careloop:${POSTGRES_PASSWORD}@127.0.0.1:${CARELOOP_DB_PORT:-55432}/careloop"
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-test.txt
.venv/bin/uvicorn --app-dir backend careloop.api.main:app --host 127.0.0.1 --port 8010
```

In a second terminal:

```sh
cd apps/web
npm ci
CARELOOP_API_URL=http://127.0.0.1:8010 npm run dev
```

Open the URL printed by Vite. The app starts at `/login` and does not load the case screen until you sign in or choose **Try demo**. The fixture is seeded on first API startup and survives restarts. Sign in with username `coordinator` (Hospital A) or `stores` (Hospital B) and the corresponding generated password in `.env`. Signing out or reloading the page returns you to `/login`. The server determines the role; never put passwords in frontend configuration. This local demo uses HTTP Basic on loopback. Use TLS and organisational authentication before exposing operational actions outside the local machine.

### Enable password-free demo access

Set `CARELOOP_DEMO_ENABLED=1` in the API environment and restart the API. **Try demo** creates a clean copy of the sample case and starts as Hospital A’s coordinator. Switch between coordinator and stores lead from the header without losing the case state. Leaving or reloading the page discards the demo login; use **Try demo** to start fresh.

Demo credentials cannot open cases outside their own sample workspace. Each workspace expires after two hours; the next allocation reclaims expired copies. The API supports up to 128 active demo workspaces per database and hides the entry button when demo access is disabled. Use this setting only for a sample deployment. Regular sign-in is unchanged.

### Demonstrate the decision

1. In **Overview**, compare ten bookings with six available packs. In **Supply options**, inspect the transfer: the Thursday 08:00 arrival covers the 09:00 session. Purchase totals USD 680; transfer totals USD 240 if the session runs.
2. As `coordinator`, change **Planned arrival** in **Transfer activity** to Friday 4 December at 08:00 WAT and save. Overview and the comparison should both show the four-pack gap. Restore Thursday, then set **Staff availability** in Overview to **Unconfirmed** and save. Supply can be ready while the session still needs information. Restore staff confirmation.
3. As `stores`, approve the on-time transfer. Approval holds the four donor packs but does not record delivery. As `coordinator`, record receipt. The transfer becomes **Received**, and the physical stock gap closes.

### Checks

With the database running and `DATABASE_URL` exported:

```sh
PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests/test_thursday_case.py
(cd apps/web && npm run build)
```

The API tests use disposable PostgreSQL schemas to exercise authorization, concurrent claims for the same batch, late delivery, missing confirmations and receipt replay.

### Modelling and demo reports

The [supply comparison](reports/option_comparison.json), [forecast evaluation](reports/forecast_evaluation.csv) and [sample forecasts](reports/sample_forecast.csv) are offline, synthetic-data outputs. The case screen still uses its own readiness rules; these reports do not approve or reserve stock.

From the repo root, using the same test dependencies as above (no database required):

```sh
.venv/bin/python -m pytest -q backend/tests/test_forecast.py backend/tests/test_pressure.py backend/tests/test_simulate.py
PYTHONPATH=backend .venv/bin/python -m careloop.planning.run_case
.venv/bin/python scripts/run_forecast_eval.py
.venv/bin/python scripts/make_sample_forecast.py
```

The last three commands regenerate the corresponding reports.

Before designing or implementing a screen, use the [CareLoop visual design guide](docs/design/index.html) and its [shared CSS tokens](docs/design/tokens.css). Open the HTML file in a browser for live component examples; no build is required.