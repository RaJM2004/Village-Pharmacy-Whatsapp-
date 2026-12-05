import asyncio
import json
from datetime import datetime, timezone

from app.core.logging import logger
from app.database.session import get_redis
from app.integrations.whatsapp.client import whatsapp_client


QUEUE_KEY = "village_one:jobs:notifications"


def enqueue_notification_job(job_payload: dict) -> bool:
    client = get_redis()
    if client is None:
        return False
    try:
        client.rpush(QUEUE_KEY, json.dumps(job_payload))
        return True
    except Exception as exc:
        logger.warning("Failed to enqueue Redis job: %s", exc)
        return False


async def process_job(job: dict) -> None:
    job_type = job.get("type")
    if job_type == "whatsapp_text":
        await whatsapp_client.send_text_message(
            to_phone=job["to_phone"],
            body=job["body"],
            phone_number_id=job.get("phone_number_id"),
        )
    elif job_type == "whatsapp_template":
        await whatsapp_client.send_template_message(
            to_phone=job["to_phone"],
            template_name=job["template_name"],
            language_code=job.get("language_code", "en"),
            components=job.get("components"),
        )


async def run_worker_loop() -> None:
    logger.info("Village One Redis background worker started at %s", datetime.now(timezone.utc).isoformat())
    while True:
        client = get_redis()
        if client is None:
            await asyncio.sleep(5)
            continue
        item = client.blpop(QUEUE_KEY, timeout=5)
        if not item:
            continue
        _, raw_payload = item
        try:
            job = json.loads(raw_payload)
            await process_job(job)
        except Exception as exc:
            logger.error("Worker job failed: %s", exc)


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
