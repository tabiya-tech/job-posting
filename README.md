# Job Posting Service

The entry point of the job pipeline behind the [Tabiya Matching Engine](https://github.com/tabiya-tech/matching-engine),
Tabiya's open-source job matching engine. The Job Posting Service (this repository, `job-posting`) is the single owner
of job postings: it receives them, stores them, and moves each one through classification and reranking.

> Status: early. The API and the worker work end to end, tested with the real classifier and reranker. See the
> [getting-started guide](docs/getting-started/README.md) to run it.

## How it works

```mermaid
flowchart LR
    Sources["Sources"]
    subgraph JobPostings["Job Posting Service"]
        Api["API"]
        Worker["Worker"]
    end
    Database[("MongoDB<br/>postings and task queue")]
    Classifier["Classifier"]
    Reranker["Reranker"]

    Sources -->|"POST /job-postings with API key"| Api
    Api -->|"store postings, add tasks"| Database
    Worker -->|"claim tasks, store results"| Database
    Worker --> Classifier
    Worker --> Reranker
```

The service has two parts in one codebase, run as separate processes from one Docker image: the API, which accepts
postings, and the worker, which processes tasks.

1. A source sends postings, with its API key, to `POST /job-postings`. The API checks the key, stores each posting,
   adds a `classify` task, and answers `202 Accepted` with the posting IDs.
2. The worker claims the `classify` task, sends the posting to the classifier, stores the classification, and adds a
   `rank` task.
3. The worker claims the `rank` task, sends the classified posting to the reranker, stores the ranking, and adds an
   `embed` task.
4. The worker claims the `embed` task, asks the reranker's `POST /embed` for the vector of the ranked posting, and
   stores it as `job_embedding` on the `ranked_jobs` document, where the matching engine reads it. The posting is then
   done. A posting the reranker found nothing to rank is done after `rank`, with no `embed` task.

Each result is saved before the next stage starts, so a failure in one stage never repeats the previous one. Only
this service connects to MongoDB; the classifier and the reranker receive a posting and return a result.

The task queue is a MongoDB collection, one task per posting per stage, so no other broker is needed. A task is
claimed atomically, so two workers never take the same task, and a task left behind by a crashed worker becomes
claimable again after a lock timeout.

## Use it

Every request needs an API key in the `x-api-key` header. A key belongs to one source, which owns the postings sent
with it, and lists the countries it may post to.

```bash
curl -X POST http://localhost:8090/job-postings \
  -H "x-api-key: $KEY" -H "content-type: application/json" \
  -d '[{"external_id": "A-17", "title": "Electrician", "description": "Install and maintain wiring.", "country": "kenya"}]'
```

The body is an array. `external_id` (your own ID for the posting), `title`, `description` and `country` are required;
sending the same `external_id` again updates the posting and never creates a second one, so a request that failed or
timed out can simply be sent again. `GET /job-postings` and `GET /job-postings/{id}` show where each posting is in
processing and why it failed, if it did; `POST /job-postings/close` closes postings that are no longer open. The full
schema is at `/docs`.

The **[integration guide](docs/integration/README.md)** is for the developers of a source: every field, the result of
each posting, following a posting through its stages, closing, limits and errors, and an example script
([examples/send_postings.py](examples/send_postings.py)). [examples/client.html](examples/client.html) is a small
browser client for the same calls; serve it with `python3 -m http.server 8091 --directory examples` and open
http://localhost:8091/client.html (the compose stack allows that origin).

To create a key, run `python scripts/mint_api_key.py --source <name> --countries <country> ...`. It prints the key,
to give to the source, and the entry to add to `API_KEYS` (only the key's SHA-256 is stored).

## Run

```bash
docker compose up -d --build
curl http://localhost:8090/health
```

This starts MongoDB, the API (on host port 8090, or `JOB_POSTINGS_PORT`), one worker, and mock versions of the
classifier and the reranker, so postings go all the way through without the real models. The
**[getting-started guide](docs/getting-started/README.md)** has the full steps: creating an API key, sending a first
posting, running with the real classifier and reranker, running without Docker, every setting, and troubleshooting.

## Tests and checks

```bash
poetry run pytest
poetry check --lock
poetry run ruff format --check .   # `poetry run ruff format .` fixes it
poetry run pyright
poetry run pylint app scripts/mint_api_key.py
poetry run bandit -r app scripts/mint_api_key.py --exclude '*_test.py,app/conftest.py'
```

All of these run on every pull request, with Poetry 2.1.4, the same version the Dockerfile uses. Dependabot proposes
dependency updates every week. Tests are named `<module>_test.py` and mark setup, action and checks with
`# GIVEN`, `# WHEN` and `# THEN` comments.

Tests start a throwaway MongoDB, downloaded on first use. Set `PYMONGOIM__USE_LOCAL_MONGOD=True` to use an installed
`mongod` instead.

## Contributing

Contributions are welcome: bug reports, feature ideas, documentation improvements, tests, and code!

- Read [CONTRIBUTING.md](CONTRIBUTING.md) for how to report issues, set up locally, run checks, and open a pull request.
- Please follow our [Code of Conduct](CODE_OF_CONDUCT.md) when participating in this project.
- To report a security vulnerability, follow our [Security Policy](SECURITY.md) instead of opening a public issue.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for more information.
