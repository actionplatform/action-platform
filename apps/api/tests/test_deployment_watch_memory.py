import gc
import unittest
import weakref

from app.core.db import Database
from app.services.security import watch_deployments


class WatchDeploymentsMemoryTest(unittest.TestCase):
    def test_the_database_is_freed_once_nothing_else_holds_it(self):
        database = Database("sqlite://")
        reference = weakref.ref(database)
        watch_deployments(database)
        database.dispose()
        del database
        gc.collect()

        self.assertIsNone(reference())
