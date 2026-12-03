# Learning guide

Implementation does not establish personal mastery. Documentation review, a personal code walkthrough, and an independently implemented change remain pending.

## Source-reading order

1. Read `compose.yaml`: identify what persists and what is exposed to the host.
2. Read `Dockerfile`: locate the build/runtime boundary and nonroot identity.
3. Read `app/main.py`: trace validation, startup, liveness and readiness.
4. Read `app/store.py`: trace transaction commit/rollback and parameter binding.
5. Read `scripts/stack.py` then `scripts/verify_runtime.py`: find ownership checks, deadlines and cleanup.
6. Read `tests/test_app.py` and `.github/workflows/verify.yml`: distinguish mocked unit behavior from actual PostgreSQL verification.

## Prediction exercises

- Predict which resources survive `stop` and which survive `destroy`, then verify using the resource listing.
- Predict `/health` and `/ready` responses while PostgreSQL is stopped. Explain why they differ.
- Predict whether a title containing SQL syntax can drop the table; identify the exact boundary that protects it.
- Predict whether recreating only the application container changes existing task IDs.

## Debugging exercises

- Change the application database host in a disposable branch and observe the bounded startup failure. Restore it afterward.
- Attempt an empty title, a string completion flag, and an out-of-range ID. Explain each 422.
- Compare startup ordering with ongoing health checks. Explain why a healthy database does not imply that every application request succeeds.
- Inspect the sanitized CI artifacts and reconstruct the persistence proof without inspecting credentials.

## Interview questions

1. What does a multi-stage build remove from the runtime image?
2. What are the distinct responsibilities of liveness, readiness and dependency ordering?
3. How do a named volume and a container writable layer differ?
4. Why are bound SQL parameters safer than escaping user input manually?
5. Which limitations would you address before serving authenticated production traffic?
6. Why does an image digest improve reproducibility but still require security maintenance?

## Reserved independent challenge — unimplemented

Add a separate background worker and durable job table with tested retry behavior. Design job ownership, bounded retries, backoff, crash recovery and idempotence yourself. Do not mark this challenge complete until the user has independently implemented and demonstrated it.
