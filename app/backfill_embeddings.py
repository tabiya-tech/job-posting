"""Queue an `embed` task for every ranked posting that has no `job_embedding` yet.

Run it once after deploying the `embed` stage, so the postings ranked before it get their vector too; the worker does
the rest. Safe to run again: a posting that already has its vector is skipped, and one that is queued is queued once.

Usage, with the same environment as the worker:
    python -m app.backfill_embeddings
"""

import asyncio

from pymongo.asynchronous.database import AsyncDatabase

from app import db as database
from app.config import Settings, get_settings
from app.db import RANKED_JOBS, SCRAPED_JOBS
from app.tasks import queue


async def queue_missing_embeddings(db: AsyncDatabase, settings: Settings) -> int:
    """Queue `embed` for each ranked posting without a `job_embedding`. Returns how many tasks were queued."""
    queued = 0
    async for ranked in db[RANKED_JOBS].find({"job_embedding": {"$exists": False}}, {"job_id": 1}):
        # A ranked document whose posting is gone has nothing to run the task for.
        if await db[SCRAPED_JOBS].count_documents({"job_id": ranked["job_id"]}, limit=1):
            await queue.enqueue(db, ranked["job_id"], "embed", max_attempts=settings.max_attempts)
            queued += 1
    return queued


async def main() -> None:
    """Queue the missing embeddings and say how many."""
    settings = get_settings()
    client = database.create_client(settings)
    try:
        queued = await queue_missing_embeddings(client[settings.mongodb_database_name], settings)
        print(f"Queued {queued} embed tasks.")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
