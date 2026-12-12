from __future__ import annotations

import unittest
from unittest import mock

from sqlalchemy.pool import NullPool, QueuePool

from app.core.db.database import Database
from app.core.db.locks import NamedLocks

URL = "postgresql+psycopg://ap:secret@db.invalid:5432/ap"


class LockEngineTest(unittest.TestCase):
    def setUp(self):
        try:
            self.database = Database(URL)
        except ImportError:
            self.skipTest("psycopg is not installed")

        self.addCleanup(self.database.dispose)

    def test_locks_use_unpooled_connections_apart_from_the_work_pool(self):
        locks = self.database.lock_engine

        self.assertIsInstance(self.database.engine.pool, QueuePool)
        self.assertIsInstance(locks.pool, NullPool)
        self.assertIsNot(locks, self.database.engine)
        self.assertIs(self.database.lock_engine, locks)

    def test_a_held_lock_takes_no_slot_of_the_work_pool(self):
        connection = mock.MagicMock()
        connection.scalar.return_value = True
        fake = mock.MagicMock()
        fake.connect.return_value.__enter__.return_value = connection

        with (
            mock.patch.object(Database, "lock_engine", fake),
            mock.patch.object(self.database.engine, "connect") as pooled,
            NamedLocks(self.database).hold(["deploy:a1"]) as held,
        ):
            self.assertTrue(held)
            pooled.assert_not_called()

        fake.connect.assert_called_once()


class SqliteLockEngineTest(unittest.TestCase):
    def test_sqlite_shares_its_one_engine(self):
        database = Database("sqlite://")
        self.addCleanup(database.dispose)

        self.assertIs(database.lock_engine, database.engine)
