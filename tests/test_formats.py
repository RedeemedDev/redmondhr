"""Field formatting: blur rules, including the hourly wage rule."""
from __future__ import annotations

import unittest

from app.formats import (
    canonical_date,
    display_wage,
    normalize_address,
    normalize_date,
    normalize_drivers_license,
    normalize_health_card,
    normalize_phone,
    normalize_wage,
)


class PhoneTests(unittest.TestCase):
    def test_ten_digits_become_grouped(self):
        self.assertEqual(normalize_phone("4165551234"), "(416) 555-1234")
        self.assertEqual(normalize_phone("416-555-1234"), "(416) 555-1234")

    def test_extension_is_kept(self):
        self.assertEqual(normalize_phone("4165551234 x89"), "(416) 555-1234 x89")
        self.assertEqual(normalize_phone("(416) 555-1234 ext. 12"), "(416) 555-1234 x12")

    def test_other_lengths_stay_as_typed(self):
        self.assertEqual(normalize_phone("555-1234"), "555-1234")
        self.assertEqual(normalize_phone("416555123499"), "416555123499")


class WageTests(unittest.TestCase):
    def test_decimal_is_dollars(self):
        self.assertEqual(normalize_wage("25.5"), "25.50")
        self.assertEqual(display_wage("25.5"), "$25.50")
        self.assertEqual(display_wage("$28.50/hr"), "$28.50")

    def test_one_or_two_digits_are_whole_dollars(self):
        self.assertEqual(display_wage("25"), "$25.00")
        self.assertEqual(display_wage("5"), "$5.00")

    def test_three_or_four_digits_use_cents(self):
        self.assertEqual(display_wage("2550"), "$25.50")
        self.assertEqual(display_wage("875"), "$8.75")

    def test_five_digits_without_a_decimal_stay_typed(self):
        self.assertEqual(normalize_wage("123456"), "123456")
        self.assertEqual(display_wage("123456"), "123456")
        self.assertEqual(normalize_wage("$123456"), "$123456")

    def test_other_text_stays_typed(self):
        self.assertEqual(normalize_wage("varies"), "varies")
        self.assertEqual(normalize_wage("1,250"), "1,250")


class CardAndAddressTests(unittest.TestCase):
    def test_ontario_licence(self):
        self.assertEqual(
            normalize_drivers_license("a12345678901234"),
            "A1234-56789-01234",
        )
        self.assertEqual(
            normalize_drivers_license("A1234-56789-01234"),
            "A1234-56789-01234",
        )
        self.assertEqual(normalize_drivers_license("not a licence"), "not a licence")

    def test_health_card_with_and_without_version(self):
        self.assertEqual(normalize_health_card("1234567890ab"), "1234-567-890-AB")
        self.assertEqual(normalize_health_card("1234-567-890"), "1234-567-890")
        self.assertEqual(normalize_health_card("123456789"), "123456789")

    def test_postal_code_inside_an_address(self):
        self.assertEqual(
            normalize_address("12 Maple St, Redmond, ON k1a0b1"),
            "12 Maple St, Redmond, ON K1A 0B1",
        )
        self.assertEqual(normalize_address("no code here"), "no code here")

    def test_dates_become_iso_when_they_parse(self):
        self.assertEqual(normalize_date("2026-12-01"), "2026-12-01")
        self.assertEqual(normalize_date("01/12/2026"), "2026-12-01")
        self.assertEqual(normalize_date("soon"), "soon")
        self.assertEqual(normalize_date(""), "")

    def test_dates_outside_1900_to_2100_are_ignored(self):
        self.assertEqual(normalize_date("1899-12-31"), "")
        self.assertEqual(normalize_date("2101-01-01"), "")
        self.assertEqual(normalize_date("10000-06-01"), "")
        self.assertEqual(normalize_date("1900-01-01"), "1900-01-01")
        self.assertEqual(normalize_date("2100-12-31"), "2100-12-31")
        self.assertIsNone(canonical_date("1899-06-01"))
        self.assertIsNone(canonical_date("2101-06-01"))
        self.assertEqual(canonical_date("2026-06-15"), "2026-06-15")


if __name__ == "__main__":
    unittest.main()
