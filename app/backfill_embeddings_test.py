# pylint: disable=missing-function-docstring
from app.db import RANKED_JOBS, SCRAPED_JOBS, TASKS
from app.backfill_embeddings import queue_missing_embeddings


async def test_only_ranked_postings_without_a_vector_are_queued(db, settings):
    # GIVEN a posting with a vector, one without, and a ranked document whose posting is gone
    for job_id in ("has-vector", "no-vector"):
        await db[SCRAPED_JOBS].insert_one({"job_id": job_id, "stage": "done"})
    await db[RANKED_JOBS].insert_many(
        [
            {"job_id": "has-vector", "job_embedding": [1.0]},
            {"job_id": "no-vector"},
            {"job_id": "orphan"},
        ]
    )

    # WHEN the missing embeddings are queued, twice
    assert await queue_missing_embeddings(db, settings) == 1
    assert await queue_missing_embeddings(db, settings) == 1

    # THEN there is one pending embed task, for the posting without a vector
    tasks = await db[TASKS].find({"stage": "embed"}).to_list()
    assert [(t["job_id"], t["status"]) for t in tasks] == [("no-vector", "pending")]
    # AND the posting is shown as embedding
    assert (await db[SCRAPED_JOBS].find_one({"job_id": "no-vector"}))["stage"] == "embedding"
