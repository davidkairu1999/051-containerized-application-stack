# Architecture

The application joins an app-only `edge` bridge to publish its loopback port and
the `private` internal network to reach PostgreSQL. PostgreSQL joins only the
private network and has no published port. This separation was verified after
the first CI candidate showed healthy containers but no host port mapping on an
internal-only network. The integration script asserts the actual publisher is
exactly `127.0.0.1:18051` (or the explicitly configured unprivileged port).

```mermaid
flowchart LR
  B[Browser / synthetic HTTP client] -->|127.0.0.1:18051| A[FastAPI · UID 10001]
  A -->|private Compose network :5432| D[(PostgreSQL 17)]
  D --> V[Dedicated named volume]
  S[Ignored disposable password file] -->|read-only Compose secrets| A
  S -->|read-only Compose secrets| D
```

The internal network has no published database port. The only host binding is `127.0.0.1:18051`. Compose resources receive a `p100-051-*` project prefix and mission labels. Each application/database service is limited to 256 MiB and 0.5 CPU, keeping this lab small. Run one infrastructure stack at a time on an 8 GB computer.

`app/main.py` owns validation, HTTP behavior and bounded startup retries. `app/store.py` owns PostgreSQL transactions. Each operation opens a short-lived connection with connect, statement and lock deadlines, and commits on successful context exit. Parameter placeholders keep SQL structure separate from user data. The schema is created idempotently at startup; a production application would use versioned migrations.

The app liveness endpoint does not query PostgreSQL. Readiness does; database failures return a generic 503 without revealing connection internals. The Compose application health check probes readiness, while `depends_on: condition: service_healthy` orders initial startup. Neither mechanism is a production orchestrator or a restart policy. PostgreSQL's health probe confirms acceptance of connections; application startup also verifies access to the intended schema.

The build stage creates a locked virtual environment. The runtime stage copies only that environment and application files. Both stages share a digest-pinned multi-platform Python base. The app runs nonroot, with a read-only root filesystem, all capabilities dropped and no-new-privileges. No Docker socket or host credential directory enters any application container. PostgreSQL's official entrypoint initializes its owned volume and drops to the image's database user; it is not an application privileged container.

Pinned manifest digests resolve separately to native arm64 and amd64 images. Transitive Python dependencies are version and SHA-256 locked. Lock updates are deliberate maintenance operations (`pip-tools==7.7.0` / `pip-compile --generate-hashes`); routine installation uses `--require-hashes`.

The browser interface uses no CDN, external telemetry or third-party web service. No secret appears in the HTML, API response, metrics or runtime evidence. HTTP is intentionally loopback-only for disposable synthetic data.

References: [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/), [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/), [Psycopg parameters](https://www.psycopg.org/psycopg3/docs/basic/params.html).
