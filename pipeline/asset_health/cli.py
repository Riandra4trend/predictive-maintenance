"""Command line: build the demo plant, run the synthetic evaluation, or retrain an asset from feedback.

asset-health build                      simulate, ingest, train and process the demo plant into data/
asset-health evaluate                   score the pipeline on synthetic plants and run-to-failure units
asset-health retrain --asset P-101A     refit one asset on the baseline its technician verdicts allow
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

from .config import PipelineConfig
from .logs import configure_logging
from .service.paths import REPORT_PATH, DataPaths

SERVICE = "asset-health-pipeline"
log = logging.getLogger("asset_health.cli")


def _build(arguments: argparse.Namespace) -> None:
    from plant_sim.scenario import demo_scenario

    from .demo.build import build_demo

    summary = build_demo(DataPaths.from_env(), PipelineConfig(), demo_scenario(arguments.days))
    log.info(
        "demo plant built",
        extra={
            "assets": summary.assets,
            "alerts": summary.alerts,
            "feedback_actions": summary.feedback_actions,
            "stream_received": summary.stream.received,
            "stream_windows": summary.stream.windows,
            "stream_duplicates": summary.stream.duplicates,
            "stream_late": summary.stream.late,
            "seconds": round(summary.seconds, 1),
        },
    )


def _evaluate(arguments: argparse.Namespace) -> None:
    from .evaluation.report import build_report, write_report
    from .evaluation.runner import evaluate_detection, evaluate_rul

    config = PipelineConfig()
    seeds = [int(seed) for seed in arguments.seeds.split(",")]
    detection = evaluate_detection(seeds, config)
    rul = evaluate_rul(arguments.trajectories, arguments.rul_seed, config)
    report = build_report(detection, rul, seeds, arguments.rul_seed, config)
    write_report(report, Path(arguments.out))
    log.info(
        "evaluation written",
        extra={"path": arguments.out, "detection": report["detection"], "remaining_life": report["remaining_life"]},
    )
    _publish(report)


def _publish(report: dict[str, Any]) -> None:
    """Store the report in an existing warehouse so the dashboard shows it without a rebuild."""
    import duckdb

    from .storage.assets_repo import EVALUATION_REPORT, save_report
    from .storage.warehouse import Warehouse

    paths = DataPaths.from_env()
    if not paths.warehouse.exists():
        return
    try:
        warehouse = Warehouse(paths.warehouse)
    except duckdb.IOException:
        log.warning(
            "warehouse in use, report not stored; stop the API and rerun, or rebuild the demo",
            extra={"warehouse": str(paths.warehouse)},
        )
        return
    try:
        save_report(warehouse, EVALUATION_REPORT, report)
    finally:
        warehouse.close()
    log.info("evaluation stored in the warehouse", extra={"warehouse": str(paths.warehouse)})


def _retrain(arguments: argparse.Namespace) -> None:
    from .service.retrain import retrain_asset
    from .storage.assets_repo import assets, plant_facts
    from .storage.warehouse import Warehouse

    paths = DataPaths.from_env()
    warehouse = Warehouse(paths.warehouse)
    try:
        positions = {str(row["asset_id"]): int(row["position"]) for row in assets(warehouse)}
        now_ms = float(plant_facts(warehouse)["as_of"]) * 1000.0
        outcome = retrain_asset(
            paths, warehouse, arguments.asset, now_ms, positions.get(arguments.asset, 0), PipelineConfig()
        )
    finally:
        warehouse.close()
    log.info(
        "asset retrained",
        extra={
            "asset_id": outcome.asset_id,
            "version": outcome.version,
            "windows": outcome.windows,
            "excluded": outcome.excluded,
        },
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="asset-health", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = root.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="build the synthetic demo plant into the data directory")
    build.add_argument("--days", type=float, default=49.0)
    build.set_defaults(handler=_build)
    evaluate = commands.add_parser("evaluate", help="run the synthetic evaluation and write the report")
    evaluate.add_argument("--seeds", default="101,202,303")
    evaluate.add_argument("--trajectories", type=int, default=20)
    evaluate.add_argument("--rul-seed", type=int, default=7)
    evaluate.add_argument("--out", default=str(REPORT_PATH))
    evaluate.set_defaults(handler=_evaluate)
    retrain = commands.add_parser("retrain", help="retrain one asset on its feedback-filtered baseline")
    retrain.add_argument("--asset", required=True)
    retrain.set_defaults(handler=_retrain)
    return root


def main(argv: list[str] | None = None) -> None:
    configure_logging(SERVICE, "INFO")
    arguments = parser().parse_args(argv)
    arguments.handler(arguments)


if __name__ == "__main__":
    main()
