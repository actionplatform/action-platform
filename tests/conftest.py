import pytest

from action_platform.cli import session_hooks


@pytest.fixture(autouse=True)
def _no_agent_hooks_install(request, monkeypatch):
    if request.module.__name__.endswith("test_session_hooks"):
        return

    monkeypatch.setattr(session_hooks, "auto", lambda: None)
