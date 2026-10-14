from __future__ import annotations

import io
import json
import logging

from asset_health import contracts
from asset_health.logs import JsonLineFormatter, redact_text
from asset_health.version import REPOSITORY_ROOT, app_version, package_version
from plant_sim import catalogue


def test_the_simulator_and_the_pipeline_speak_the_same_signal_names():
    assert [str(s) for s in catalogue.SIGNALS] == [str(s) for s in contracts.SIGNALS]
    assert catalogue.AMBIENT_SIGNAL == contracts.AMBIENT_SIGNAL
    assert catalogue.SITE_ASSET_ID == contracts.SITE_ASSET_ID


def test_the_product_version_comes_from_the_root_package_json():
    expected = json.loads((REPOSITORY_ROOT / "package.json").read_text(encoding="utf-8"))["version"]
    assert package_version(REPOSITORY_ROOT / "package.json") == expected
    assert app_version() == expected


def _line(message: str, **fields: object) -> dict[str, object]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLineFormatter("test-service", "test"))
    logger = logging.getLogger("asset_health.test_logs")
    logger.handlers, logger.propagate = [handler], False
    logger.warning(message, extra=fields)
    return json.loads(stream.getvalue().strip())


def test_every_log_line_is_one_json_object_with_service_and_version():
    line = _line("alert acknowledged", asset_id="P-101B")
    assert line["service"] == "test-service"
    assert line["version"] == app_version()
    assert line["asset_id"] == "P-101B"
    assert line["level"] == "warning"


def test_secrets_and_personal_data_are_redacted():
    line = _line(
        "contact budi.contoh@example.com or 081234567890",
        acknowledged_by="Rudi H.",
        token="abc",
        note="called 0812 3456 7890",
    )
    assert "example.com" not in str(line["msg"])
    assert "081234567890" not in str(line["msg"])
    assert line["acknowledged_by"] == "***"
    assert line["token"] == "***"
    assert line["note"] == "***"
    assert redact_text("Authorization: Bearer abc.def") == "Authorization: Bearer ***"
