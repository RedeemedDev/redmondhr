"""Date rules for dashboard reminders."""
from __future__ import annotations

import unittest
from datetime import date, timedelta

from app.notifications import (
    LOOKBACK_DAYS,
    add_months,
    build_notifications,
    filter_dismissed,
    group_notifications,
)


TODAY = date(2026, 6, 15)


def person(**overrides):
    emp = {
        "id": 1,
        "name": "Pat Example",
        "role": "mover_year_1",
        "date_of_birth": None,
        "drivers_license_expiry": None,
        "health_card_expiry": None,
        "company_start_date": None,
    }
    emp.update(overrides)
    return emp


def of_kind(items, kind):
    return [item for item in items if item["kind"] == kind]


def only(items, kind):
    rows = of_kind(items, kind)
    if len(rows) != 1:
        raise AssertionError(f"expected 1 {kind}, got {rows}")
    return rows[0]


class ReminderDateTests(unittest.TestCase):
    def test_birthday_inside_lookback_is_overdue(self):
        passed = TODAY - timedelta(days=10)
        emp = person(date_of_birth=passed.replace(year=1990).isoformat())
        item = only(build_notifications([emp], window_days=30, today=TODAY), "birthday")
        self.assertEqual(item["status"], "overdue")
        self.assertEqual(item["event_date"], passed.replace(year=2026).isoformat())
        self.assertEqual(item["days"], -10)
        self.assertEqual(item["detail"], "turning 36")
        self.assertEqual(item["event_key"], f"birthday:1:{item['event_date']}")

    def test_birthday_lookback_boundary(self):
        inside = TODAY - timedelta(days=LOOKBACK_DAYS)
        outside = TODAY - timedelta(days=LOOKBACK_DAYS + 1)

        overdue = build_notifications(
            [person(date_of_birth=inside.replace(year=1990).isoformat())],
            window_days=30,
            today=TODAY,
        )
        self.assertEqual(only(overdue, "birthday")["event_date"], inside.isoformat())
        self.assertEqual(only(overdue, "birthday")["status"], "overdue")

        rolled = build_notifications(
            [person(date_of_birth=outside.replace(year=1990).isoformat())],
            window_days=30,
            today=TODAY,
        )
        self.assertEqual(of_kind(rolled, "birthday"), [])

        wide = build_notifications(
            [person(date_of_birth=outside.replace(year=1990).isoformat())],
            window_days=365,
            today=TODAY,
        )
        nxt = only(wide, "birthday")
        self.assertEqual(nxt["status"], "upcoming")
        self.assertEqual(nxt["event_date"], outside.replace(year=TODAY.year + 1).isoformat())

    def test_clearing_overdue_birthday_does_not_show_next_year_yet(self):
        passed = TODAY - timedelta(days=10)
        emp = person(date_of_birth=passed.replace(year=1990).isoformat())
        items = build_notifications([emp], window_days=30, today=TODAY)
        key = only(items, "birthday")["event_key"]
        left = filter_dismissed(items, {key})
        self.assertEqual(of_kind(left, "birthday"), [])

    def test_team_lead_raise_uses_promotion_date(self):
        start_anniv = TODAY + timedelta(days=10)
        promo_anniv = TODAY + timedelta(days=5)
        emp = person(
            id=7,
            role="team_lead",
            company_start_date=start_anniv.replace(year=start_anniv.year - 6).isoformat(),
        )
        promo = promo_anniv.replace(year=promo_anniv.year - 2).isoformat()
        items = build_notifications(
            [emp],
            window_days=30,
            today=TODAY,
            histories={7: [{"event_type": "promotion", "effective_date": promo}]},
        )
        raise_item = only(items, "raise")
        self.assertEqual(raise_item["event_date"], promo_anniv.isoformat())
        self.assertEqual(raise_item["detail"], "2 years as Team Lead")
        self.assertNotIn(start_anniv.isoformat(), {i["event_date"] for i in of_kind(items, "raise")})
        self.assertEqual(of_kind(items, "raise_missing_promo"), [])

    def test_latest_promotion_wins(self):
        promo_anniv = TODAY + timedelta(days=5)
        latest = promo_anniv.replace(year=promo_anniv.year - 2).isoformat()
        emp = person(id=3, role="team_lead", company_start_date="2014-01-01")
        items = build_notifications(
            [emp],
            window_days=30,
            today=TODAY,
            histories={
                3: [
                    {"event_type": "promotion", "effective_date": "2018-01-01"},
                    {"event_type": "wage", "effective_date": latest},
                    {"event_type": "promotion", "effective_date": latest},
                ]
            },
        )
        self.assertEqual(only(items, "raise")["event_date"], promo_anniv.isoformat())

    def test_missing_promotion_date_is_flagged(self):
        start_anniv = TODAY + timedelta(days=5)
        emp = person(
            id=4,
            name="Riley Brooks",
            role="team_lead",
            company_start_date=start_anniv.replace(year=start_anniv.year - 4).isoformat(),
            wage_history=[{"event_type": "wage", "effective_date": "2022-01-01"}],
        )
        items = build_notifications([emp], window_days=30, today=TODAY)
        flag = only(items, "raise_missing_promo")
        self.assertEqual(flag["label"], "Team Lead promotion date missing")
        self.assertEqual(flag["status"], "flag")
        self.assertEqual(flag["event_key"], "raise_missing_promo:4")
        self.assertEqual(of_kind(items, "raise"), [])

    def test_former_team_lead_falls_back_to_start_date(self):
        start_anniv = TODAY + timedelta(days=10)
        promo_anniv = TODAY + timedelta(days=5)
        emp = person(
            id=8,
            role="mover_year_2",
            company_start_date=start_anniv.replace(year=start_anniv.year - 6).isoformat(),
        )
        items = build_notifications(
            [emp],
            window_days=30,
            today=TODAY,
            histories={
                8: [
                    {
                        "event_type": "promotion",
                        "effective_date": promo_anniv.replace(year=promo_anniv.year - 2).isoformat(),
                    }
                ]
            },
        )
        raise_item = only(items, "raise")
        self.assertEqual(raise_item["event_date"], start_anniv.isoformat())
        self.assertEqual(raise_item["detail"], "6 years since start")
        self.assertEqual(of_kind(items, "milestone_tl"), [])
        self.assertEqual(of_kind(items, "raise_missing_promo"), [])

    def test_five_year_company_milestone_and_not_four(self):
        upcoming = TODAY + timedelta(days=10)
        hit = person(company_start_date=upcoming.replace(year=upcoming.year - 5).isoformat())
        item = only(build_notifications([hit], window_days=30, today=TODAY), "milestone")
        self.assertEqual(item["label"], "5 years at company")
        self.assertEqual(item["event_date"], upcoming.isoformat())
        self.assertEqual(item["event_key"], f"milestone:1:{upcoming.isoformat()}")

        miss = person(company_start_date=upcoming.replace(year=upcoming.year - 4).isoformat())
        self.assertEqual(of_kind(build_notifications([miss], window_days=30, today=TODAY), "milestone"), [])

    def test_milestone_lookback_then_rolls_forward(self):
        inside = TODAY - timedelta(days=LOOKBACK_DAYS)
        outside = TODAY - timedelta(days=LOOKBACK_DAYS + 1)
        overdue = build_notifications(
            [person(company_start_date=inside.replace(year=inside.year - 5).isoformat())],
            window_days=30,
            today=TODAY,
        )
        self.assertEqual(only(overdue, "milestone")["status"], "overdue")
        self.assertEqual(only(overdue, "milestone")["label"], "5 years at company")

        quiet = build_notifications(
            [person(company_start_date=outside.replace(year=outside.year - 5).isoformat())],
            window_days=30,
            today=TODAY,
        )
        self.assertEqual(of_kind(quiet, "milestone"), [])

    def test_team_lead_brackets_are_only_five_and_ten(self):
        soon = TODAY + timedelta(days=6)
        lead = person(
            id=9,
            role="team_lead",
            company_start_date="2010-01-01",
        )
        five = build_notifications(
            [lead],
            window_days=30,
            today=TODAY,
            histories={9: [{"event_type": "promotion", "effective_date": soon.replace(year=soon.year - 5).isoformat()}]},
        )
        bracket = only(five, "milestone_tl")
        self.assertEqual(bracket["label"], "New TL Bracket")
        self.assertEqual(bracket["detail"], "5 years as TL")
        self.assertEqual(bracket["event_key"], f"milestone_tl:9:{soon.isoformat()}")

        ten = build_notifications(
            [lead],
            window_days=30,
            today=TODAY,
            histories={9: [{"event_type": "promotion", "effective_date": soon.replace(year=soon.year - 10).isoformat()}]},
        )
        self.assertEqual(only(ten, "milestone_tl")["detail"], "10 years as TL")

        fifteen_promo = soon.replace(year=soon.year - 15).isoformat()
        none_later = build_notifications(
            [lead],
            window_days=30,
            today=TODAY,
            histories={9: [{"event_type": "promotion", "effective_date": fifteen_promo}]},
        )
        self.assertEqual(of_kind(none_later, "milestone_tl"), [])

    def test_team_lead_still_gets_company_milestone(self):
        company = TODAY + timedelta(days=12)
        promo = TODAY + timedelta(days=4)
        emp = person(
            id=11,
            role="team_lead",
            company_start_date=company.replace(year=company.year - 10).isoformat(),
        )
        items = build_notifications(
            [emp],
            window_days=30,
            today=TODAY,
            histories={
                11: [{"event_type": "promotion", "effective_date": promo.replace(year=promo.year - 2).isoformat()}]
            },
        )
        self.assertEqual(only(items, "milestone")["label"], "10 years at company")
        self.assertEqual(only(items, "raise")["event_date"], promo.isoformat())
        self.assertNotEqual(only(items, "raise")["event_date"], company.isoformat())

    def test_orientation_and_probation_six_month_cutoff(self):
        cutoff = add_months(TODAY, -6)
        included = person(company_start_date=cutoff.isoformat())
        items = build_notifications([included], window_days=30, today=TODAY)
        self.assertEqual(len(of_kind(items, "follow_up_orientation")), 1)
        self.assertEqual(only(items, "follow_up_orientation")["status"], "overdue")
        self.assertEqual(len(of_kind(items, "probation_over")), 1)
        self.assertEqual(only(items, "probation_over")["status"], "overdue")

        excluded = person(company_start_date=(cutoff - timedelta(days=1)).isoformat())
        quiet = build_notifications([excluded], window_days=365, today=TODAY)
        self.assertEqual(of_kind(quiet, "follow_up_orientation"), [])
        self.assertEqual(of_kind(quiet, "probation_over"), [])

        # More than 60 days overdue, but the hire is still inside 6 months.
        recent = TODAY - timedelta(days=100)
        still = build_notifications(
            [person(company_start_date=recent.isoformat())],
            window_days=30,
            today=TODAY,
        )
        orientation = only(still, "follow_up_orientation")
        self.assertEqual(orientation["status"], "overdue")
        self.assertLess(orientation["days"], -LOOKBACK_DAYS)

    def test_old_license_expiry_is_not_capped_at_lookback(self):
        emp = person(drivers_license_expiry="2024-01-01")
        item = only(build_notifications([emp], window_days=30, today=TODAY), "dl_expiry")
        self.assertEqual(item["status"], "overdue")
        self.assertLess(item["days"], -LOOKBACK_DAYS)

    def test_leap_day_milestone_uses_feb_28(self):
        today = date(2025, 3, 10)
        emp = person(company_start_date="2020-02-29")
        item = only(build_notifications([emp], window_days=30, today=today), "milestone")
        self.assertEqual(item["event_date"], "2025-02-28")
        self.assertEqual(item["label"], "5 years at company")
        self.assertEqual(item["status"], "overdue")

    def test_event_keys_are_stable(self):
        emp = person(
            id=2,
            date_of_birth="1990-06-20",
            company_start_date="2021-06-20",
            drivers_license_expiry="2026-06-01",
        )
        first = build_notifications([emp], window_days=30, today=TODAY)
        second = build_notifications([emp], window_days=30, today=TODAY)
        self.assertEqual([i["event_key"] for i in first], [i["event_key"] for i in second])
        self.assertEqual(len({i["event_key"] for i in first}), len(first))

    def test_boxes_keep_empty_categories_and_overdue_first(self):
        emp = person(
            id=5,
            name="Avery",
            date_of_birth=(TODAY - timedelta(days=3)).replace(year=1992).isoformat(),
            drivers_license_expiry=(TODAY + timedelta(days=9)).isoformat(),
        )
        boxes = group_notifications(build_notifications([emp], window_days=30, today=TODAY))
        self.assertEqual([box["title"] for box in boxes], [
            "Driver's license expiry",
            "Health card expiry",
            "Follow-Up Orientation",
            "Probation Over",
            "Birthdays",
            "Raises",
            "Milestones",
        ])
        health = next(box for box in boxes if box["key"] == "health_card_expiry")
        self.assertEqual(health["rows"], [])
        birthdays = next(box for box in boxes if box["key"] == "birthday")
        licenses = next(box for box in boxes if box["key"] == "dl_expiry")
        self.assertEqual(birthdays["rows"][0]["status"], "overdue")
        self.assertEqual(licenses["rows"][0]["status"], "upcoming")
        self.assertTrue(all(box["window_days"] == 30 for box in boxes))

    def test_shared_window_still_limits_every_box(self):
        """Reports pass one window_days and do not send per-box windows."""
        later = TODAY + timedelta(days=40)
        emp = person(
            date_of_birth=later.replace(year=1991).isoformat(),
            drivers_license_expiry=later.isoformat(),
        )
        quiet = build_notifications([emp], window_days=30, today=TODAY)
        self.assertEqual(of_kind(quiet, "dl_expiry"), [])
        self.assertEqual(of_kind(quiet, "birthday"), [])
        shown = build_notifications([emp], window_days=40, today=TODAY)
        self.assertEqual(only(shown, "dl_expiry")["days"], 40)
        self.assertEqual(only(shown, "birthday")["days"], 40)
        self.assertEqual(only(shown, "birthday")["note"], "turning 35")

    def test_each_box_window_filters_only_that_box(self):
        birthday = TODAY + timedelta(days=20)
        license_due = TODAY + timedelta(days=50)
        health_overdue = TODAY - timedelta(days=8)
        raise_on = TODAY + timedelta(days=15)
        emp = person(
            id=21,
            name="Casey Window",
            date_of_birth=birthday.replace(year=1985).isoformat(),
            drivers_license_expiry=license_due.isoformat(),
            health_card_expiry=health_overdue.isoformat(),
            company_start_date=raise_on.replace(year=raise_on.year - 4).isoformat(),
        )
        narrow = build_notifications(
            [emp],
            window_days=30,
            today=TODAY,
            windows={
                "birthday": 10,
                "dl_expiry": 30,
                "health_card_expiry": 5,
                "raise": 30,
            },
        )
        self.assertEqual(of_kind(narrow, "birthday"), [])
        self.assertEqual(of_kind(narrow, "dl_expiry"), [])
        self.assertEqual(only(narrow, "health_card_expiry")["status"], "overdue")
        raise_item = only(narrow, "raise")
        self.assertEqual(raise_item["days"], 15)
        self.assertEqual(raise_item["note"], "4 years since start")

        wide = build_notifications(
            [emp],
            window_days=7,
            today=TODAY,
            windows={"birthday": 25, "dl_expiry": 60},
        )
        self.assertEqual(only(wide, "birthday")["note"], "turning 41")
        self.assertEqual(only(wide, "dl_expiry")["days"], 50)
        self.assertEqual(only(wide, "health_card_expiry")["status"], "overdue")
        self.assertEqual(of_kind(wide, "raise"), [])

        boxes = group_notifications(wide, {"birthday": 25, "dl_expiry": 60})
        self.assertEqual(next(box["window_days"] for box in boxes if box["key"] == "birthday"), 25)
        self.assertEqual(next(box["window_days"] for box in boxes if box["key"] == "raise"), 30)

    def test_short_window_keeps_overdue_recurring_items(self):
        passed = TODAY - timedelta(days=10)
        emp = person(date_of_birth=passed.replace(year=1990).isoformat())
        item = only(
            build_notifications([emp], today=TODAY, windows={"birthday": 1}),
            "birthday",
        )
        self.assertEqual(item["status"], "overdue")
        self.assertEqual(item["note"], "turning 36")

    def test_notes_keep_milestone_and_missing_promotion_wording(self):
        soon = TODAY + timedelta(days=6)
        missing = person(
            id=4,
            name="Riley Brooks",
            role="team_lead",
            company_start_date=(TODAY + timedelta(days=5)).replace(year=TODAY.year - 4).isoformat(),
        )
        flagged = only(build_notifications([missing], window_days=30, today=TODAY), "raise_missing_promo")
        self.assertEqual(flagged["note"], "Promotion date missing")

        company = person(company_start_date=soon.replace(year=soon.year - 5).isoformat())
        milestone = only(build_notifications([company], window_days=30, today=TODAY), "milestone")
        self.assertEqual(milestone["note"], "5 years at company")

        lead = person(id=9, role="team_lead", company_start_date="2010-01-01")
        bracket = only(
            build_notifications(
                [lead],
                window_days=30,
                today=TODAY,
                histories={
                    9: [{"event_type": "promotion", "effective_date": soon.replace(year=soon.year - 5).isoformat()}]
                },
            ),
            "milestone_tl",
        )
        self.assertEqual(bracket["note"], "New TL Bracket (5 years as TL)")


if __name__ == "__main__":
    unittest.main()
