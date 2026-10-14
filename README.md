# Asset Health Monitor

Predictive maintenance for rotating plant assets (pumps, compressors and fans): find a developing fault early, explain which signals moved, tell a failing sensor apart from a failing machine, and estimate the remaining useful life as a range, not a single number.

Status: **prototype on synthetic data.** Everything runs on one Windows laptop with no external service. All telemetry comes from the simulator in this repository, and every number below is measured on that simulator, not on a real plant. See [docs/status.md](docs/status.md) for what is validated and what is not.

![Plant overview](docs/screenshots/01-plant-overview.png)

## The problem

A plant runs hundreds of pumps, compressors and fans. Fixed vibration limits fire late (a bearing is already damaged when it crosses ISO alarm levels) or constantly (a pump at full load vibrates more than at half load, so one limit cannot fit both). Most nuisance alarms are not machine problems at all: a stuck transmitter, a drifting pressure sensor or a gap in the historian looks like an anomaly to a naive model and sends a mechanic to a healthy machine. And a planner needs "how long have we got", with honest uncertainty, to decide between the next shutdown and an emergency stop.

## What it does

- **Simulates a plant** of 24 pumps, compressors and fans in 6 areas (cooling water, boiler feed water, process air, flue gas, product transfer, raw water and utilities). Load follows a production schedule, duty and standby rotation, batches, variable-speed drives on load or on weather, fan staging, start-ups and trips. It injects machine faults (bearing wear to failure, cavitation, misalignment), sensor faults (stuck, flatline, drift, spikes) and measurement artefacts (noise, quantisation, gaps, clock jitter, late and duplicated delivery), and keeps the ground truth
- **Ingests** history in batches over HTTP and live telemetry through an asyncio streaming consumer that handles out-of-order, late and duplicated messages, into a Parquet lake partitioned by day and queried with DuckDB
- **Checks sensor health before asset health**: gaps, stuck values, flatlines at a rail, spikes and drift (judged against what the other signals predict), so a failing instrument is masked and routed to instrumentation instead of paging a mechanic
- **Learns normal per asset and per operating regime**: load bands by k-means on load features, transients and settling handled separately, unseen operating points flagged as novel instead of scored
- **Detects anomalies** with an Isolation Forest and a PCA monitor (prediction error plus Hotelling's T-squared) per regime, with limits set per asset by peaks over threshold (a generalised Pareto tail) for a target false-alert rate, and per-signal contributions that explain each score
- **Runs an alert lifecycle**: open after persistence, escalate, clear with hysteresis, one alert per episode, acknowledge and resolve with a technician verdict, precision tracked by week and model version, and retraining on a baseline that the verdicts clean up
- **Estimates remaining useful life** from a load-corrected health indicator: degradation onset by CUSUM, an exponential fit with a block bootstrap, and a P10 to P90 range of hours until the vibration limit
- **Evaluates itself** on fresh synthetic plants and run-to-failure units against the ground truth: event-based precision, recall and lead time, false alerts per asset-day, sensor-fault rejection, remaining-life RMSE and prognostic horizon
- **Shows it** in a dashboard: plant overview grid, asset detail (signals, anomaly index, regime shading, contributions), alert inbox with feedback, sensor health matrix, remaining-life chart with its uncertainty band, and the evaluation report. Work orders export as CSV

## Synthetic results

Measured by `npm run evaluate` on three synthetic plants that the demo does not use (seeds 101, 202 and 303; 24 assets each over 49 days, the first 21 days for training, 2,016 monitored asset-days after training) and on 20 synthetic run-to-failure units. These numbers describe the simulator in this repository, not a real plant.

| Measure | Result |
| --- | --- |
| Machine faults detected (bearing wear, cavitation, misalignment) | 18 of 18 |
| Machine alerts that matched an injected fault (precision) | 18 of 33 (54.5%) |
| False machine alerts per monitored asset-day | 0.0074, against a configured target of 0.02 |
| Median lead time before a bearing reached its vibration limit | 125.8 h, over the 4 bearing faults that reached it |
| Injected sensor faults that raised no machine alert | 20 of 21 |
| Sensor faults identified on the right signal | 20 of 21 |
| Remaining-life RMSE over 1,286 estimates | 36.7 h (63.2 h before half the life is used, 4.5 h in the last quarter) |
| True remaining life inside the P10 to P90 range | 44.2%, so the range is too narrow |
| Mean prognostic horizon (alpha 0.1) | 132.8 h, 49.9% of the life |

The full report is [docs/results/evaluation-synthetic.md](docs/results/evaluation-synthetic.md) (JSON beside it), and the dashboard's Report page shows it.

## Screens

Captured from the running dashboard on the synthetic demo plant at 1440 by 900 (`npm run screenshots`).

| Screen | Shows |
| --- | --- |
| [Plant overview](docs/screenshots/01-plant-overview.png) | Every asset as a tile: state with shape and label, a 72-hour anomaly sparkline over the learned-normal band, remaining-life range, sensor issues |
| [Asset detail](docs/screenshots/02-asset-detail.png) | F-401A with a developing bearing fault: anomaly index with regime ribbon and limit, the signals behind it, contributions, remaining life and sensor status |
| [Alert inbox](docs/screenshots/03-alert-inbox.png) | Machine alerts and sensor advisories with their teams, the alert timeline (cleared, active again, escalated) and the verdict form |
| [Remaining life](docs/screenshots/04-remaining-life.png) | Health indicator since onset, the P10 to P90 projection band, the limit and the spread of projected crossings |
| [Sensor health](docs/screenshots/05-sensor-health.png) | Every instrument's status and coverage, and the advisories routed to instrumentation |

## Architecture

```
simulator/plant_sim -> batch and stream ingestion -> Parquet lake (DuckDB)
                    -> per-asset processor: sensor health -> features -> regime -> detectors -> alerts -> remaining life
                    -> DuckDB warehouse and per-asset runtime -> FastAPI -> React dashboard
```

| Path | What | Stack |
| --- | --- | --- |
| `simulator/` | Synthetic plant, faults, artefacts, ground truth, run-to-failure units | Python 3.12, NumPy |
| `pipeline/` | Ingestion, storage, sensor health, features, regimes, detection, alerts, remaining life, evaluation | NumPy, SciPy, scikit-learn, DuckDB, Parquet, Pydantic |
| `api/` | HTTP API and the server for the built dashboard | FastAPI, Uvicorn |
| `web/` | Dashboard | React 19, TypeScript, Vite, TanStack Query |

[docs/architecture.md](docs/architecture.md) explains the data flow, state handling and the reasons behind each choice. [docs/design-system.md](docs/design-system.md) describes the Industrial clarity design system, [docs/mqtt-contract.md](docs/mqtt-contract.md) the telemetry contract.

## Run it on Windows

Requirements: [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you), Node.js 20.19 or newer, and Chrome only for the screenshot script. Nothing else, and no API key.

```powershell
npm run setup        # uv sync (Python 3.12 workspace) and npm install for the dashboard
npm run demo         # simulate 49 days of the demo plant, ingest, train, process, stream the last day (about 4 minutes)
npm run build        # production build of the dashboard into web/dist
npm run api          # http://127.0.0.1:8000 serves the API and the dashboard
```

Open http://127.0.0.1:8000. For dashboard development, run `npm run web` beside the API and open http://127.0.0.1:5173.

The same steps with uv and npm directly:

```powershell
uv sync
npm --prefix web install
uv run asset-health build
npm --prefix web run build
uv run uvicorn health_api.main:app --host 127.0.0.1 --port 8000
```

Tests run offline with no Docker, GPU or API key:

```powershell
npm test                      # or: uv run pytest, then npm --prefix web run test
npm run check                 # or: uv run ruff check simulator pipeline api, uv run mypy, npm --prefix web run lint
```

Other commands (each also a `make` target, `make help` lists them):

| Command | Does |
| --- | --- |
| `npm run evaluate` | Synthetic evaluation, writes `docs/results/evaluation-synthetic.json` and `.md` (about 14 minutes on the development laptop) |
| `npm run retrain -- P-101A` | Retrain one asset on the baseline its technician verdicts allow (stop the API first) |
| `npm test` | Every test suite: Python (simulator, pipeline, API) and the dashboard |
| `npm run check` | Ruff, Biome, mypy strict and the TypeScript check |
| `npm run ci` | What CI runs: check, tests and build |
| `npm run screenshots` | Capture the dashboard into `docs/screenshots/` from a running API, with Chrome |
| `npm run compose:check` | Validate `docker-compose.yml` without starting anything |

Settings come from environment variables; `.env.example` lists them with placeholders. `GET /health` returns the status and the product version (`package.json`), which every log line also carries.

A `Dockerfile` and `docker-compose.yml` are included for a containerised run (`docker compose build`, `docker compose --profile demo run --rm demo`, then `docker compose up api`). They are validated with `docker compose config`, but no image has been built or run as part of this prototype.

## API

| Method and path | Returns |
| --- | --- |
| `GET /health` | Status, service, version, warehouse state and data time |
| `GET /api/plant` | Every asset with state, anomaly sparkline, sensor issues and remaining life |
| `GET /api/assets/{id}`, `/windows`, `/signals`, `/rul` | Asset profile and model card; window scores with regimes and contributions; bucketed signals; remaining-life estimate and history |
| `POST /api/assets/{id}/retrain` | Retrain from the feedback-filtered baseline |
| `GET /api/alerts`, `GET /api/alerts/{id}` | Alert inbox with filters; one alert with its evidence and timeline |
| `POST /api/alerts/{id}/acknowledge`, `/resolve` | Technician actions; a resolve carries a verdict and finding |
| `GET /api/feedback/precision` | Alert precision by week and by model version |
| `GET /api/sensors` | Sensor health matrix |
| `GET /api/report` | The synthetic evaluation report |
| `GET /api/work-orders.csv` | Machine alerts as work-order rows |
| `POST /api/ingest/batch` | Batch ingestion of readings |

Errors always have the shape `{"error": {"code", "message", "details", "request_id"}}`.

## Honest status

This is a working prototype, not a validated product. It has never seen data from a real machine: the simulator encodes textbook physics and fault signatures, so the results show that the method works on data shaped the way the simulator shapes it. Remaining-life ranges are too narrow (the true value fell inside the P10 to P90 range for 44% of estimates, where 80% is the aim), and 15 of the 33 machine alerts on the evaluation plants matched no injected fault. In one plant, 11 of its 13 false alerts came while the plant ran at 90% rate, a level that filled about 4% of the training days, which points at operating points rare in training. The MQTT adapter, authentication and multi-site support are not built. [docs/status.md](docs/status.md) lists what is implemented, how it is tested, what is not validated and the known limits.
