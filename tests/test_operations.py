"""Safety contracts; these mocks are not evidence of a running Docker stack."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


def load_stack():
    spec = importlib.util.spec_from_file_location(
        "stack_under_test", Path(__file__).resolve().parents[1] / "scripts" / "stack.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["other-project", "p100-051-../private", "p100-051-"])
def test_invalid_project_name_rejected(monkeypatch, name):
    monkeypatch.setenv("P100_PROJECT", name)
    with pytest.raises(SystemExit, match="P100_PROJECT"):
        load_stack()


def test_remote_docker_context_rejected(monkeypatch):
    stack = load_stack()
    run = MagicMock(return_value=SimpleNamespace(stdout="ssh://remote.example\n"))
    monkeypatch.setattr(stack.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="nonlocal Docker context"):
        stack.compose("up")
    assert run.call_count == 1


def test_context_explicit_and_stopped_containers_included(monkeypatch):
    monkeypatch.setenv("P100_DOCKER_CONTEXT", "default")
    stack = load_stack()
    run = MagicMock(
        side_effect=[
            SimpleNamespace(stdout="unix:///var/run/docker.sock\n"),
            SimpleNamespace(stdout="stopped-container\n"),
            SimpleNamespace(stdout="network\n"),
            SimpleNamespace(stdout="volume\n"),
        ]
    )
    monkeypatch.setattr(stack.subprocess, "run", run)
    assert stack.owned_resources() == {
        "container": ["stopped-container"],
        "network": ["network"],
        "volume": ["volume"],
    }
    commands = [call.args[0] for call in run.call_args_list]
    assert all(command[:3] == ["docker", "--context", "default"] for command in commands)
    assert "--all" in commands[1]
    assert all(f"label=com.docker.compose.project={stack.PROJECT}" in c for c in commands[1:])
