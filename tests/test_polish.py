"""Office Staff role and last-name employee sorting."""
from __future__ import annotations

import unittest

from app.crud import ROLE_CHOICES, ROLE_SORT_ORDER, _name_sort_key, _sort_key_name


class RoleListTests(unittest.TestCase):
    def test_office_staff_is_added_after_the_existing_roles(self):
        values = [value for value, _label in ROLE_CHOICES]
        self.assertEqual(
            values[:4],
            ["mover_year_1", "mover_year_2", "mover_year_3", "team_lead"],
        )
        self.assertEqual(values[4], "office_staff")
        self.assertEqual(dict(ROLE_CHOICES)["office_staff"], "Office Staff")
        self.assertGreater(ROLE_SORT_ORDER["office_staff"], ROLE_SORT_ORDER["team_lead"])


class NameSortTests(unittest.TestCase):
    def test_sorts_by_last_name_then_first_name_ignoring_case(self):
        people = [
            {"name": "Avery Chen"},
            {"name": "sam rivera"},
            {"name": "Riley Brooks"},
            {"name": "ann chen"},
            {"name": "Madonna"},
        ]
        people.sort(key=_sort_key_name)
        self.assertEqual(
            [person["name"] for person in people],
            ["Riley Brooks", "ann chen", "Avery Chen", "Madonna", "sam rivera"],
        )

    def test_last_word_is_the_last_name(self):
        self.assertEqual(_name_sort_key("Mary Ann Smith"), ("smith", "mary ann"))
        self.assertEqual(_name_sort_key("  "), ("", ""))


if __name__ == "__main__":
    unittest.main()
