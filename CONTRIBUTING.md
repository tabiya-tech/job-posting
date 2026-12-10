# Contributing to Job Posting Service

Thank you for your interest in contributing to the **Job Posting Service**! Whether you're reporting a bug, improving documentation, writing tests, or contributing code, your help is always welcome.

By participating in this project, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to Contribute

You don't need to write code to make a meaningful contribution:

- **Report bugs:** Let us know when something isn't working as expected.
- **Suggest improvements:** Share ideas for new features, API improvements, or better workflows.
- **Improve documentation:** Fix typos, clarify setup or integration steps, or expand guides.
- **Write tests or code:** Fix issues, improve test coverage, or build new features.

## Reporting Bugs & Suggesting Ideas

**Found a security vulnerability?** Please don't open a public issue. Report it privately as described in our [Security Policy](SECURITY.md).

Before opening a new issue, please do a quick search of [existing GitHub issues](https://github.com/tabiya-tech/job-postings/issues) to see if it has already been raised.

- **For bugs:** Include what you did, what you expected to happen, what actually happened, and any relevant logs or request/response payloads.
- **For feature ideas:** Describe the problem you're trying to solve and how the idea would help job sources, operators, or developers.

If you're planning a large change, opening an issue first is a great way to align on the approach before spending time writing code.

## Making a Code Contribution

1. **Fork and branch**
   Fork the repository, clone your fork locally, and create a new branch from `main`:

   ```bash
   git checkout -b my-short-branch-name
   ```

2. **Set up your local environment**
   - **Commit message hook:** every commit message must follow our [commit message convention](#commit-messages-and-pull-request-titles). The repository's `commit-msg` hook checks each commit and rejects messages that don't follow it. It needs only Python 3.9+, and you don't have to install anything:
     - `./run-before-merge.sh` (step 4) turns it on the first time you run it. To have your commits checked from the start, turn it on yourself now:

       ```bash
       git config core.hooksPath .githooks
       ```

     This setting replaces `.git/hooks`, so any hooks you keep there stop running.
   - For a full local setup (Docker or running without Docker using Python 3.12 and Poetry 2.1.4), see the [Getting Started guide](docs/getting-started/README.md).

3. **Make your changes**
   Keep pull requests focused on one change at a time so they are easier to review.

4. **Run the checks**
   Before opening a pull request, run the pre-merge script from a bash-compatible terminal:

   ```bash
   ./run-before-merge.sh
   ```

   This enables the commit message hook (if it isn't on yet) and runs the same checks that CI runs on every pull request: lock-file check, Ruff formatting, Pyright type checking, Pylint, Bandit, Pytest, and the `commit-msg` hook tests.

5. **Open a Pull Request**
   Push your branch to your fork and open a pull request targeting `main`. Briefly explain what changed and why, and reference any related GitHub issue (for example, `Closes #123`) or Jira ticket (for example, `CORE-123`).

## Code Style & Testing

- **Formatting:** Formatted with [Ruff](https://docs.astral.sh/ruff/) (`line-length = 120` in [pyproject.toml](pyproject.toml)). Run `poetry run ruff format .` to auto-format.
- **Linting & type checking:** Checked with [Pyright](https://github.com/microsoft/pyright), [Pylint](https://pylint.readthedocs.io/) (with `pylint-pydantic`), and [Bandit](https://bandit.readthedocs.io/).
- **Tests:** Run with [Pytest](https://docs.pytest.org/). Tests are named `<module>_test.py` and structure each test with `# GIVEN`, `# WHEN`, and `# THEN` comments.
- **Local MongoDB for tests:** Tests start a throwaway MongoDB downloaded on first use. Set `PYMONGOIM__USE_LOCAL_MONGOD=True` to use a locally installed `mongod` instead.

You can also run each check individually:

```bash
poetry check --lock
poetry run ruff format --check --diff .
poetry run pyright
poetry run pylint app scripts/mint_api_key.py
poetry run bandit -r app scripts/mint_api_key.py --exclude '*_test.py,app/conftest.py'
poetry run pytest
python3 -m unittest discover -s .githooks
```

## Commit Messages and Pull Request Titles

Both your **commit messages** and your **pull request title** must follow [Conventional Commits v1.0.0](https://www.conventionalcommits.org/en/v1.0.0/):

```text
<type>(<optional scope>): <description>
```

- **Commit messages:** the first line (the subject) of every commit follows this format. If the change needs more explanation, add a body after a blank line. The [`commit-msg` hook](#making-a-code-contribution) checks this as you commit. It accepts messages that git writes for you, such as merge commits, `Revert "…"` and `fixup!`.
- **Pull request titles:** we use **Squash and merge** on `main`, so **your pull request title becomes the commit message on `main`**. The **Validate PR title** check enforces the format on every pull request. You don't need to squash your commits yourself.

For breaking changes, add `!` before the colon (e.g., `feat(api)!: change POST /job-postings response format`) and explain the migration under `BREAKING CHANGE:` in the commit body and the PR description.

### Allowed Types

| Type | When to use | Example |
| --- | --- | --- |
| `feat` | A new user-facing or API feature | `feat(api): add batch close endpoint` |
| `fix` | A bug fix | `fix(worker): release lock after stage timeout` |
| `docs` | Documentation-only changes | `docs: clarify local Docker setup in README` |
| `refactor` | Code restructuring without behavior changes | `refactor(stages): simplify classifier client` |
| `perf` | Performance improvements | `perf(db): add index for pending task lookup` |
| `test` | Adding or updating tests | `test(postings): cover duplicate external_id updates` |
| `build` | Build system, packaging, or dependency updates | `build(deps): bump fastapi` |
| `ci` | CI/CD workflow changes | `ci: run commit-msg hook tests` |
| `chore` | Maintenance tasks outside app code and tests | `chore: update .env.example` |
| `style` | Formatting or whitespace-only changes | `style: format files with Ruff` |
| `revert` | Reverting a previous commit | `revert: feat(api): add batch close endpoint` |

### Quick Rules

- **Scope** (optional): lowercase only (e.g., `api`, `worker`, `postings`, `tasks`, `stages`, `auth`, `db`, `docker`, `deps`, `ci`, `docs`).
- **Description:** start with a lowercase letter (or digit), use imperative mood (`add`, `fix`, not `added`/`fixes`), and do not end with a period (`.`).
- **Length:** aim for 72 characters or fewer (100 characters max).
- **Jira ticket (optional):** if your change corresponds to a Jira ticket, you can include the key in parentheses at the end of the commit subject or PR title (for example, `fix(worker): retry transient HTTP errors (CORE-882)`).

If the **Validate PR title** check fails, simply click **Edit** next to your PR title on GitHub and save. The check re-runs automatically with no need to force-push.

To check a title before opening your PR, run the same validator the check uses ([.githooks/commit-msg](.githooks/commit-msg)):

```bash
python3 .githooks/commit-msg --title="feat(api): add batch close endpoint"
```

## License

By contributing to the Job Posting Service, you agree that your contributions will be licensed under the project's [MIT License](LICENSE).
