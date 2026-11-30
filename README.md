# CareLoop | Team Rezolute

## Thursday case workspace

Run the [fictional THU-001 fixture](data/demo/THU-001.md) from this repo. The case screen compares local stock, purchase and transfer options as alternatives against the same opening inventory. **Supply status** evaluates packs and arrival dates. **Projected session readiness** also considers the room, staff, capacity and budget. The handoff records a separate fact: offered, reserved or received. Recovery insights shows historical analysis and dated forecasts for the synthetic dataset. Supply options shows the fixed Thursday cost and expiry comparison separately from live readiness. The app does not place orders or record completed treatments.

### Deploy the sample workspace on Vercel

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fmo0016%2F10Alytics_Team-rezolute&project-name=careloop-demo&repository-name=careloop-demo&stores=%5B%7B%22type%22%3A%22integration%22%2C%22integrationSlug%22%3A%22neon%22%2C%22productSlug%22%3A%22neon%22%2C%22protocol%22%3A%22storage%22%2C%22allowConnectExistingProduct%22%3Afalse%7D%5D)

Use the button once this version is on GitHub. Sign in to Vercel, choose your Git account for the copy, then create a **new Neon database** and select **Free**. Vercel supplies `DATABASE_URL`. Keep the project at the repo root; the configuration builds the frontend and serves it with FastAPI on one domain. No folder, build command or shared password is needed.

After deploy, open `/login` and click **Try demo**. Each visitor gets an isolated copy of the sample case. The hosted entrypoint enables demo mode by default; this setup is for fictional records only. Leave the coordinator and stores password variables unset for a public demo. Never upload a local `.env` or reuse a hospital database.

If the database step was skipped, connect a new Neon database from **Storage**, then redeploy. The hosted app cannot create or reserve demo stock without PostgreSQL. Vercel hosting limits are separate from the Neon plan.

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

### Run the packaged demo

With the local setup and database running, build the web assets and serve them from the API origin. Use an unused port if the development API is already running.

```sh
(cd apps/web && npm run build)
CARELOOP_WEB_DIST="$PWD/apps/web/dist" CARELOOP_DEMO_ENABLED=1 \
  .venv/bin/uvicorn --app-dir backend careloop.api.main:app --host 127.0.0.1 --port 8010
```

Open `http://127.0.0.1:8010/login`. No Vite server is needed. Keep the tracked evidence files and the board report alongside `backend/` when packaging. Restart the API if you regenerate the forecast artifacts. For a public demo, use a separate sample database, TLS and the same-origin `/login`, `/assets` and `/api` routes. Do not load hospital records into the demo deployment.

### Demonstrate the decision

See the [recorded walkthrough](reports/CareLoop_Demo.mp4) for the packaged workflow.

1. At `/login`, choose **Try demo**. Open **Recovery insights**. Explain the UK–EU wait gap, then show the historical **2025 Q1** outlook and its latest-value baseline. Regional signals prompt investigation; they do not determine local orders. The board report is linked on the page.
2. Choose **Open session case**. Show ten bookings, six usable packs and the four-pack gap. In **Supply options**, the fixed Thursday comparison shows USD 440 lower projected cost and four fewer packs projected to expire with an on-time transfer. These are not recorded savings or waste outcomes.
3. Change **Planned arrival** in **Transfer activity** from Thursday 3 December at 08:00 WAT to Friday 4 December at 08:00. Save and show the live four-pack shortage; the fixed Thursday comparison stays the same. Restore Thursday.
4. Switch to **Stores lead** and approve the transfer. Show **Reserved**, not **Received**. Switch back to **Coordinator**, record receipt, and show the physical gap close. In a separate tab, **Try demo** should start a new case with no reservation.

### Checks

With the database running and `DATABASE_URL` exported:

```sh
PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests/test_recovery.py backend/tests/test_thursday_case.py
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