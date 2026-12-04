# Verification record

Authoring environment: Apple Silicon macOS, 8 GB RAM, Python 3.12. Docker/Compose are absent locally. Runtime container checks must run in the isolated Ubuntu 24.04 GitHub Actions job; no local-container success is claimed.

## Required gates

- Hash-locked dependency installation.
- Ruff source lint and formatting.
- Pytest validation, HTTP contracts, SQL parameter separation, bounded startup and error redaction tests; measured application coverage.
- `pip-audit` against the production lock file.
- Actual Docker image build, Compose config validation, healthy PostgreSQL and app startup.
- Real HTTP create/list/update/delete, six invalid cases, SQL-injection-shaped literal data.
- Database outage returns readiness 503 while liveness stays 200; recovery returns readiness 200.
- App container ID changes after forced recreation while the persisted task remains.
- Complete container/network recreation retains the database volume and task.
- Final owned container/network/volume inventories are empty.

The runtime script writes `evidence/runtime.json` with `PASS` only after functional checks and cleanup both succeed. On failure it retains failure status. `containers.jsonl`, `application.log`, and `runtime-demo.txt` contain sanitized operational evidence. No credentials or full Docker inspection output are uploaded.

## Evidence status

Local source tests, audit and the final published-commit CI result are recorded below as they are actually executed. Before a successful exact-commit CI run, the container application is **not verified** and must not be classified Implemented.

Actual image and Dockerfile scan results are recorded below. Dependency auditing is separate from base-image vulnerability scanning. Neither scan proves absence of all vulnerabilities.

## Reproduce and clean up

Use the exact commands in the README. The verifier requires an unused `p100-051-*` name, writes only its evidence directory, and tears down its own Compose stack. Interactive users call `stop` to retain data or `destroy` to remove the owned volume. Generated secret files remain local and ignored. No global Docker prune is used; image caches remain available to Docker and disappear with the ephemeral CI runner.

## Executed local checks — 2026-12-03

- Python 3.12.2 on macOS arm64: hash-verified installation succeeded.
- Ruff lint and format checks: passed.
- Pytest: **30 passed**; application line coverage **98.90%** (90/91 statements). Store connection construction is exercised by the real runtime suite, not the mocked unit suite.
- Production dependency audit: **0 known vulnerabilities** among 16 locked distributions reported by pip-audit 2.10.1. This is a point-in-time known-vulnerability check.
- One upstream Starlette warning: the currently supported httpx test-client adapter is deprecated in favor of httpx2. Tests pass; a future lock refresh should migrate the test-only adapter.
- Local Docker runtime and image scans: **not run**, because Docker is absent. CI runtime verification remains required before release.

## Observed Linux runtime and scan — 2026-12-03

[Run 47219589531](https://github.com/davidkairu1999/051-containerized-application-stack/actions/runs/47219589531) passed on source `fca554da7eb104a041a9b622e99499ba7199f847`: 30 tests, 98.90% application statement coverage, and all 13 real runtime check records. Both containers became healthy; only the application had a loopback publisher. PostgreSQL CRUD, strict invalid input, literal SQL-injection text, outage/readiness recovery, app recreation, full-stack persistence and deletion passed. Final owned container, network and volume inventories were empty. Python 3.12.16 ran on the Linux runner.

The production dependency audit found no known vulnerabilities in 16 packages. Trivy 0.77.0 scanned the application image and Dockerfile: zero Dockerfile findings; the refreshed image had 232 package/advisory finding instances (zero critical, 54 high, 80 medium, 89 low and 9 unknown), and no Python-package findings. Those instances represent 103 distinct advisory IDs: 92 CVE IDs and 11 Debian `TEMP-` advisory IDs. These counts are the recorded source snapshot, not a clean-image claim. PostgreSQL image scanning was not performed. Three OS findings listed fixed versions; the Dockerfile now pins those exact security updates for libzstd1, login.defs and passwd. Remaining upstream findings and final exact-commit scan totals are recorded in the [batch release checkpoint](https://github.com/davidkairu1999/project100-index/blob/main/docs/batch-051-060-releases.json) when the batch is finalized.

The original Bookworm candidate had two critical findings; switching to the current digest-pinned Python 3.12.16/Trixie base and removing unused package installers eliminated those critical and Python-installer findings in the observed scan. Scan findings are informational for this isolated synthetic lab; it is not a production-hardened or vulnerability-free release. See [observed-evidence.json](observed-evidence.json) and [demo.txt](demo.txt) for immutable recorded facts.
