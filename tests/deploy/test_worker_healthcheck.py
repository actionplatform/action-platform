"""deploy compose files — each worker reports its heartbeat as its healthcheck."""

import unittest
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"
FILES = {
    DEPLOY / "docker-compose.yml": {"worker": "worker", "worker-sync": "worker-sync"},
    DEPLOY / "dokploy" / "docker-compose.yml": {
        "ap-worker": "worker",
        "ap-worker-sync": "worker-sync",
    },
}


def service(text: str, name: str) -> str:
    return text.split(f"\n  {name}:\n")[1].split("\n\n")[0]


class WorkerHealthcheckTest(unittest.TestCase):
    def test_each_worker_checks_its_own_name(self):
        for path, workers in FILES.items():
            text = path.read_text(encoding="utf-8")

            for name, worker in workers.items():
                body = service(text, name)

                self.assertIn(
                    f'test: ["CMD", "action-platform-api", "worker", "--check", "--name", "{worker}"]',
                    body,
                    (path, name),
                )
                self.assertIn(f'"--name", "{worker}"]', body, (path, name))

    def test_the_worker_takes_every_kind_but_what_the_sync_worker_takes(self):
        sweeps = '"sync,sync_sweep,protection_sweep"'

        for path, workers in FILES.items():
            worker, sync = (
                service(path.read_text(encoding="utf-8"), name) for name in workers
            )

            self.assertIn(f'"--exclude-kinds", {sweeps}', worker, path)
            self.assertNotIn('"--kinds"', worker, path)
            self.assertIn(f'"--kinds", {sweeps}', sync, path)
