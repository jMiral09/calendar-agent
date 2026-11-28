import json
import unittest
from unittest.mock import patch

from agent.tools import calendar_day_bounds, parse_local_event_datetime, propose_event


class CalendarToolTests(unittest.TestCase):
    def test_calendar_day_bounds_use_manila_midnight(self):
        start, end = calendar_day_bounds("2026-03-10")

        self.assertEqual(start.isoformat(), "2026-03-09T16:00:00+00:00")
        self.assertEqual(end.isoformat(), "2026-03-10T16:00:00+00:00")

    def test_event_datetime_uses_manila_timezone(self):
        event_start = parse_local_event_datetime("2026-03-10", "09:30")

        self.assertEqual(event_start.isoformat(), "2026-03-10T09:30:00+08:00")

    def test_propose_event_returns_details_without_creating_event(self):
        with patch("agent.tools.get_calendar_service") as get_calendar_service:
            proposal = propose_event.invoke({
                "title": "Standup",
                "date": "2026-03-10",
                "time": "09:30",
            })

        self.assertEqual(json.loads(proposal), {
            "title": "Standup",
            "date": "2026-03-10",
            "time": "09:30",
        })
        get_calendar_service.assert_not_called()

    def test_invalid_calendar_date_is_rejected(self):
        with self.assertRaises(ValueError):
            calendar_day_bounds("03/10/2026")


if __name__ == "__main__":
    unittest.main()
