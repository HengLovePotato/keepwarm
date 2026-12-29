"""One error shape for every failure: ``{"error": {"code", "message", "details"}}``."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.domain.rules import RuleError


class AppError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details


class Invalid(AppError):
    status = 422
    code = "invalid"


class Unauthorized(AppError):
    status = 401
    code = "unauthorized"


class Forbidden(AppError):
    status = 403
    code = "forbidden"


class NotFound(AppError):
    status = 404
    code = "not_found"

    def __init__(self, what: str = "Resource") -> None:
        super().__init__(f"{what} not found")


class Conflict(AppError):
    status = 409
    code = "conflict"


class Locked(AppError):
    status = 423
    code = "locked"


# Friendly messages for constraint names, used when a race slips past the service checks.
CONSTRAINT_MESSAGES: dict[str, tuple[str, str]] = {
    "uq_users_email_lower": ("email_taken", "An account with this email already exists"),
    "uq_contacts_workspace_id_email_lower": (
        "contact_email_taken",
        "Another contact already uses this email",
    ),
    "uq_companies_workspace_id_name_lower": (
        "company_name_taken",
        "A company with this name already exists",
    ),
    "uq_companies_workspace_id_domain_lower": (
        "company_domain_taken",
        "Another company already uses this domain",
    ),
    "uq_stages_workspace_id_name_lower": ("stage_name_taken", "A stage with this name exists"),
    "uq_tasks_open_next_step_per_deal": (
        "next_step_exists",
        "This deal already has an open next step",
    ),
    "uq_workspaces_slug": ("slug_taken", "That workspace address is taken"),
}


def _body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RuleError)
    async def rule_error(_: Request, exc: RuleError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {
                "field": ".".join(str(p) for p in err["loc"] if p not in ("body", "query", "path")),
                "message": err["msg"],
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            _body("validation_error", "Some fields need attention", fields), status_code=422
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error(_: Request, exc: IntegrityError) -> JSONResponse:
        name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None) or ""
        code, message = CONSTRAINT_MESSAGES.get(
            name, ("constraint_violation", "That change conflicts with existing data")
        )
        return JSONResponse(_body(code, message, {"constraint": name}), status_code=409)
