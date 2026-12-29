"""FastAPI application factory."""

import logging
import secrets
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import __version__
from app.clock import Clock, clock_from_setting
from app.config import Settings, get_settings
from app.db import make_engine, make_sessionmaker
from app.deps import CSRF_COOKIE, CSRF_HEADER
from app.errors import install_error_handlers
from app.routers import auth, deals, people, public, reports, work, workspace

API = "/api/v1"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

DESCRIPTION = """\
Keepwarm is a lightweight CRM for small teams that keeps every deal warm.

**Auth.** Sign in with `POST /api/v1/auth/login`; the session lives in an HttpOnly
`kw_session` cookie. Every unsafe request (POST, PATCH, PUT, DELETE) outside `/public` must
echo the `kw_csrf` cookie in an `X-CSRF-Token` header.

**Errors** always look like `{"error": {"code", "message", "details"}}`.

**Money** is integer cents in the workspace currency; calendar dates are days in the workspace
time zone.
"""


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)
    app = FastAPI(
        title="Keepwarm API",
        version=__version__,
        description=DESCRIPTION,
        docs_url=f"{API}/docs",
        redoc_url=None,
        openapi_url=f"{API}/openapi.json",
    )
    engine = make_engine(settings.database_url)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.clock = clock or clock_from_setting(settings.fake_now)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def csrf(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Double-submit CSRF check: the header must match the cookie for unsafe methods."""
        path = request.url.path
        if (
            request.method not in SAFE_METHODS
            and path.startswith(API)
            and not path.startswith(f"{API}/public/")
        ):
            cookie = request.cookies.get(CSRF_COOKIE)
            header = request.headers.get(CSRF_HEADER)
            if not cookie or not header or not secrets.compare_digest(cookie, header):
                return JSONResponse(
                    {
                        "error": {
                            "code": "csrf_failed",
                            "message": "Missing or invalid CSRF token; reload the page",
                            "details": None,
                        }
                    },
                    status_code=403,
                )
        response = await call_next(request)
        if not request.cookies.get(CSRF_COOKIE):
            response.set_cookie(
                CSRF_COOKIE,
                secrets.token_urlsafe(24),
                httponly=False,
                secure=settings.cookie_secure,
                samesite="lax",
                path="/",
            )
        return response

    install_error_handlers(app)

    @app.get(f"{API}/health", tags=["health"], summary="Health check")
    def health() -> dict[str, str]:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "version": __version__}

    for router in (
        auth.router,
        workspace.router,
        people.router,
        deals.router,
        work.router,
        reports.router,
        public.router,
    ):
        app.include_router(router, prefix=API)
    return app


app = create_app()
