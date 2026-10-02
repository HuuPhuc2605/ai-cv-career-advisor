import logging


def configure_logging() -> None:
    """Configure service-wide logging."""
    logging.basicConfig(level=logging.INFO)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
