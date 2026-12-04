"""Consistent API error envelope: {"error": code, "message": ..., "request_id": ...}."""

from __future__ import annotations

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from rvc_core.errors import RvcError


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details or {}


RVC_STATUS = {"object_not_found": 404, "invalid_revision": 404, "ref_conflict": 409, "validation_error": 422,
              "corrupt_object": 422, "immutable": 409, "policy_blocked": 403, "merge_conflict": 409,
              "locked": 423, "not_a_repository": 404, "remote_error": 502, "nothing_to_commit": 409,
              "dirty_working_tree": 409}


def _resp(request: Request, status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    body = {"error": code, "message": message, "request_id": getattr(request.state, "request_id", None)}
    if details:
        body["details"] = details
    return JSONResponse(body, status_code=status)


def install(app) -> None:
    @app.exception_handler(ApiError)
    async def _api(request: Request, e: ApiError):
        return _resp(request, e.status, e.code, e.message, e.details)

    @app.exception_handler(RvcError)
    async def _rvc(request: Request, e: RvcError):
        return _resp(request, RVC_STATUS.get(e.code, 400), e.code, e.message, e.details)

    @app.exception_handler(RequestValidationError)
    async def _val(request: Request, e: RequestValidationError):
        errs = [{"loc": list(x["loc"]), "msg": x["msg"]} for x in e.errors()]
        return _resp(request, 422, "invalid_request", "request validation failed", {"errors": errs})
