# Agent Instructions

Single-repository Python service (`job-posting`) with two processes—an HTTP API (`api`) and a background worker (`worker`)—run from one Docker image and backed by MongoDB. The human contributor guide is [CONTRIBUTING.md](CONTRIBUTING.md).

| Directory | What it is | Tooling |
| --- | --- | --- |
| `app/` | FastAPI server (`server.py`, `postings/`), worker (`worker.py`), MongoDB task queue (`tasks/`), and pipeline stages (`stages/`: classify, rank, embed) | Python 3.12, Poetry 2.1.4 |
| `scripts/` | Operational utilities (e.g. `mint_api_key.py`) | Python 3.12 |
| `examples/` | Sample source client (`send_postings.py`, `client.html`) and mock classifier/reranker for local Docker runs | Python 3.12, HTML |
| `docs/` | Getting-started and source integration guides | |
| `.githooks/` | Conventional Commits validator (`commit-msg`) and its regression tests | Python 3.9+ (stdlib only) |

## Checks

Run `./run-before-merge.sh` or run these directly from the repository root. They match CI (`.github/workflows/ci.yml`):

```bash
poetry check --lock
poetry run ruff format --check --diff .   # fix with: poetry run ruff format .
poetry run pyright
poetry run pylint app scripts/mint_api_key.py
poetry run bandit -r app scripts/mint_api_key.py --exclude '*_test.py,app/conftest.py'
poetry run pytest
python3 -m unittest discover -s .githooks
```

## Tests

- Add or update tests for code you change, structuring each test with `# GIVEN`, `# WHEN`, and `# THEN` comments. Application tests live alongside source files under `app/` as `<module>_test.py`; hook tests under `.githooks/` use `test_*.py` (e.g. `.githooks/test_commit_msg.py`) so `unittest` discovery runs them.
- Pytest starts a throwaway MongoDB via `pymongo-inmemory` (downloaded on first run). Set `PYMONGOIM__USE_LOCAL_MONGOD=True` to use a locally installed `mongod` instead.
- Do not modify `poetry.lock` with a Poetry version other than `2.1.x` (CI and the `Dockerfile` pin `poetry==2.1.4`).

## Boundaries

- Never commit secrets, `.env` files, or real API keys.
- Keep each pull request to one task, targeting `main`.
- If the `commit-msg` hook rejects a commit, fix the message instead of using `git commit --no-verify`.

## Commit messages and pull request titles

Commit subjects and PR titles both follow [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<optional scope>): <description>`. PRs are squash-merged, so the PR title becomes the commit message on `main`. The `.githooks/commit-msg` hook checks commits, and `.github/workflows/pr-title.yml` runs the same script on PR titles. To check a title before opening a PR, run `python3 .githooks/commit-msg --title="<title>"`.

- Types: `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `style`, `revert`
- Scope: optional and lowercase, e.g. `api`, `worker`, `postings`, `tasks`, `stages`, `auth`, `db`, `docker`, `deps`, `ci`, `docs`
- Description: imperative, starts with a lowercase letter or digit, no trailing period. Aim for ≤72 characters in total (hard limit 100).
- Reference the Jira key at the end of the subject or title, e.g. `fix(worker): retry transient HTTP errors (CORE-882)`, or `Closes #123` in the PR description.
- Breaking change: add `!` before `:` and explain the migration under `BREAKING CHANGE:` in the commit body and PR description.
