"""When a freeze holds: one-off and weekly windows in the organization's wall clock, what they cover, and how they fall on each day."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.modules.governance.services.freezes import Band, Window, bands, holding

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
PROD = frozenset({"high", "critical"})


def weekend(**overrides) -> Window:
    values = {
        "id": "w",
        "name": "Weekend",
        "starts_at": datetime(2026, 11, 6, 18, 0),
        "ends_at": datetime(2026, 11, 9, 8, 0),
        "repeat": "weekly",
        "criticalities": PROD,
    }

    return Window(**{**values, **overrides})


def at_utc(*args: int) -> datetime:
    return datetime(*args)


class WeeklyTest(unittest.TestCase):
    def held(self, window: Window, local: datetime) -> bool:
        return window.occurrence_at(local) is not None

    def test_a_weekly_window_holds_every_week_across_midnight(self):
        window = weekend()

        self.assertTrue(self.held(window, datetime(2026, 11, 27, 18, 0)))
        self.assertTrue(self.held(window, datetime(2026, 11, 28, 0, 0)))
        self.assertTrue(self.held(window, datetime(2026, 11, 29, 23, 59)))
        self.assertTrue(self.held(window, datetime(2026, 11, 30, 7, 59)))
        self.assertFalse(self.held(window, datetime(2026, 11, 30, 8, 0)))
        self.assertFalse(self.held(window, datetime(2026, 11, 27, 17, 59)))
        self.assertFalse(self.held(window, datetime(2026, 11, 25, 12, 0)))

    def test_a_weekly_window_never_holds_before_its_first_occurrence(self):
        self.assertFalse(self.held(weekend(), datetime(2026, 10, 31, 12, 0)))

    def test_a_window_without_repeat_holds_once(self):
        once = weekend(repeat="none")

        self.assertTrue(self.held(once, datetime(2026, 11, 7, 12, 0)))
        self.assertFalse(self.held(once, datetime(2026, 11, 14, 12, 0)))

    def test_it_lifts_at_the_end_of_the_occurrence_in_force(self):
        self.assertEqual(
            weekend().until(datetime(2026, 11, 28, 3, 0)), datetime(2026, 11, 30, 8, 0)
        )
        self.assertIsNone(weekend().until(datetime(2026, 11, 26, 3, 0)))


class ZoneTest(unittest.TestCase):
    def test_the_window_is_read_in_the_organization_zone(self):
        window = weekend()

        self.assertEqual(
            holding(
                [window], "a1", "p1", "high", at_utc(2026, 11, 27, 20, 30), SAO_PAULO
            ),
            [],
        )
        self.assertEqual(
            holding(
                [window], "a1", "p1", "high", at_utc(2026, 11, 27, 21, 0), SAO_PAULO
            ),
            [window],
        )
        self.assertEqual(
            holding(
                [window], "a1", "p1", "high", at_utc(2026, 11, 30, 10, 59), SAO_PAULO
            ),
            [window],
        )
        self.assertEqual(
            holding(
                [window], "a1", "p1", "high", at_utc(2026, 11, 30, 11, 0), SAO_PAULO
            ),
            [],
        )

    def test_utc_is_read_as_is(self):
        self.assertEqual(
            holding(
                [weekend()],
                "a1",
                "p1",
                "high",
                at_utc(2026, 11, 27, 18, 0),
                timezone.utc,
            ),
            [weekend()],
        )


class CoverTest(unittest.TestCase):
    moment = at_utc(2026, 11, 28, 12, 0)

    def held(
        self,
        window: Window,
        app: str = "a1",
        project: str = "p1",
        criticality: str = "high",
    ) -> bool:
        return bool(
            holding([window], app, project, criticality, self.moment, timezone.utc)
        )

    def test_only_the_criticalities_it_names(self):
        self.assertTrue(self.held(weekend(), criticality="critical"))
        self.assertFalse(self.held(weekend(), criticality="medium"))
        self.assertFalse(self.held(weekend(), criticality="test"))
        self.assertFalse(self.held(weekend(criticalities=frozenset())))

    def test_only_the_apps_it_names_and_every_app_when_none(self):
        self.assertTrue(self.held(weekend(), app="a9"))
        self.assertTrue(self.held(weekend(app_ids=frozenset({"a1"}))))
        self.assertFalse(self.held(weekend(app_ids=frozenset({"a1"})), app="a2"))

    def test_a_project_freeze_holds_only_its_project(self):
        self.assertTrue(self.held(weekend(project_id="p1")))
        self.assertFalse(self.held(weekend(project_id="p1"), project="p2"))

    def test_a_window_switched_off_holds_nothing(self):
        self.assertFalse(self.held(weekend(enabled=False)))


class BandTest(unittest.TestCase):
    def test_a_weekly_window_falls_as_from_all_day_and_until(self):
        window = weekend()

        self.assertEqual(
            bands(window, date(2026, 11, 27)), [Band("w", "Weekend", "18:00", None)]
        )
        self.assertEqual(
            bands(window, date(2026, 11, 28)), [Band("w", "Weekend", None, None)]
        )
        self.assertEqual(
            bands(window, date(2026, 11, 29)), [Band("w", "Weekend", None, None)]
        )
        self.assertEqual(
            bands(window, date(2026, 11, 30)), [Band("w", "Weekend", None, "08:00")]
        )
        self.assertEqual(bands(window, date(2026, 11, 25)), [])

    def test_a_window_inside_one_day_starts_and_ends_on_it(self):
        window = weekend(
            repeat="none",
            starts_at=datetime(2026, 12, 9, 10, 0),
            ends_at=datetime(2026, 12, 9, 12, 30),
        )

        self.assertEqual(
            bands(window, date(2026, 12, 9)), [Band("w", "Weekend", "10:00", "12:30")]
        )
        self.assertEqual(bands(window, date(2026, 12, 10)), [])

    def test_a_day_can_see_one_occurrence_lift_and_the_next_begin(self):
        window = weekend(
            starts_at=datetime(2026, 11, 2, 18, 0), ends_at=datetime(2026, 11, 9, 6, 0)
        )

        self.assertEqual(
            bands(window, date(2026, 11, 16)),
            [Band("w", "Weekend", None, "06:00"), Band("w", "Weekend", "18:00", None)],
        )
