# Project 051 — Containerized Application Stack

A small FastAPI task board backed by real PostgreSQL. A multi-stage image runs the application as UID 10001. Compose starts the database first, waits for health, and publishes only the application on loopback.

## Run locally

Prerequisites: Python 3.12 and Docker Engine with Compose v2. Both pinned base-image manifests contain Linux arm64 and amd64 images. Docker is **not installed on the authoring Mac**; container verification is delegated to an isolated Ubuntu GitHub Actions runner. No cloud account, paid resource, or AWS credential is needed.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-dev.txt
.venv/bin/python scripts/stack.py start
# Open http://127.0.0.1:18051
.venv/bin/python scripts/stack.py status
.venv/bin/python scripts/stack.py stop
```

`stop` removes this Compose project's containers and network but retains its database volume. Starting again retains tasks. `destroy` explicitly removes the project's volume too:

```sh
.venv/bin/python scripts/stack.py destroy
```

The scripts generate a disposable password in ignored `.scratch/db-password` without printing it. Keep that file while retaining the database volume; removing it first creates a different password on next startup. Delete it only after `destroy`. Do not publish `.scratch` or Docker inspection output containing configuration. The parent scratch directory is mode 0700; its password file is readable by the nonroot application through Compose's file-backed secret mount.

The scripts explicitly select Docker context `default` and reject a non-Unix-socket endpoint. Set `P100_DOCKER_CONTEXT=desktop-linux` if that is your local Docker Desktop context. They never change the ambient Docker context or operate on a remote daemon.

## Verify

```sh
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest --cov=app --cov-report=term-missing
.venv/bin/pip-audit -r requirements.txt
P100_PROJECT=p100-051-check P100_PORT=18051 .venv/bin/python scripts/verify_runtime.py
```

Use an unused `P100_PROJECT` for integration verification. The verifier refuses existing resources with that Compose project label, performs real HTTP/database checks, and destroys only the stack it created. Do not run it alongside the interactive stack on the same port. Startup, connection, request, subprocess and teardown deadlines are bounded.

The [CI workflow](.github/workflows/verify.yml) runs the same gates on Ubuntu 24.04 and uploads measured coverage, test XML, dependency-audit JSON, container status, application logs and runtime evidence. A configuration parse or unit-test pass does not prove the container stack runs. See [verification](docs/verification.md) for the actual evidence status.

## Application contract

| Route | Behavior |
| --- | --- |
| `GET /` | Accessible task board with create, complete/reopen and delete controls |
| `GET /health` | Process liveness; independent of database availability |
| `GET /ready` | PostgreSQL connectivity and schema readiness; 503 during an outage |
| `GET /api/tasks` | First 100 tasks ordered by id |
| `POST /api/tasks` | Create from a nonblank string title of 1–120 characters |
| `PUT /api/tasks/{id}` | Replace title and strict boolean completion flag |
| `DELETE /api/tasks/{id}` | Remove a task; 404 when absent |

Input rejects extra fields, coercion, invalid IDs and blank titles. SQL values are bound parameters. The UI uses `textContent`, so task titles are never interpreted as HTML. This local synthetic-data lab has no authentication, pagination beyond the first 100 records, high-availability setup, or migration framework. It must not be exposed publicly or used for real personal data.

## Documentation

- [Architecture and decisions](docs/architecture.md)
- [Verification evidence and limitations](docs/verification.md)
- [Learning guide and reserved challenge](docs/learning-guide.md)
- [Project report / résumé evidence](docs/project-report.md)
- [Sanitized demonstration](docs/demo.txt)

The independent background-worker/durable-job/retry challenge remains **unimplemented**. Personal review, walkthrough and independent practice remain pending.
