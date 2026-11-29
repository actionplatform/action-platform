from __future__ import annotations

import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core.shared.clock import day_start, zone_of


class ZoneOfTest(unittest.TestCase):
    def test_a_known_iana_name_resolves(self):
        self.assertEqual(zone_of("America/Sao_Paulo"), ZoneInfo("America/Sao_Paulo"))

    def test_absent_or_blank_is_utc(self):
        for value in (None, "", "   "):
            self.assertEqual(zone_of(value), timezone.utc)

    def test_an_invalid_name_is_utc(self):
        for value in ("Mars/Olympus", "../etc/passwd", "UTC+3", "x" * 500):
            self.assertEqual(zone_of(value), timezone.utc)


class DayStartTest(unittest.TestCase):
    def test_utc_starts_at_utc_midnight(self):
        moment = datetime(2026, 11, 28, 22, 30)

        self.assertEqual(day_start(moment, timezone.utc), datetime(2026, 11, 28))

    def test_utc_minus_3_late_evening_is_still_the_same_local_day(self):
        moment = datetime(2026, 11, 28, 22, 30)

        self.assertEqual(
            day_start(moment, ZoneInfo("America/Sao_Paulo")),
            datetime(2026, 11, 28, 3, 0),
        )

    def test_utc_minus_3_after_utc_midnight_is_still_the_previous_local_day(self):
        moment = datetime(2026, 11, 29, 1, 0)

        self.assertEqual(
            day_start(moment, ZoneInfo("America/Sao_Paulo")),
            datetime(2026, 11, 28, 3, 0),
        )

    def test_utc_plus_offset_starts_before_utc_midnight(self):
        moment = datetime(2026, 11, 28, 20, 0)

        self.assertEqual(
            day_start(moment, ZoneInfo("Asia/Tokyo")), datetime(2026, 11, 28, 15, 0)
        )

    def test_dst_spring_forward_day_is_shifted_by_the_offset_then_in_force(self):
        zone = ZoneInfo("America/New_York")

        self.assertEqual(
            day_start(datetime(2026, 3, 8, 18, 0), zone), datetime(2026, 3, 8, 5, 0)
        )
        self.assertEqual(
            day_start(datetime(2026, 3, 9, 18, 0), zone), datetime(2026, 3, 9, 4, 0)
        )

    def test_dst_fall_back_day_is_shifted_by_the_offset_then_in_force(self):
        zone = ZoneInfo("America/New_York")

        self.assertEqual(
            day_start(datetime(2026, 11, 1, 18, 0), zone), datetime(2026, 11, 1, 4, 0)
        )
        self.assertEqual(
            day_start(datetime(2026, 11, 2, 18, 0), zone), datetime(2026, 11, 2, 5, 0)
        )
