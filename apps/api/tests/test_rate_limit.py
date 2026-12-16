from __future__ import annotations

from unittest import mock

from sqlalchemy import func, select

from action_platform.testing.fixtures import TempCase
from app.api.ratelimit import Lockout, RateLimiter
from app.core.db import Database
from app.core.db.counters import DatabaseCounters
from app.core.db.models import RateLimitCounter
from tests.support import migrated_url
from tests.test_auth import AuthCase

NOW = "app.api.ratelimit.time.time"


class TwoWorkersCase(TempCase):
    def setUp(self):
        super().setUp()
        url = migrated_url(self.tmp_path / "limits.db")
        self.first = Database(url)
        self.second = Database(url)
        self.addCleanup(self.first.dispose)
        self.addCleanup(self.second.dispose)

    def pair(self, limit: int, window: float) -> tuple[RateLimiter, RateLimiter]:
        return (
            RateLimiter("reads", limit, window, DatabaseCounters(self.first)),
            RateLimiter("reads", limit, window, DatabaseCounters(self.second)),
        )

    def rows(self) -> int:
        with self.first.session() as session:
            return int(
                session.scalar(select(func.count()).select_from(RateLimitCounter))
            )


class SharedRateLimitTest(TwoWorkersCase):
    def test_two_workers_share_one_limit(self):
        one, two = self.pair(3, 60)

        with mock.patch(NOW, return_value=1000.0):
            answers = [one.allow("t"), two.allow("t"), one.allow("t"), two.allow("t")]

        self.assertEqual(answers, [True, True, True, False])

    def test_keys_and_names_count_apart(self):
        one, two = self.pair(1, 60)
        other = RateLimiter("sign-in", 1, 60, DatabaseCounters(self.second))

        with mock.patch(NOW, return_value=1000.0):
            self.assertTrue(one.allow("a"))
            self.assertTrue(two.allow("b"))
            self.assertTrue(other.allow("a"))
            self.assertFalse(two.allow("a"))

    def test_a_new_window_opens_and_drops_the_old_one(self):
        one, two = self.pair(1, 60)

        with mock.patch(NOW, return_value=1000.0):
            one.allow("t")
            self.assertFalse(two.allow("t"))

        with mock.patch(NOW, return_value=1060.0):
            self.assertTrue(two.allow("t"))

        self.assertEqual(self.rows(), 1)

    def test_a_restart_keeps_the_count(self):
        one, _ = self.pair(1, 60)

        with mock.patch(NOW, return_value=1000.0):
            one.allow("t")
            self.first.dispose()
            restarted = RateLimiter(
                "reads", 1, 60, DatabaseCounters(Database(self.first.url))
            )

            self.assertFalse(restarted.allow("t"))


class SharedLockoutTest(TwoWorkersCase):
    def pair_lockouts(self) -> tuple[Lockout, Lockout]:
        return (
            Lockout("account", 2, 60, 300, DatabaseCounters(self.first)),
            Lockout("account", 2, 60, 300, DatabaseCounters(self.second)),
        )

    def test_failures_on_two_workers_lock_the_key_for_both(self):
        one, two = self.pair_lockouts()

        with mock.patch(NOW, return_value=1000.0):
            one.fail("ana")
            two.fail("ana")

            self.assertTrue(one.locked("ana"))
            self.assertTrue(two.locked("ana"))
            self.assertFalse(one.locked("bia"))

        with mock.patch(NOW, return_value=1301.0):
            self.assertFalse(two.locked("ana"))

    def test_a_success_on_one_worker_clears_the_count_on_the_other(self):
        one, two = self.pair_lockouts()

        with mock.patch(NOW, return_value=1000.0):
            one.fail("ana")
            two.succeed("ana")
            one.fail("ana")

            self.assertFalse(two.locked("ana"))


class InvitationLimitsTest(AuthCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch("app.api.ratelimit._moment", return_value=1_000_020.0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_opening_invitations_is_rate_limited_per_address(self):
        codes = [
            self.client.get(
                "/api/auth/invitations/missing", headers={"X-Forwarded-For": "10.0.0.7"}
            ).status_code
            for _ in range(31)
        ]

        self.assertEqual(codes[:30], [404] * 30)
        self.assertEqual(codes[30], 429)

    def test_verifying_an_invitation_login_is_rate_limited(self):
        token = self.sign_up().json()["session"]["token"]
        codes = [
            self.client.post(
                "/api/auth/invitations/missing/verify/callback",
                json={"code": "c", "state": "s"},
                headers=self.h(token),
            ).status_code
            for _ in range(11)
        ]

        self.assertNotIn(429, codes[:10])
        self.assertEqual(codes[10], 429)
