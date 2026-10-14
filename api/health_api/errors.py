"""The one place an exception becomes a response: ``{"error": {"code", "message", "details", "request_id"}}``."""

from __future__ import annotations

import logging
from typing import Any

from asset_health.errors import (
    AlertNotFoundError,
    AlertTransitionError,
    AssetHealthError,
    InsufficientHistoryError,
    ModelNotFoundError,
    UnknownAssetError,
    WarehouseNotReadyError,
)
from asset_health.logs import REQUEST_ID
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import messages

log = logging.getLogger("health_api.errors")

DOMAIN_STATUS: dict[type[AssetHealthError], int] = {
    UnknownAssetError: 404,
    AlertNotFoundError: 404,
    ModelNotFoundError: 404,
    AlertTransitionError: 409,
    InsufficientHistoryError: 422,
    WarehouseNotReadyError: 503,
}


class AppError(Exception):
    status_code = 400
    code = messages.BAD_REQUEST

    def __init__(self, details: Any = None) -> None:
        super().__init__(self.code)
        self.details = details


class ReportNotAvailableError(AppError):
    status_code = 404
    code = messages.REPORT_NOT_AVAILABLE


def envelope(status: int, code: str, details: Any = None) -> JSONResponse:
    body = {
        "error": {
            "code": code,
            "message": messages.error_message(code),
            "details": details,
            "request_id": REQUEST_ID.get(),
        }
    }
    return JSONResponse(status_code=status, content=body)


async def _app_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, AppError)
    return envelope(error.status_code, error.code, error.details)


async def _domain_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, AssetHealthError)
    status = next((value for kind, value in DOMAIN_STATUS.items() if isinstance(error, kind)), 500)
    log.warning("domain error", extra={"code": error.code, "status": status})
    if status == 500:
        return envelope(status, messages.INTERNAL_ERROR)
    return envelope(status, error.code, error.details)


async def _validation_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    details = [
        {"loc": [str(part) for part in item.get("loc", ())], "msg": item.get("msg", "")} for item in error.errors()
    ]
    return envelope(422, messages.VALIDATION_ERROR, details)


async def _http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, StarletteHTTPException)
    code = messages.NOT_FOUND if error.status_code == 404 else messages.BAD_REQUEST
    return envelope(error.status_code, code)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(AssetHealthError, _domain_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
