import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "dokploy_deploy.py"
spec = importlib.util.spec_from_file_location("dokploy_deploy", SCRIPT)
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class FakeDokploy:
    def __init__(self, current, statuses):
        self.current = current
        self.statuses = list(statuses)
        self.updates = []

    def one(self, compose_id):
        return self.current

    def ship(self, update, timeout):
        self.updates.append(update)

        return {"status": self.statuses.pop(0)}


def current():
    return {
        "composeId": "c1",
        "sourceType": "github",
        "branch": "api/v1.0.0",
        "env": "AP_IMAGE_API=repo/api:1.0.0\nAP_IMAGE_WORKER=repo/worker:1.0.0\nAP_IMAGE_WEB=repo/web:2.0.0\nOTHER=x",
    }


def run(monkeypatch, fake, codes, component="api"):
    monkeypatch.setenv("DOKPLOY_API_KEY", "k")
    monkeypatch.setattr(deploy, "Dokploy", lambda host, key: fake)
    monkeypatch.setattr(deploy, "status_of", lambda url: codes[url])
    monkeypatch.setattr(deploy.time, "sleep", lambda seconds: None)

    return deploy.main(
        [
            "--host",
            "panel.test",
            "--compose-id",
            "c1",
            "--component",
            component,
            "--version",
            "1.1.0",
            "--health",
            "https://api.test/v1=401",
            "--health",
            "https://web.test=200",
            "--attempts",
            "2",
        ]
    )


def test_pin_moves_only_the_images_of_the_component():
    env = deploy.pin(current()["env"], "api", "1.1.0")

    assert deploy.read_env(env) == {
        "AP_IMAGE_API": "repo/api:1.1.0",
        "AP_IMAGE_WORKER": "repo/worker:1.1.0",
        "AP_IMAGE_WEB": "repo/web:2.0.0",
        "OTHER": "x",
    }


def test_a_healthy_deploy_pins_the_release_and_its_tag(monkeypatch):
    fake = FakeDokploy(current(), ["done"])

    code = run(monkeypatch, fake, {"https://api.test/v1": 401, "https://web.test": 200})

    assert code == 0
    assert fake.updates[0]["branch"] == "api/v1.1.0"
    assert "AP_IMAGE_API=repo/api:1.1.0" in fake.updates[0]["env"]


def test_a_web_release_keeps_the_compose_ref(monkeypatch):
    fake = FakeDokploy(current(), ["done"])

    code = run(
        monkeypatch, fake, {"https://api.test/v1": 401, "https://web.test": 200}, "web"
    )

    assert code == 0
    assert "branch" not in fake.updates[0]
    assert "AP_IMAGE_WEB=repo/web:1.1.0" in fake.updates[0]["env"]


def test_an_unhealthy_deploy_rolls_back_and_fails(monkeypatch):
    fake = FakeDokploy(current(), ["done", "done"])

    code = run(monkeypatch, fake, {"https://api.test/v1": 502, "https://web.test": 200})

    assert code == 1
    assert fake.updates[1] == {
        "composeId": "c1",
        "env": current()["env"],
        "autoDeploy": False,
        "branch": "api/v1.0.0",
    }


def test_a_failed_deploy_rolls_back_and_fails(monkeypatch):
    fake = FakeDokploy(current(), ["error", "done"])

    code = run(monkeypatch, fake, {"https://api.test/v1": 401, "https://web.test": 200})

    assert code == 1
    assert len(fake.updates) == 2


def test_a_health_check_needs_a_status():
    with pytest.raises(deploy.DeployError):
        deploy.parse_checks(["https://api.test"])


def test_a_deploy_that_raises_still_rolls_back(monkeypatch):
    fake = FakeDokploy(current(), ["done"])
    ship = fake.ship

    def broken(update, timeout):
        if not fake.updates:
            fake.updates.append(update)
            raise deploy.DeployError("timed out")

        return ship(update, timeout)

    fake.ship = broken

    code = run(monkeypatch, fake, {"https://api.test/v1": 401, "https://web.test": 200})

    assert code == 1
    assert fake.updates[1]["branch"] == "api/v1.0.0"
