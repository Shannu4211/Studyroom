from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core import database
from app.core.catalog import get_catalog
from app.core.config import Settings, check_settings, settings
from app.core.middleware import BodySizeLimit, SecurityHeaders
from app.routes import (
    auth,
    catalog,
    current_affairs,
    dashboard,
    devices,
    export,
    library_update,
    mock_tests,
    notes,
    papers,
    password_reset,
    pyqs,
    readiness,
    reminders,
    resources,
    review,
    revisions,
    search,
    sessions,
    stats,
    syllabus,
    syllabus_tools,
    tasks,
)


def create_app(config: Settings = settings) -> FastAPI:
    """Build the app. Unsafe settings stop it here, before it ever starts serving."""
    check_settings(config)
    get_catalog()  # a broken exam-library file stops the start here, with a message naming the file

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await database.connect()
        yield
        await database.disconnect()

    # In production the /docs page is hidden, so strangers can't browse the API.
    docs = {} if not config.is_production else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title="Virtual Study Room API", version="1.0.0", lifespan=lifespan, **docs)

    # The last one added runs first: CORS, then the size limit, then the security header.
    app.add_middleware(SecurityHeaders)
    app.add_middleware(BodySizeLimit)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origin_list,
        allow_credentials=False,  # we send the login token in a header, not in cookies
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,  # browsers may remember the CORS check for 10 minutes
    )

    for module in (auth, syllabus, notes, tasks, dashboard, sessions, stats, revisions, resources, current_affairs, mock_tests, export, syllabus_tools, search, pyqs, review, reminders, devices, password_reset, catalog, readiness, library_update, papers):
        app.include_router(module.router)

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def root():
        """Render checks this address when the service starts, and people open it in a browser.
        Without it those visits show up as "404 Not Found" in the logs."""
        return {"name": "Virtual Study Room API", "status": "ok", "health": "/api/health"}

    @app.get("/api/health", tags=["health"])
    async def health():
        """Used by cron-job.org to keep the free Render server awake, and by the app to wake it up."""
        return {"status": "ok"}

    return app


app = create_app()
