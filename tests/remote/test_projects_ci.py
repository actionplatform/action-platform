from __future__ import annotations

from action_platform.remote import client
from action_platform.remote.catalog import ci_kind
from action_platform.remote.client import Remote
from action_platform.remote.schemas import AppRef


def test_ci_is_asked_of_the_listing_only_on_request(monkeypatch):
    sent = []

    def fake(method, url, body=None, token=None, **kwargs):
        sent.append(url)

        return []

    monkeypatch.setattr(client, "_request", fake)
    remote = Remote("https://p.example", "tok")

    remote.projects()
    remote.projects(ci=True)

    assert "ci=" not in sent[0]
    assert sent[1].endswith("/projects?ci=true")


def test_the_kind_reads_none_as_no_ci():
    row = {"id": "d1", "name": "orders", "registry_id": "a1"}

    assert ci_kind(AppRef(**row)) == "-"
    assert ci_kind(AppRef(**row, ci="none")) == "-"
    assert ci_kind(AppRef(**row, ci="jenkins")) == "jenkins"
