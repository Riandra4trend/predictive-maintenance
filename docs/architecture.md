# Architecture

Asset Health Monitor is one Python pipeline with two entry points (batch ingestion and a streaming consumer), a FastAPI service over the stored results, and a React dashboard. A synthetic plant simulator stands in for the field: it produces the telemetry, and it also knows the ground truth (which faults happened and when), which the evaluation needs and a real plant cannot give.

```
 simulator/plant_sim                    pipeline/asset_health                                   api/health_api      web/
 -------------------                    ---------------------                                   --------------      ----
 24 assets, regimes,      batch  ---->  ingest/batch ----+                                      FastAPI             React
 machine faults,          (backfill)                     v                                      /api/plant          overview
 sensor faults,                         storage/lake: Parquet, day partitions (DuckDB)  <-----  /api/assets/...     asset detail
 artefacts, truth         stream ---->  ingest/stream (asyncio) -> buffer -> closed window      /api/alerts/...     alert inbox
                          (MQTT shape)                   |                                      /api/sensors        sensor health
                                                         v                                      /api/report         remaining life
                                        processing/processor (per asset, stateful)              /health             report
                                          quality -> features -> regimes -> detectors ->
                                          alerts -> remaining life
                                                         |
                                                         v
                                        storage/warehouse: DuckDB file  -------------------->  reads
                                        service/runtime: one pickled processor per asset  <--  technician actions
```

## Components

| Path | Role |
| --- | --- |
| `simulator/plant_sim` | The synthetic plant: asset catalogue, plant operation, physics, faults, telemetry artefacts and ground truth |
| `pipeline/asset_health/ingest` | `batch.py` validates and stores a batch of readings; `stream.py` is the asyncio consumer with a broker adapter; `buffer.py` assigns samples to windows |
| `pipeline/asset_health/storage` | `lake.py` is the raw reading store; `warehouse.py` and the `*_repo.py` modules hold everything derived |
| `pipeline/asset_health/features` | `grid.py` puts samples on a one-minute grid in 30-minute windows; `extract.py` computes the 11 window features |
| `pipeline/asset_health/quality` | Sensor health: stuck, flatline, gap, spikes and drift per signal, decided before anything is scored |
| `pipeline/asset_health/processing` | `training.py` fits an asset's model; `sequence.py` carries the state that crosses windows; `processor.py` runs one asset end to end |
| `pipeline/asset_health/detection` | Regime clustering, the Isolation Forest and PCA monitor per regime, POT thresholds and scoring with contributions |
| `pipeline/asset_health/alerts` | The machine and sensor alert engines, the alert lifecycle and the technician feedback rules |
| `pipeline/asset_health/rul` | Health indicator, onset detection, the exponential fit with bootstrap and the per-asset tracker |
| `pipeline/asset_health/evaluation` | Event matching, remaining-life metrics, the runner and the report writer |
| `pipeline/asset_health/service` | Data paths, runtime persistence and locks, technician actions, retraining and ingestion for the API |
| `pipeline/asset_health/demo` | Builds the demo plant end to end and records synthetic technician verdicts |
| `api/health_api` | FastAPI app: routes, response views, the error envelope and request ids; serves the built dashboard too |
| `web/src` | Vite, React and TypeScript dashboard on the Industrial clarity tokens |

## Data flow

1. **Ingest.** Readings arrive as a batch (`POST /api/ingest/batch`, or the demo backfill) or as a stream of single-sample messages (see `docs/mqtt-contract.md`). Both validate each reading against the contract in `contracts.py`, drop bad-quality samples from scoring, and append to the lake
2. **Store raw.** The lake is Parquet partitioned by UTC day (`data/lake/readings/day=YYYY-MM-DD/part_<uuid>.parquet`), written and read with DuckDB. Every batch appends new files, so history is never rewritten. Duplicates from at-least-once delivery are dropped on read by keeping the latest ingestion of each (asset, signal, time stamp)
3. **Window.** Samples are snapped to a 60-second grid and grouped into 30-minute windows aligned to UTC, giving an array of windows by signals by slots. The streaming buffer assigns a sample to a window by the same snapped time, and closes a window once the watermark (the newest event time minus 10 minutes of allowed lateness) passes its end, so batch and stream build identical windows
4. **Sensor health first.** Each signal in each window is checked for gaps, stuck values, flatlines at an instrument rail, spikes and drift. Drift needs witnesses: the motor current predicts what bearing temperature, discharge pressure and flow should read, and one of them departing alone from that prediction for 6 hours while the other signals stay normal is drift, not a machine change. A suspect signal is masked out of everything downstream and raises an advisory sensor alert routed to instrumentation
5. **Features.** Eleven features per window from the healthy signals: vibration mean, detrended spread and 90th percentile; bearing temperature rise over ambient and its slope; motor current mean and spread (normalised by rated current); discharge pressure mean and spread; flow mean and spread (normalised by rated flow)
6. **Regime.** A window is STOPPED, a start-up or load-step TRANSIENT, SETTLING after one, or running steady in one of up to three load bands learned by k-means on load features (the number of bands picked by silhouette). A steady window at a load the asset never ran at in training is NOVEL and is not scored, because no healthy baseline exists for it
7. **Score.** Each band has its own robust scaler, an Isolation Forest and a PCA monitor (squared prediction error for broken relationships between signals plus Hotelling's T-squared for moves along normal directions). When a signal is masked, the PCA monitor is refit for that mask pattern and the forest's missing features are filled with their conditional expectation, so a missing sensor does not look anomalous by itself
8. **Threshold.** Each detector's limit comes from peaks over threshold: a generalised Pareto tail fitted to declustered out-of-fold training scores per asset, solved for a false-alert budget of 0.02 per asset-day. Each score becomes an index that is 0 at the median healthy score and 1 at the limit; the window's anomaly index is the larger of the two
9. **Explain.** Contributions per signal follow the detector that fired: residual and score-space shares from the PCA monitor, or standardised deviations for the forest
10. **Alert.** A machine alert opens after 2 consecutive windows at or above 1, escalates to alarm at 2 or more for 2 windows (or when the remaining life's P10 falls under 72 hours), and clears after 4 windows below 0.8. A recurrence within 72 hours of the clear reactivates the same alert rather than opening a duplicate; after a longer quiet spell it is a new episode with its own alert, so an old alert nobody closed cannot swallow a new fault. Condition (active, cleared) is kept apart from workflow (new, acknowledged, resolved), and a resolve records a verdict: confirmed fault, false alarm or sensor fault
11. **Remaining life.** A health indicator (vibration corrected for load through the asset's own healthy current-to-vibration relationship) is watched by a CUSUM for the onset of degradation. After onset, the tracker fits `a + theta * exp(beta * t)` in running hours by Levenberg-Marquardt every 3 hours, bootstraps it with moving blocks (200 draws) and reports the P10, P50 and P90 hours until the indicator crosses the asset's vibration limit, or a status saying why it cannot (no trend, poor fit, beyond horizon)
12. **Persist and serve.** Windows, alerts with their events, remaining-life estimates and model cards go to the DuckDB warehouse. Each asset's processor (model plus carried state) is pickled to `data/runtime/<asset>.joblib`, so a restart or a new batch continues where it left off

## State and concurrency

- The processor carries everything that crosses windows: stuck runs, spike memory, drift latches and witness memory, the last regime and load, settling counters, open alerts and the health history. The batch path hands it many windows at once and the stream one at a time; the stateful steps walk windows in order from the same state, so both give the same result (tested in `pipeline/tests/test_ingest.py`)
- The API owns the warehouse file. DuckDB allows one writing process, so the API keeps one connection and runs statements under a lock. Technician actions and ingestion load an asset's runtime under a per-asset lock, apply the change to the same alert objects the engine uses, then save both the runtime and the warehouse rows. A resolve while the condition is still active therefore suppresses a duplicate on the next window
- Retraining (`POST /api/assets/{id}/retrain`, `asset-health retrain`) refits from the lake on a baseline filtered by feedback: windows inside confirmed faults, sensor faults and unresolved alerts are excluded; windows inside a false alarm are admitted back once 7 days have passed without a confirmed fault. The processor adopts the new model and keeps its carried state

## Evaluation

`asset-health evaluate` simulates fresh plants with other seeds than the demo, trains each asset on the first 21 days, warms the processor up from the start and scores the rest against the simulator's ground truth. It reports event-based precision, recall and lead time for machine faults; false machine alerts per monitored asset-day after the training period; the sensor-fault rejection rate (the share of injected sensor faults during which, plus a day, no machine alert opened on that asset); and the share of sensor faults identified by a sensor alert on the right signal. Separately it simulates run-to-failure units and reports remaining-life RMSE, interval coverage and the prognostic horizon. The report is written to `docs/results/evaluation-synthetic.json`, and the dashboard's Report page shows it.

## Cross-cutting rules

- **Version.** The root `package.json` version is the product version. The Python services read it at start-up, the web build embeds it, every service serves it at `GET /health`, and every log line carries it
- **Logging.** JSON lines on stdout with time, level, service, version, environment, logger and message; technician names and notes are redacted. The web logger is the only place that writes to the browser console
- **Errors.** Domain errors are typed (`pipeline/asset_health/errors.py`) and mapped once, in `api/health_api/errors.py`, to `{"error": {"code", "message", "details", "request_id"}}` with the matching HTTP status. Unknown errors become a 500 with no internals in the body, and the request id ties the response to the log line
- **Copy.** Every user-facing sentence lives in a constants module: `web/src/messages/<feature>/message.ts` for the dashboard and `api/health_api/messages.py` for the API

## Choices and their reasons

- **PCA monitor instead of an autoencoder.** The brief allowed either. A linear monitor with SPE and T-squared trains on a CPU with no deep learning runtime in the container, refits per mask pattern cheaply, and decomposes exactly into per-feature contributions. An autoencoder would mainly add value for strongly non-linear relationships, which the regime split already absorbs
- **Per-asset thresholds from extreme value theory.** A fixed percentile either floods noisy assets or misses quiet ones. Fitting the tail per asset and solving for a target false-alert rate makes the limit mean the same thing on every asset
- **Sensor health before asset health.** A failed or drifting instrument is a common source of false machine alarms. Deciding sensor status first, masking the suspect signal, and routing its alert to instrumentation is what keeps a stuck transmitter from paging a mechanic
- **DuckDB for both stores.** One embedded engine for the Parquet lake and the warehouse keeps the prototype to a single process with no database server, and DuckDB reads the same Parquet layout from object storage, which keeps that move open
- **One processor for both paths.** Batch backfill and live streaming share the processor and its carried state, so there is no second implementation to drift apart
