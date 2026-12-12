from __future__ import annotations

import unittest
from unittest import mock

from app.api.ratelimit import Lockout
from app.core.db.counters import MemoryCounters
from tests.test_auth import AuthCase


class LockoutTest(AuthCase):
    def sign_in(self, password, email="ana@example.com"):
        return self.client.post(
            "/api/auth/sign-in", json={"email": email, "password": password}
        )

    def test_wrong_passwords_lock_the_account_before_the_address_limit(self):
        self.sign_up()

        codes = [self.sign_in("nope").status_code for _ in range(5)]
        locked = self.sign_in("password1")

        self.assertEqual(codes, [401] * 5)
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked.json()["error"], "account_locked")

    def test_other_accounts_stay_open(self):
        self.sign_up()

        for _ in range(5):
            self.sign_in("nope", email="ghost@example.com")

        self.assertEqual(self.sign_in("password1").status_code, 200)

    def test_a_right_password_clears_the_count(self):
        self.sign_up()

        for _ in range(4):
            self.sign_in("nope")
        self.assertEqual(self.sign_in("password1").status_code, 200)
        for _ in range(4):
            self.sign_in("nope")

        self.assertEqual(self.sign_in("password1").status_code, 200)

    def test_wrong_current_passwords_on_change_count_too(self):
        token = self.sign_up().json()["session"]["token"]

        for _ in range(5):
            self.client.post(
                "/api/auth/password/change",
                json={"current_password": "nope", "new_password": "new-password1"},
                headers=self.h(token),
            )

        self.assertEqual(self.sign_in("password1").status_code, 429)


class LockoutWindowTest(unittest.TestCase):
    def test_opens_after_the_cooldown(self):
        lockout = Lockout("test", 2, 60, 300, MemoryCounters())

        with mock.patch("app.api.ratelimit.time.time", return_value=0.0):
            lockout.fail("a")
            lockout.fail("a")
            self.assertTrue(lockout.locked("a"))

        with mock.patch("app.api.ratelimit.time.time", return_value=301.0):
            self.assertFalse(lockout.locked("a"))

    def test_failures_outside_the_window_do_not_add_up(self):
        lockout = Lockout("test", 2, 60, 300, MemoryCounters())

        with mock.patch("app.api.ratelimit.time.time", return_value=0.0):
            lockout.fail("a")

        with mock.patch("app.api.ratelimit.time.time", return_value=61.0):
            lockout.fail("a")
            self.assertFalse(lockout.locked("a"))
