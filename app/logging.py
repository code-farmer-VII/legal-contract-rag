import logging


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("uvicorn").handlers = logging.getLogger().handlers
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
