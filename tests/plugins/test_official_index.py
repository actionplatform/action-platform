import json
from unittest import mock

from action_platform.plugins import installer
from action_platform.plugins.state import (
    LEGACY_OFFICIAL_INDEX,
    OFFICIAL_INDEX,
    PluginState,
)
from action_platform.testing.fixtures import TempCase


class OfficialIndexTest(TempCase):
    def test_lookup_reads_the_shipped_index_without_the_network(self):
        state = PluginState(file=self.tmp_path / "plugins.json")

        with mock.patch.object(installer, "fetch") as fetch:
            index, entry = installer.lookup(state, "dokploy")

        fetch.assert_not_called()
        self.assertEqual(index, OFFICIAL_INDEX)
        self.assertTrue(entry.pypi)

    def test_a_saved_raw_index_url_becomes_the_shipped_index(self):
        file = self.tmp_path / "plugins.json"
        file.write_text(
            json.dumps({"indexes": [LEGACY_OFFICIAL_INDEX, OFFICIAL_INDEX]}),
            encoding="utf-8",
        )

        self.assertEqual(PluginState.load(file).indexes, [OFFICIAL_INDEX])

    def test_an_unsafe_slug_finds_nothing(self):
        state = PluginState(file=self.tmp_path / "plugins.json")

        with self.assertRaises(installer.PluginError):
            installer.lookup(state, "../index")
