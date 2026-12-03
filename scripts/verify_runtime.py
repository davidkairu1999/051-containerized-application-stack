#!/usr/bin/env python3
"""Actual disposable PostgreSQL/HTTP integration; never substitutes static validation."""

import json
import platform
import time
import urllib.error
import urllib.request
import uuid

from stack import PORT, PROJECT, ROOT, compose, owned_resources, start, stop

EVIDENCE = ROOT / "evidence"
EVIDENCE.mkdir(exist_ok=True)
report = {"runtime": platform.platform(), "project": PROJECT, "checks": [], "status": "FAIL"}
BASE = f"http://127.0.0.1:{PORT}"


def request(path, method="GET", body=None, expected=200):
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        response = urllib.request.urlopen(req, timeout=5)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        data = response.read().decode()
        assert response.status == expected, (
            f"{method} {path}: {response.status}, expected {expected}"
        )
        return json.loads(data) if data and path != "/" else data


def check(name, value):
    report["checks"].append({"check": name, "result": value})
    print(json.dumps(report["checks"][-1], sort_keys=True))


def wait_ready():
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            return request("/ready")
        except (OSError, AssertionError):
            time.sleep(1)
    raise RuntimeError("readiness did not recover before deadline")


try:
    if any(owned_resources().values()):
        raise RuntimeError("verification requires an unused unique P100_PROJECT")
    report["owns_stack"] = True
    start()
    status = compose("ps", "--format", "json", capture=True).stdout
    (EVIDENCE / "containers.jsonl").write_text(status)
    containers = [json.loads(line) for line in status.splitlines() if line.strip()]
    application = next(item for item in containers if item["Service"] == "app")
    database = next(item for item in containers if item["Service"] == "db")
    publishers = application.get("Publishers") or []
    assert len(publishers) == 1
    assert publishers[0] == {
        "URL": "127.0.0.1",
        "TargetPort": 8000,
        "PublishedPort": int(PORT),
        "Protocol": "tcp",
    }
    assert not database.get("Publishers")
    check("loopback-only application and private database", publishers)
    check("initial readiness", wait_ready())
    check("usable web UI served", "Your tasks. Persisted." in request("/"))
    assert "Your tasks. Persisted." in request("/")
    title = "synthetic persistence " + uuid.uuid4().hex[:8]
    task = request("/api/tasks", "POST", {"title": title}, 201)
    assert task in request("/api/tasks")
    check("create and list PostgreSQL task", task)
    changed = request("/api/tasks/" + str(task["id"]), "PUT", {"title": title, "done": True})
    assert changed["done"] is True
    check("update", changed)
    for invalid in [{"title": " "}, {"title": "x" * 121}, {"title": 3}, {"title": "x", "extra": 1}]:
        request("/api/tasks", "POST", invalid, 422)
    request("/api/tasks/0", "DELETE", expected=422)
    request("/api/tasks/2147483647", "DELETE", expected=404)
    check("invalid input", "six rejected requests")
    injection = "Robert'); DROP TABLE tasks;--"
    safe = request("/api/tasks", "POST", {"title": injection}, 201)
    assert safe in request("/api/tasks")
    request("/api/tasks/" + str(safe["id"]), "DELETE", expected=204)
    check("SQL injection text", "stored and removed as literal data")
    compose("stop", "--timeout", "10", "db")
    unavailable = request("/ready", expected=503)
    assert unavailable == {"detail": "database temporarily unavailable"}
    assert request("/health") == {"status": "alive"}
    check("database outage", {"ready": 503, "live": 200})
    compose("start", "db")
    check("database recovery", wait_ready())
    before = compose("ps", "--quiet", "app", capture=True).stdout.strip()
    compose(
        "up", "--detach", "--force-recreate", "--no-deps", "--wait", "--wait-timeout", "90", "app"
    )
    after = compose("ps", "--quiet", "app", capture=True).stdout.strip()
    assert before != after and changed in request("/api/tasks")
    check("app container recreation", {"container_changed": True, "task_persisted": True})
    stop()  # Preserve the named database volume.
    compose("up", "--detach", "--wait", "--wait-timeout", "120")
    assert changed in request("/api/tasks")
    check("full stack restart", {"task_persisted": True, "volume_retained": True})
    request("/api/tasks/" + str(task["id"]), "DELETE", expected=204)
    assert changed not in request("/api/tasks")
    check("delete", "task absent")
    (EVIDENCE / "application.log").write_text(
        compose("logs", "--no-color", "app", capture=True).stdout
    )
    report["functional_checks"] = "PASS"
finally:
    # The initial collision guard cannot authorize teardown of existing resources.
    try:
        if report.get("owns_stack"):
            stop(destroy=True)
            remaining = owned_resources()
            report["cleanup"] = remaining
            assert not any(remaining.values()), f"owned resources remain: {remaining}"
            if report.get("functional_checks") == "PASS":
                report["status"] = "PASS"
                check("cleanup", remaining)
    finally:
        (EVIDENCE / "runtime.json").write_text(json.dumps(report, indent=2) + "\n")
