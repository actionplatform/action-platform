from __future__ import annotations

import unittest
from unittest import mock

from sqlalchemy import create_engine
from sqlalchemy.dialects import mysql, postgresql
from sqlalchemy.sql import ClauseElement

from app.core.db.database import Database
from app.core.db.locks import NAMESPACE, get_lock, release_lock, try_advisory_lock
from app.repositories.jobs import JobStore


def rendered(statement: ClauseElement, dialect: object) -> str:
    return str(
        statement.compile(dialect=dialect, compile_kwargs={"literal_binds": True})
    )


class AdvisoryLockTest(unittest.TestCase):
    def test_postgres_lock_is_namespaced_and_hashed(self) -> None:
        self.assertEqual(
            rendered(try_advisory_lock("deploy:a:prod"), postgresql.dialect()),
            f"SELECT pg_try_advisory_xact_lock(CAST({NAMESPACE} AS INTEGER), "
            "hashtext('deploy:a:prod')) AS pg_try_advisory_xact_lock_1",
        )

    def test_mysql_lock_does_not_wait(self) -> None:
        self.assertEqual(
            rendered(get_lock("ap:x"), mysql.dialect()),
            "SELECT get_lock('ap:x', 0) AS get_lock_1",
        )

    def test_mysql_release(self) -> None:
        self.assertEqual(
            rendered(release_lock("ap:x"), mysql.dialect()),
            "SELECT release_lock('ap:x') AS release_lock_1",
        )


class ReachableTest(unittest.TestCase):
    def test_reachable_queries_the_database(self) -> None:
        database = mock.Mock(engine=create_engine("sqlite://"))

        self.assertTrue(Database.reachable(database))


class NotifyTest(unittest.TestCase):
    def test_notify_wakes_the_channel_without_payload(self) -> None:
        session = mock.Mock()

        JobStore(session).notify("ap_jobs")

        statement = session.execute.call_args.args[0]
        self.assertEqual(
            rendered(statement, postgresql.dialect()),
            "SELECT pg_notify('ap_jobs', '') AS pg_notify_1",
        )
