"""diagnostics domain exceptions -> HTTP responses (the response body carries only the error code)."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from bounded_contexts.diagnostics.domain.exceptions import DiagnosticReportNotFoundError, DiagnosticsError
from presentation.fastapi.error_handling import log_failed_request

_STATUS_BY_ERROR: dict[type[DiagnosticsError], int] = {
    # Reports of other tenants are "not found" too (a 403 would reveal that the ID exists)
    DiagnosticReportNotFoundError: status.HTTP_404_NOT_FOUND,
}


def register_diagnostics_error_handler(app: FastAPI) -> None:
    @app.exception_handler(DiagnosticsError)
    async def _handle(request: Request, error: DiagnosticsError) -> JSONResponse:
        status_code = _STATUS_BY_ERROR.get(type(error), status.HTTP_400_BAD_REQUEST)
        log_failed_request(request, status_code, error.code)
        return JSONResponse(status_code=status_code, content={"detail": {"error": error.code}})


__all__ = ["register_diagnostics_error_handler"]
