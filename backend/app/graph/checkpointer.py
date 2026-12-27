import logging

from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from langgraph.checkpoint.postgres import PostgresSaver

from app.core.config import settings


logger = logging.getLogger(__name__)


def get_checkpoint_database_url() -> str:

    database_url = settings.DATABASE_URL

    # Convert SQLAlchemy URL into a psycopg URL
    database_url = database_url.replace(
        "postgresql+psycopg://",
        "postgresql://",
        1
    )

    return database_url


def create_checkpoint_pool() -> ConnectionPool:

    pool = ConnectionPool(
        conninfo=get_checkpoint_database_url(),

        min_size=1,

        max_size=5,

        timeout=30,

        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row
        },

        open=False
    )

    return pool


@contextmanager
def checkpoint_context():

    pool = create_checkpoint_pool()

    try:

        # Open PostgreSQL connection pool
        pool.open()

        pool.wait(timeout=30)

        logger.info(
            "LangGraph checkpoint pool connected"
        )

        # Initialize persistent checkpointer
        checkpointer = PostgresSaver(pool)

        # Create checkpoint tables if required
        checkpointer.setup()

        logger.info(
            "LangGraph checkpoint tables initialized"
        )

        yield checkpointer

    finally:

        pool.close()

        logger.info(
            "LangGraph checkpoint pool closed"
        )