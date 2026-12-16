import logging

import inngest

from app.core.config import settings


dev_server_url = settings.inngest_dev_server_url

inngest_client = inngest.Inngest(
    app_id="voice-lab",
    logger=logging.getLogger("uvicorn"),
    is_production=settings.is_production,
    api_base_url=dev_server_url,
    event_api_base_url=dev_server_url,
)
