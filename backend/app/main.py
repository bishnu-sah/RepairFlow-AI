import logging

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings

from app.core.observability import configure_langsmith

from app.database.postgresql import (
    engine,
    check_postgres_connection
)

from app.database.mongodb import (
    mongo_client,
    check_mongo_connection
)

from app.database.qdrant import (
    qdrant_client,
    check_qdrant_connection
)

from app.graph.builder import build_graph

from app.graph.checkpointer import checkpoint_context

from app.api.v1.router import api_router


logging.basicConfig(
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# =====================================
# APPLICATION LIFECYCLE
# =====================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Starting RepairFlow AI")

    configure_langsmith()

    try:

        with checkpoint_context() as checkpointer:

            app.state.graph = build_graph(
                checkpointer=checkpointer
            )

            logger.info(
                "Persistent LangGraph initialized"
            )

            logger.info(
                "RepairFlow AI startup completed"
            )

            yield

    finally:

        app.state.graph = None

        engine.dispose()

        mongo_client.close()

        qdrant_client.close()

        logger.info(
            "RepairFlow AI shutdown completed"
        )


# =====================================
# FASTAPI APPLICATION
# =====================================

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Intelligent Voice Agent and "
        "Technician Scheduling System"
    ),
    version="1.0.0",
    lifespan=lifespan,
    debug=settings.DEBUG
)


# =====================================
# CORS CONFIGURATION
# =====================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# =====================================
# API ROUTER
# =====================================

app.include_router(
    api_router,
    prefix="/api/v1"
)


# =====================================
# ROOT ENDPOINT
# =====================================

@app.get("/", tags=["System"])
def root():

    return {
        "application": settings.APP_NAME,
        "version": "1.0.0",
        "message": "Welcome to RepairFlow AI",
        "documentation": "/docs"
    }


# =====================================
# HEALTH CHECK
# =====================================

@app.get("/health", tags=["System"])
def health():

    return {
        "status": "healthy"
    }


# =====================================
# READINESS CHECK
# =====================================

@app.get("/ready", tags=["System"])
def readiness():

    checks = {}

    services = {
        "postgresql": check_postgres_connection,
        "mongodb": check_mongo_connection,
        "qdrant": check_qdrant_connection
    }

    for name, check in services.items():

        try:

            result = check()

            checks[name] = (
                "connected"
                if result is not False
                else "unavailable"
            )

        except Exception:

            logger.exception(
                "%s readiness check failed",
                name
            )

            checks[name] = "unavailable"

    checks["langgraph"] = (
        "initialized"
        if getattr(app.state, "graph", None)
        is not None
        else "unavailable"
    )

    is_ready = all(
        status != "unavailable"
        for status in checks.values()
    )

    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={
            "status": (
                "ready"
                if is_ready
                else "not_ready"
            ),
            "services": checks
        }
    )