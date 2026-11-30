import logging
from typing import Any

from pgqueue.registry import task

logger = logging.getLogger(__name__)


@task
def send_email(payload: dict[str, Any]) -> None:
    logger.info("sending email to %s", payload.get("to"))
