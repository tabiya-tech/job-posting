# pylint: disable=missing-function-docstring
import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx

from app import db as database
from app.db import CLASSIFIED_JOBS, RANKED_JOBS, SCRAPED_JOBS, TASKS
from app.tasks import queue
from app.worker import process, run_loops, run_worker
from app.stages.classify import classify
from app.stages.embed import embed

RESULT = {"classification": {"entities": []}, "metadata": {}}
EMBEDDING = {
    "job_embedding": [0.6, 0.8],
    "raw_embedding": None,
    "llm_reranker_meta": {"embedding": {"model": "gemini-embedding-001", "dim": 2}},
}


async def test_worker_creates_indexes_and_stops_when_asked(settings):
    # GIVEN a running worker
    stop = asyncio.Event()
    worker = asyncio.create_task(run_worker(settings, stop))
    await asyncio.sleep(0.2)

    # WHEN it is asked to stop
    stop.set()

    # THEN it stops promptly
    await asyncio.wait_for(worker, timeout=2)

    # AND it created the indexes on start
    client = database.create_client(settings)
    try:
        db = client[settings.mongodb_database_name]
        names = {index["name"] async for index in await db[database.TASKS].list_indexes()}
        assert "job_id_stage_unique" in names
        await client.drop_database(settings.mongodb_database_name)
    finally:
        await client.close()


async def _queued_posting(db, settings, job_id="job-1"):
    await db[SCRAPED_JOBS].insert_one(
        {
            "job_id": job_id,
            "source_platform": "source-a",
            "status": "active",
            "stage": "queued",
            "title": "Electrician",
            "description": "Install wiring.",
            "country": "kenya",
            "language": "en",
        }
    )
    await queue.enqueue(db, job_id, "classify", max_attempts=settings.max_attempts)


async def _wait_until(condition, timeout=5.0):
    deadline = asyncio.get_running_loop().time() + timeout
    while not await condition():
        assert asyncio.get_running_loop().time() < deadline, "timed out"
        await asyncio.sleep(0.02)


def _services(request: httpx.Request) -> httpx.Response:
    """A classifier and a reranker that both answer."""
    if request.url.path == "/v1/classify":
        return httpx.Response(200, json=RESULT)
    if request.url.path == "/embed":
        return httpx.Response(200, json=EMBEDDING)
    return httpx.Response(200, json={"ranked_document": {"job_id": "x", "is_active": True, "llm_job_attributes": {}}})


async def test_the_worker_takes_a_posting_through_classify_rank_and_embed(db, settings):
    # GIVEN a queued posting, a classifier and a reranker that answer
    await _queued_posting(db, settings)
    settings.worker_concurrency = 2
    stop = asyncio.Event()
    async with httpx.AsyncClient(transport=httpx.MockTransport(_services)) as http:
        worker = asyncio.create_task(run_loops(db, http, settings, stop))

        # WHEN the worker runs
        async def embedded():
            return (await db[TASKS].find_one({"job_id": "job-1", "stage": "embed"}) or {}).get("status") == "done"

        await _wait_until(embedded)
        stop.set()
        await asyncio.wait_for(worker, timeout=2)

    # THEN both documents are stored, the ranked one with its embedding, and the posting is done
    assert await db[CLASSIFIED_JOBS].count_documents({"job_id": "job-1"}) == 1
    ranked = await db[RANKED_JOBS].find_one({"job_id": "job-1"})
    assert ranked["job_embedding"] == [0.6, 0.8]
    assert ranked["llm_reranker_meta"]["embedding"]["model"] == "gemini-embedding-001"
    assert "raw_embedding" not in ranked
    assert ranked["is_active"] is True
    assert (await db[SCRAPED_JOBS].find_one({"job_id": "job-1"}))["stage"] == "done"


async def test_a_posting_with_nothing_to_rank_is_done_without_an_embed_task(db, settings):
    # GIVEN a queued posting the reranker finds nothing to rank in
    await _queued_posting(db, settings)

    def services(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/classify":
            return httpx.Response(200, json=RESULT)
        return httpx.Response(200, json={"ranked_document": None})

    stop = asyncio.Event()
    async with httpx.AsyncClient(transport=httpx.MockTransport(services)) as http:
        worker = asyncio.create_task(run_loops(db, http, settings, stop))

        # WHEN the worker runs
        async def ranked():
            return (await db[TASKS].find_one({"job_id": "job-1", "stage": "rank"}) or {}).get("status") == "done"

        await _wait_until(ranked)
        stop.set()
        await asyncio.wait_for(worker, timeout=2)

    # THEN the posting is done and nothing was queued to embed
    assert (await db[SCRAPED_JOBS].find_one({"job_id": "job-1"}))["stage"] == "done"
    assert await db[TASKS].count_documents({"stage": "embed"}) == 0


async def _run_once(db, settings, handler):
    task = await queue.claim(db, ("classify",), lock_timeout_seconds=60)
    assert task is not None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await process(db, http, settings, task, classify)
    return await db[TASKS].find_one({"job_id": "job-1", "stage": "classify"})


async def test_a_classifier_500_is_retried_and_a_422_fails(db, settings):
    # GIVEN a queued posting and a classifier that fails
    await _queued_posting(db, settings)

    # WHEN it answers 500
    stored = await _run_once(db, settings, lambda r: httpx.Response(500))

    # THEN the task waits for another attempt
    assert (stored["status"], stored["last_error"]) == ("pending", "classifier error (500)")

    # WHEN it then answers 422
    await db[TASKS].update_one({"job_id": "job-1"}, {"$set": {"run_after": datetime.now(UTC)}})
    stored = await _run_once(db, settings, lambda r: httpx.Response(422))

    # THEN the task fails at once
    assert stored["status"] == "failed"
    assert (await db[SCRAPED_JOBS].find_one({"job_id": "job-1"}))["stage"] == "failed"


async def test_a_429_does_not_use_up_an_attempt(db, settings):
    await _queued_posting(db, settings)

    stored = await _run_once(db, settings, lambda r: httpx.Response(429, headers={"retry-after": "30"}))

    assert (stored["status"], stored["attempts"]) == ("pending", 0)
    assert stored["run_after"] > datetime.now(UTC) + timedelta(seconds=20)


async def test_a_task_that_crashed_on_its_last_attempt_fails_when_claimed_again(db, settings):
    # GIVEN a task claimed past its attempts by a worker that died each time
    await _queued_posting(db, settings)
    await db[TASKS].update_one(
        {"job_id": "job-1"},
        {
            "$set": {
                "status": "processing",
                "attempts": settings.max_attempts,
                "locked_until": datetime(2000, 1, 1, tzinfo=UTC),
            }
        },
    )

    # WHEN it is claimed once more
    stored = await _run_once(db, settings, lambda r: httpx.Response(200, json=RESULT))

    # THEN it is marked failed instead of run
    assert stored["status"] == "failed"
    assert await db[CLASSIFIED_JOBS].count_documents({}) == 0


async def test_a_posting_that_changed_while_classifying_is_not_marked_done_or_ranked(db, settings):
    # GIVEN a worker busy classifying
    await _queued_posting(db, settings)

    async def edit_during_call(_request):
        # the posting is edited and queued again while the classifier works
        await queue.enqueue(db, "job-1", "classify", max_attempts=settings.max_attempts)
        return httpx.Response(200, json=RESULT)

    stored = await _run_once(db, settings, edit_during_call)

    # THEN the new task stays pending and no rank task was queued from the stale result
    assert stored["status"] == "pending"
    assert await db[TASKS].count_documents({"stage": "rank"}) == 0


async def _ranked_posting(db, settings):
    await _queued_posting(db, settings)
    await db[RANKED_JOBS].insert_one(
        {
            "job_id": "job-1",
            "llm_classified_skills": {"essential": [{"label": "wiring"}], "optional": []},
            "raw_embedding": [9.0],  # left by an earlier run with whitening on
        }
    )
    await queue.enqueue(db, "job-1", "embed", max_attempts=settings.max_attempts)


async def _run_embed(db, settings, handler):
    task = await queue.claim(db, ("embed",), lock_timeout_seconds=60)
    assert task is not None
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await process(db, http, settings, task, embed)
    return await db[TASKS].find_one({"job_id": "job-1", "stage": "embed"})


async def test_embed_sends_only_the_skills_and_stores_only_the_vector(db, settings):
    # GIVEN a ranked posting
    await _ranked_posting(db, settings)
    seen = {}

    def reranker(request: httpx.Request) -> httpx.Response:
        seen["path"], seen["body"] = request.url.path, json.loads(request.content)
        return httpx.Response(200, json=EMBEDDING)

    # WHEN it is embedded
    stored = await _run_embed(db, settings, reranker)

    # THEN the reranker got the skills and nothing else
    skills = {"essential": [{"label": "wiring"}], "optional": []}
    assert seen == {"path": "/embed", "body": {"llm_classified_skills": skills}}
    # AND the vector is stored beside the untouched ranking, without the stale raw vector
    ranked = await db[RANKED_JOBS].find_one({"job_id": "job-1"})
    assert ranked["job_embedding"] == [0.6, 0.8]
    assert ranked["llm_classified_skills"]["essential"] == [{"label": "wiring"}]
    assert "raw_embedding" not in ranked
    assert (stored["status"], stored["outcome"]) == ("done", "embedded")
    assert (await db[SCRAPED_JOBS].find_one({"job_id": "job-1"}))["stage"] == "done"


async def test_embed_keeps_the_raw_vector_when_the_reranker_sends_one(db, settings):
    await _ranked_posting(db, settings)
    answer = {**EMBEDDING, "raw_embedding": [1.0, 0.0]}

    await _run_embed(db, settings, lambda r: httpx.Response(200, json=answer))

    assert (await db[RANKED_JOBS].find_one({"job_id": "job-1"}))["raw_embedding"] == [1.0, 0.0]


async def test_embed_is_retried_when_the_reranker_fails_or_sends_no_vector(db, settings):
    # GIVEN a ranked posting
    await _ranked_posting(db, settings)

    # WHEN the reranker cannot embed it (503 is how it says the embedding is off or failed)
    stored = await _run_embed(db, settings, lambda r: httpx.Response(503))

    # THEN the task waits, without using an attempt, and the document has no vector
    assert (stored["status"], stored["attempts"], stored["last_error"]) == ("pending", 0, "reranker busy (503)")
    assert "job_embedding" not in await db[RANKED_JOBS].find_one({"job_id": "job-1"})

    # WHEN it answers 200 without a vector
    await db[TASKS].update_one({"job_id": "job-1", "stage": "embed"}, {"$set": {"run_after": datetime.now(UTC)}})
    stored = await _run_embed(db, settings, lambda r: httpx.Response(200, json={}))

    # THEN that is an internal error that is retried, and nothing was written
    assert (stored["status"], stored["last_error"]) == ("pending", "internal error")
    assert "job_embedding" not in await db[RANKED_JOBS].find_one({"job_id": "job-1"})


async def test_embed_of_a_posting_that_was_never_ranked_is_stale(db, settings):
    # GIVEN an embed task without a ranked document
    await _queued_posting(db, settings)
    await queue.enqueue(db, "job-1", "embed", max_attempts=settings.max_attempts)

    stored = await _run_embed(db, settings, lambda r: httpx.Response(200, json=EMBEDDING))

    # THEN it ends as stale and wrote nothing
    assert (stored["status"], stored["outcome"]) == ("done", "stale")
    assert await db[RANKED_JOBS].count_documents({}) == 0
