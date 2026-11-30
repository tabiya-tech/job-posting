import json

import httpx
from pymongo.asynchronous.database import AsyncDatabase

from app.config import Settings
from app.db import RANKED_JOBS
from app.stages.http import post_json


async def embed(db: AsyncDatabase, client: httpx.AsyncClient, settings: Settings, job_id: str) -> str | None:
    """Embed one ranked posting and store the vector on its `ranked_jobs` document, where the matching engine reads it.

    Returns `embedded`, or `None` when the ranked document is gone. Only the vector and how it was made are written
    (`job_embedding`, `raw_embedding`, `llm_reranker_meta.embedding`), so the ranking itself is never touched, and
    running it twice leaves the same document.
    """
    ranked = await db[RANKED_JOBS].find_one({"job_id": job_id}, {"_id": 0, "llm_classified_skills": 1})
    if ranked is None:
        return None

    answer = await post_json(
        client,
        "reranker",
        f"{settings.reranker_url.rstrip('/')}/embed",
        content=json.dumps({"llm_classified_skills": ranked.get("llm_classified_skills")}).encode(),
        api_key=settings.reranker_api_key,
        timeout=settings.reranker_timeout_seconds,
    )
    vector = answer.get("job_embedding")
    meta = (answer.get("llm_reranker_meta") or {}).get("embedding")
    if not isinstance(vector, list) or not vector or meta is None:
        raise ValueError("the reranker's /embed answer has no job_embedding")

    changes: dict = {"$set": {"job_embedding": vector, "llm_reranker_meta.embedding": meta}}
    raw = answer.get("raw_embedding")
    if raw:
        changes["$set"]["raw_embedding"] = raw
    else:
        # Whitening was switched off since the last time: a raw vector left behind would belong to another vector.
        changes["$unset"] = {"raw_embedding": ""}
    await db[RANKED_JOBS].update_one({"job_id": job_id}, changes)
    return "embedded"
