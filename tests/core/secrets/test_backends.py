"""Secret backends: the interface, discovery through the entry-point group and the in-memory fake the tests plug in."""

from __future__ import annotations

import unittest
from unittest import mock

from action_platform.core.secrets import (
    GROUP,
    SecretBackend,
    SecretBackendError,
    SecretRef,
    backend_class,
    backends,
    packages,
)
from action_platform.testing.secrets import (
    SLUG,
    MemorySecretBackend,
    plug_memory_backend,
)

REF = SecretRef("a1", "prod", "DB_URL")


class NotABackend:
    pass


class DiscoveryTest(unittest.TestCase):
    def test_the_group_is_the_secret_backend_one(self):
        self.assertEqual(GROUP, "action_platform.secret_backend")

    def test_only_real_backends_are_discovered(self):
        with mock.patch(
            "action_platform.core.module.load_secret_backends",
            return_value={SLUG: MemorySecretBackend, "bad": NotABackend},
        ):
            self.assertEqual(backends(), {SLUG: MemorySecretBackend})

    def test_no_backend_is_built_in(self):
        with mock.patch(
            "action_platform.core.module.load_secret_backends", return_value={}
        ):
            self.assertEqual(backends(), {})
            self.assertEqual(packages().get("aws-ssm"), None)

    def test_a_plugin_backend_reports_its_own_package(self):
        with (
            mock.patch(
                "action_platform.core.module.load_secret_backends",
                return_value={"aws-ssm": MemorySecretBackend},
            ),
            mock.patch(
                "action_platform.core.module.provider_packages",
                return_value={"aws-ssm": "apx-aws"},
            ),
        ):
            self.assertIs(backend_class("aws-ssm"), MemorySecretBackend)
            self.assertEqual(packages()["aws-ssm"], "apx-aws")

    def test_an_uninstalled_backend_names_the_installed_ones(self):
        with plug_memory_backend():
            with self.assertRaisesRegex(SecretBackendError, "installed: memory"):
                backend_class("aws-ssm")

            self.assertIs(backend_class(SLUG), MemorySecretBackend)

    def test_the_loader_reads_the_group(self):
        with mock.patch(
            "action_platform.core.module.load_providers", return_value={}
        ) as loaded:
            backends()

        loaded.assert_called_once_with(GROUP)


class MemoryBackendTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(plug_memory_backend())
        self.backend = MemorySecretBackend({"region": "x"})

    def test_it_is_a_secret_backend(self):
        self.assertIsInstance(self.backend, SecretBackend)
        self.assertEqual(self.backend.settings, {"region": "x"})

    def test_put_get_list_metadata_delete(self):
        first = self.backend.put(REF, "one")
        second = self.backend.put(REF, "two")

        self.assertEqual((first.version, second.version), ("1", "2"))
        self.assertEqual(self.backend.get(REF), "two")
        self.assertEqual([m.ref for m in self.backend.list("a1", "prod")], [REF])
        self.assertEqual(self.backend.metadata(REF).version, "2")

        self.backend.delete(REF)

        self.assertIsNone(self.backend.metadata(REF))

        with self.assertRaises(SecretBackendError):
            self.backend.get(REF)

    def test_a_refused_scope_raises(self):
        self.backend.refused.add("prod")

        with self.assertRaises(SecretBackendError):
            self.backend.put(REF, "v")

    def test_the_default_check_says_there_is_none(self):
        class Bare(MemorySecretBackend):
            check = SecretBackend.check

        self.assertFalse(Bare({}).check().ok)
        self.assertTrue(self.backend.check().ok)
