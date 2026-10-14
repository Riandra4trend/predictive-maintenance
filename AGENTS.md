# Asset Health Monitor

Predictive maintenance for rotating plant assets (pumps, compressors, fans). A synthetic process plant produces regime-dependent telemetry with machine and sensor faults; a Python pipeline ingests it in batch and as a stream into a day-partitioned Parquet lake and a DuckDB warehouse, separates sensor health from asset health, learns normal behaviour per asset and operating regime, sets alert limits by extreme value theory, runs an alert lifecycle with technician feedback, and estimates remaining useful life as a range. A FastAPI service and a React dashboard sit on top. It is a prototype on synthetic data; `docs/status.md` says what is and is not validated.

| Path | What | Stack |
| --- | --- | --- |
| `simulator/plant_sim/` | Synthetic plant: catalogue, ambient weather, duty schedules, physics, machine faults, sensor faults, measurement artefacts, scenarios, run-to-failure units, telemetry messages | Python 3.12, NumPy, Pydantic |
| `pipeline/asset_health/` | Engine: `features/` grid and window features, `quality/` sensor health rules, redundancy, rest and drift checks, `detection/` regimes, detectors, POT limits, calibration, scoring, `alerts/` lifecycle, engines and feedback, `rul/` health indicator, exponential fit and tracker, `processing/` the per-asset processor, `storage/` lake and warehouse, `ingest/` batch and asyncio stream, `service/` composition, `evaluation/` synthetic metrics, `demo/` simulator adapter and demo build | NumPy, SciPy, scikit-learn, DuckDB, Parquet, Pydantic, joblib |
| `api/health_api/` | HTTP API: plant overview, asset detail and series, alerts with acknowledge and resolve, precision, sensor matrix, evaluation report, batch ingestion, retraining, work-order CSV; serves the built web app | FastAPI, Uvicorn |
| `web/` | Dashboard: plant overview, asset detail, alert inbox, sensor health, remaining life, model report | React 19, TypeScript, Vite, TanStack Query, react-router, ts-pattern, ts-belt, Vitest, Biome |
| `docs/` | Architecture, design system, status, MQTT contract, TypeScript conventions, screenshots, synthetic results | Markdown, JSON |

## Read this before you write

| Before | Read |
| --- | --- |
| Any `.ts` or `.tsx`, including a one-line change | `docs/conventions/typescript.md`, the standard's full ruleset adapted to this dashboard |
| A change to detection, limits, sensor checks or remaining life | `docs/architecture.md`, then the module docstrings; rerun `npm run evaluate` and update `docs/status.md` when the synthetic numbers move |
| Anything that crosses a process boundary (telemetry, readings, the HTTP API) | `docs/mqtt-contract.md`, `pipeline/asset_health/contracts.py` and `api/health_api/schemas.py` |
| An endpoint or an error code | `api/health_api/errors.py` and `api/health_api/messages.py` |
| Colours, type, spacing or a new component | `docs/design-system.md` and `web/src/styles/tokens.css` |

## TypeScript rules (from the standard)

- Components are `const X: FC<TProps> = (props): ReactElement =>`, props read as `props.x`, never destructured in the parameter list; the two generic components (`Segmented`, `ViewState`) are typed arrow functions because `FC` cannot carry a type parameter
- Arrow functions only; every function declares its return type
- No plain strings: user-facing copy lives in `web/src/messages/<feature>/message.ts` as `SCREAMING_SNAKE` `as const` objects; domain keys, API paths, routes and query keys live in `web/src/shared/`
- `T` prefix for types, `I` for interfaces, `E` for enums and error classes (`EApiError`)
- `ts-pattern` instead of `if`/`else` chains, `switch` and nested ternaries; `@mobily/ts-belt` (`A`, `D`, `G`) instead of native array and object methods
- Files stay under 200 lines; data and logic live in `_hooks/` and `lib/`, components render; page hooks return a `TView` union that `ViewState` renders
- No comments in TypeScript; Biome formats and lints (`npm run lint:web`)
- Log through `web/src/lib/logger.ts`, never `console` directly

## Python rules

- Type hints everywhere (`mypy --strict` passes), Pydantic at boundaries (`contracts.py`, `schemas.py`), small modules, `ruff` clean
- No `print` in application code: log through `asset_health.logs` with values in `extra=` fields
- User-facing copy the API sends lives in `api/health_api/messages.py`
- Expected failures are typed errors (`asset_health.errors`, `health_api.errors`), mapped once at the HTTP boundary to `{"error": {"code", "message", "details", "request_id"}}`; a client never receives exception text
- The batch path and the streaming path share one `AssetProcessor`; a change to either must keep `pipeline/tests/test_ingest.py::test_streaming_and_batch_paths_produce_the_same_windows` green

## Logging and version

- One JSON object per line with `ts`, `level`, `service`, `version`, `env`, `logger`, `msg` and the request id; secrets, contact details, technician names and notes are redacted (`pipeline/asset_health/logs.py`, `web/src/lib/logger.ts`)
- The root `package.json` holds the single product version; Python reads it through `asset_health.version`, the web build through Vite's `define`, and both the API and the web dev server serve it at `GET /health`
- Every change bumps that version in the same commit: patch for a fix, chore or docs change, minor for a feature, major for a breaking change

## Data must be synthetic and labelled

Every person, company, plant and ID in fixtures and in the demo plant is fictional, and technicians appear as a fictional first name and an initial (for example `Sari W.`). Indonesian context is welcome: the demo plant is a fictional site placed in Karawang and reports weeks in WIB. Every number the dashboard shows comes from the simulated plant, and every evaluation number is labelled synthetic. No real customer, site or result is named or implied.

## No em dashes

The em dash (U+2014) and the en dash (U+2013) are not used anywhere in this repository: not in code, comments, docs, UI copy, test names or fixtures. Rewrite the sentence with a comma, a colon, a semicolon, parentheses or a full stop. `pipeline/tests/test_repository_text.py` enforces it.

## List items do not end with a full stop

A bullet or numbered item carries no closing full stop, even when it is a full sentence. The same test enforces it for Markdown.

## Commands

Every command is reachable through `make` (`make help`), and each target delegates to the npm script of the same purpose in the root `package.json`, so on Windows without make use `npm run <name>`: `setup`, `test`, `lint`, `typecheck`, `check`, `build`, `ci`, `demo`, `evaluate`, `retrain`, `api`, `web`, `screenshots`, `compose:check`. Tests run offline once dependencies are installed, with no Docker, GPU or API key. Stop the API before `npm run demo`, which rebuilds `data/`.

## Commits and pull requests

Branch off `main`, keep the branch short-lived, and squash-merge once CI is green. Fill `.github/PULL_REQUEST_TEMPLATE.md` section by section. Commits are authored by the account that owns the work, and commits and pull requests carry no AI attribution of any kind.

## Where these rules live

This file is the single source of truth for agent instructions and is vendor-neutral. `CLAUDE.md` is a one-line stub that imports it (`@AGENTS.md`). Edit this file, never the stub.
