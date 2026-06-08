"""FastAPI application factory."""
from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from tableau_migrate.api.routes import (
    migrations,
    artifacts,
    fields,
    ws,
    decisions,
)


def create_app(output_root: str) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        output_root: Filesystem path to the directory containing migration run
            subdirectories.

    Returns:
        Configured FastAPI instance.
    """
    app = FastAPI(title="tableau-migrate API")
    app.state.output_root = output_root

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(migrations.router, prefix="/api")
    app.include_router(artifacts.router, prefix="/api")
    app.include_router(fields.router, prefix="/api")
    app.include_router(ws.router)
    app.include_router(decisions.router, prefix="/api")

    return app
