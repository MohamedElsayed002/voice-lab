import logging

import inngest

from app.inngest.client import inngest_client


logger = logging.getLogger(__name__)


@inngest_client.create_function(
    fn_id="generation-completed",
    trigger=inngest.TriggerEvent(event="generation/completed"),
)
async def generation_completed(ctx: inngest.Context) -> dict[str, str]:
    generation_id = str(ctx.event.data["generation_id"])
    logger.info("All good: generation %s completed successfully", generation_id)
    return {"status": "all good", "generation_id": generation_id}


functions = [generation_completed]
