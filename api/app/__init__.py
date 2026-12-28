import logging
import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routers import all_routers
from app.internal import setup_logger
from app.internal.auth import OriginCheckMiddleware, log_auth_config
from app.internal.live import start_monitor, stop_monitor
from app.internal.runtime import validate_runtime_config
from app.models.servers import Server, ServerPort, ServerShare, ServerEvent, release_name_and_port  # noqa: F401 – registers tables
from app.models.users import User, UserIdentity  # noqa: F401 – registers tables
from app.database import Base, engine
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

# Columns added after a table was first created. create_all() only creates
# missing tables, so add these to existing databases on startup.
ADDED_COLUMNS = [
    ("servers", "status_message", "TEXT"),
]

# Set when the image is built for a release.
VERSION = os.environ.get("PLAYHUB_VERSION") or "dev"

DB_INIT_ATTEMPTS = 15
DB_INIT_RETRY_SECONDS = 2


def init_database():
    """
    Create tables, retrying while Postgres starts up. If the database is still
    unreachable after all attempts, raise so the API fails to start instead of
    running without its tables.
    """
    for attempt in range(1, DB_INIT_ATTEMPTS + 1):
        try:
            Base.metadata.create_all(bind=engine)
            add_missing_columns()
            release_deleted_servers()
            logging.info("Database tables initialized successfully.")
            return
        except OperationalError as e:
            if attempt == DB_INIT_ATTEMPTS:
                raise
            logging.warning(
                f"Database not ready (attempt {attempt}/{DB_INIT_ATTEMPTS}), "
                f"retrying in {DB_INIT_RETRY_SECONDS}s: {e.orig}"
            )
            time.sleep(DB_INIT_RETRY_SECONDS)


def add_missing_columns():
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, ddl_type in ADDED_COLUMNS:
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"))
                logging.info(f"Added column {table}.{column}")


def release_deleted_servers():
    """Servers deleted before deleting released their name and port still hold them."""
    with Session(engine) as db:
        stale = db.scalars(select(Server).where(Server.state == "deleted", Server.port.is_not(None))).all()
        for server in stale:
            release_name_and_port(server)
        db.commit()
        if stale:
            logging.info(f"Released the names and ports of {len(stale)} deleted server(s)")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logger()
    logging.info(f"PlayHub API {VERSION}")
    validate_runtime_config()
    log_auth_config()
    init_database()
    start_monitor()
    yield
    stop_monitor()

def create_app() -> FastAPI:
    app = FastAPI(title="Playhub Api", version=VERSION, root_path="/api", lifespan=lifespan)

    app.add_middleware(OriginCheckMiddleware)

    app.include_router(all_routers)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        logging.warning(f"Validation error for request to {request.url}: {exc.errors()}")
        return JSONResponse(
            status_code=422,
            content={"msg": "Validation error", "details": exc.errors()}
        )

    return app
