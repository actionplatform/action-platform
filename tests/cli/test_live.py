"""`action-platform live push | status`: the batch file, the answer and every exit code, against a fake remote."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from action_platform.cli.commands import live as live_cmd
from action_platform.cli.setup import app
from action_platform.core.exception import ActionPlatformError
from action_platform.remote import client
from action_platform.remote.client import RemoteError
from action_platform.remote.schemas import LiveBatchResult, LiveStatus

TOKEN = "acme-token-AAAAAAAAAAAAAAAAAAAA.BBBBBBBBBBBBBBBBBBBB.CCCCCCCCCCCCCCCCCCCC"
SECRET_TITLE = "acme secret roadmap"

BATCH = {
    "machine": {"id": "6f1c", "name": "acme-laptop", "os": "darwin"},
    "events": [
        {
            "seq": 1,
            "type": "task.created",
            "at": "2026-12-16T19:48:29Z",
            "app": {
                "name": "storefront",
                "remote": "https://github.com/acme/storefront.git",
            },
            "data": {"task_id": "T-1", "title": SECRET_TITLE},
        }
    ],
}


class FakeLive:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.push_result: LiveBatchResult | Exception = LiveBatchResult(
            accepted=38,
            duplicates=2,
            rejected=[{"seq": 5, "reason": "sharing_off"}],
            last_seq=60,
        )
        self.status_result: LiveStatus | Exception = LiveStatus(
            can_publish=True,
            projects=[
                {"id": "p1", "name": "storefront", "enabled": True},
                {"id": "p2", "name": "billing", "enabled": False},
            ],
        )

    def live_push(self, body, organization=None):
        self.sent.append(body)

        if isinstance(self.push_result, Exception):
            raise self.push_result

        return self.push_result

    def live_status(self, organization=None):
        if isinstance(self.status_result, Exception):
            raise self.status_result

        return self.status_result


@pytest.fixture
def fake(monkeypatch):
    found = FakeLive()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


@pytest.fixture
def batch(tmp_path):
    path = tmp_path / "batch.json"
    path.write_text(json.dumps(BATCH), encoding="utf-8")

    return path


def push(*args: str):
    return CliRunner().invoke(app, ["live", "push", *args])


def status(*args: str):
    return CliRunner().invoke(app, ["live", "status", *args])


def test_push_prints_one_line_and_exits_zero(fake, batch):
    result = push("--file", str(batch))

    assert result.exit_code == 0
    assert "accepted 38, duplicates 2, rejected 1" in result.output
    assert fake.sent == [BATCH]


def test_push_with_rejected_events_still_exits_zero_and_names_them(fake, batch):
    result = push("--file", str(batch))

    assert result.exit_code == 0
    assert "seq 5" in result.output
    assert "sharing_off" in result.output


def test_push_json_prints_the_platform_answer(fake, batch):
    result = push("--file", str(batch), "--json")

    assert result.exit_code == 0
    assert json.loads(result.output) == {
        "accepted": 38,
        "duplicates": 2,
        "rejected": [{"seq": 5, "reason": "sharing_off"}],
        "last_seq": 60,
    }


def test_push_keeps_the_file(fake, batch):
    push("--file", str(batch))

    assert batch.exists()
    assert json.loads(batch.read_text(encoding="utf-8")) == BATCH


@pytest.mark.parametrize("flag", [[], ["--json"]])
def test_push_without_write_scope_exits_three(fake, batch, flag):
    fake.push_result = RemoteError(403, f"forbidden {TOKEN}")

    result = push("--file", str(batch), *flag)

    assert result.exit_code == 3


def test_push_rejected_as_too_large_exits_four(fake, batch):
    fake.push_result = RemoteError(413, "batch_too_large")

    assert push("--file", str(batch)).exit_code == 4


def test_push_rate_limited_exits_five_and_says_when_to_retry(fake, batch):
    fake.push_result = RemoteError(429, "rate limited", retry_after=17)

    result = push("--file", str(batch))

    assert result.exit_code == 5
    assert "17" in result.output


def test_push_rate_limited_json_carries_retry_after(fake, batch):
    fake.push_result = RemoteError(429, "rate limited", retry_after=17)

    result = push("--file", str(batch), "--json")

    assert result.exit_code == 5
    assert json.loads(result.output)["retry_after"] == 17


@pytest.mark.parametrize(
    "error",
    [
        RemoteError(500, "boom"),
        RemoteError(404, "missing"),
        ActionPlatformError("not logged in"),
    ],
)
def test_push_any_other_failure_exits_one(fake, batch, error):
    fake.push_result = error

    assert push("--file", str(batch)).exit_code == 1


def test_push_missing_file_exits_two(fake, tmp_path):
    result = push("--file", str(tmp_path / "nope.json"))

    assert result.exit_code == 2
    assert fake.sent == []


def test_push_not_json_exits_two_without_echoing_the_file(fake, tmp_path):
    path = tmp_path / "batch.json"
    path.write_text(f"not json {SECRET_TITLE}", encoding="utf-8")

    result = push("--file", str(path))

    assert result.exit_code == 2
    assert SECRET_TITLE not in result.output
    assert fake.sent == []


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"machine": {}},
        {"events": []},
        {"machine": "m", "events": []},
        {"machine": {}, "events": {}},
    ],
)
def test_push_wrong_shape_exits_two(fake, tmp_path, body):
    path = tmp_path / "batch.json"
    path.write_text(json.dumps(body), encoding="utf-8")

    assert push("--file", str(path)).exit_code == 2
    assert fake.sent == []


def test_push_file_over_256_kb_exits_four_before_sending(fake, tmp_path):
    path = tmp_path / "batch.json"
    path.write_text(
        json.dumps({"machine": {}, "events": [], "pad": "x" * (256 * 1024)}),
        encoding="utf-8",
    )

    result = push("--file", str(path))

    assert result.exit_code == 4
    assert fake.sent == []


def test_push_more_than_500_events_exits_four_before_sending(fake, tmp_path):
    path = tmp_path / "batch.json"
    path.write_text(json.dumps({"machine": {}, "events": [0] * 501}), encoding="utf-8")

    assert push("--file", str(path)).exit_code == 4
    assert fake.sent == []


def test_push_never_prints_the_token_or_the_file_on_error(fake, batch):
    fake.push_result = RemoteError(500, f"upstream echoed {TOKEN} and {SECRET_TITLE}")

    result = push("--file", str(batch), "--json")

    assert result.exit_code == 1
    assert TOKEN not in result.output
    assert SECRET_TITLE not in result.output


def test_status_lists_each_project_with_sharing(fake):
    result = status()

    assert result.exit_code == 0
    assert "can publish: yes" in result.output
    assert "storefront on" in result.output
    assert "billing off" in result.output


def test_status_json_shape(fake):
    result = status("--json")

    assert result.exit_code == 0
    assert json.loads(result.output) == {
        "can_publish": True,
        "projects": [
            {"id": "p1", "name": "storefront", "enabled": True},
            {"id": "p2", "name": "billing", "enabled": False},
        ],
    }


def test_status_exits_three_when_the_token_cannot_publish(fake):
    fake.status_result = LiveStatus(can_publish=False, projects=[])

    assert status().exit_code == 3
    assert status("--json").exit_code == 3


def test_status_refused_by_the_platform_exits_three(fake):
    fake.status_result = RemoteError(403, "forbidden")

    assert status().exit_code == 3


def test_status_other_failure_exits_one(fake):
    fake.status_result = RemoteError(500, "boom")

    assert status().exit_code == 1


def test_profile_option_selects_the_profile(fake, batch, monkeypatch):
    monkeypatch.delenv("AP_PROFILE", raising=False)

    result = push("--file", str(batch), "--profile", "acme")

    assert result.exit_code == 0
    assert live_cmd.os.environ["AP_PROFILE"] == "acme"
    monkeypatch.delenv("AP_PROFILE", raising=False)


def test_an_invalid_profile_is_refused_before_sending(fake, batch, monkeypatch):
    monkeypatch.delenv("AP_PROFILE", raising=False)

    result = push("--file", str(batch), "--profile", "../x")

    assert result.exception is not None
    assert fake.sent == []
    monkeypatch.delenv("AP_PROFILE", raising=False)


def test_help_documents_the_file_shape_and_the_exit_codes():
    result = CliRunner().invoke(app, ["live", "push", "--help"])

    assert result.exit_code == 0
    for word in ("events", "machine", "256 KB", "rate limited", "write scope"):
        assert word in " ".join(result.output.split())
