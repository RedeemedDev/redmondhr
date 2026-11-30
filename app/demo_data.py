"""Sample demo employees, clearly marked with is_demo=1."""
from __future__ import annotations

from datetime import date, timedelta

from app import crud
from app.database import init_db


def _iso(d: date) -> str:
    return d.isoformat()


def _years_before(day: date, years: int) -> date:
    """Same month and day, `years` earlier. Feb 29 becomes Feb 28 when needed."""
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def load_demo_data(force: bool = False) -> int:
    """Insert demo employees if DB empty (or force=True). Returns count inserted."""
    init_db()
    if not force and crud.employee_count() > 0:
        return 0

    today = date.today()
    avery_raise = today + timedelta(days=10)
    jordan_raise = today - timedelta(days=15)
    sam_promo_anniv = today + timedelta(days=8)
    riley_start_anniv = today + timedelta(days=5)
    morgan_milestone = today + timedelta(days=12)
    avery_birthday = today - timedelta(days=4)
    morgan_birthday = today + timedelta(days=6)

    # (employee fields, promotion effective dates)
    samples: list[tuple[dict, list[str]]] = [
        (
            {
                "name": "[DEMO] Avery Chen",
                "date_of_birth": _iso(_years_before(avery_birthday, 32)),
                "phone": "613-555-0101",
                "address": "12 Maple St, Redmond, ON K1A 0B1",
                "drivers_license_number": "C1234-56789-01234",
                "drivers_license_expiry": _iso(today + timedelta(days=12)),
                "health_card_number": "1234-567-890-XX",
                "health_card_expiry": _iso(today - timedelta(days=3)),
                "company_start_date": _iso(_years_before(avery_raise, 3)),
                "date_of_hire": _iso(_years_before(avery_raise, 3)),
                "wage": "$28.50/hr",
                "notes": "Demo employee. Delete anytime. Birthday just passed and a raise is coming up.",
                "role": "mover_year_2",
                "specialty": "az",
                "millwright_level": "",
            },
            [],
        ),
        (
            {
                "name": "[DEMO] Jordan Patel",
                "date_of_birth": _iso(date(1990, 6, 15)),
                "phone": "613-555-0102",
                "address": "45 Oak Ave, Redmond, ON K1A 1C2",
                "drivers_license_number": "P9876-54321-09876",
                "drivers_license_expiry": _iso(today + timedelta(days=45)),
                "health_card_number": "9876-543-210-YY",
                "health_card_expiry": _iso(today + timedelta(days=20)),
                "company_start_date": _iso(_years_before(jordan_raise, 1)),
                "date_of_hire": _iso(_years_before(jordan_raise, 1)),
                "wage": "$32.00/hr",
                "notes": "Demo. Yearly raise anniversary passed recently and has not been cleared.",
                "role": "mover_year_3",
                "specialty": "millwright",
                "millwright_level": "year_3",
            },
            [],
        ),
        (
            {
                "name": "[DEMO] Sam Rivera",
                "date_of_birth": _iso(date(1985, 8, 2)),
                "phone": "613-555-0103",
                "address": "8 Pine Rd, Redmond, ON K1A 2D3",
                "drivers_license_number": "R5555-11111-22222",
                "drivers_license_expiry": _iso(today - timedelta(days=10)),
                "health_card_number": "5555-111-222-ZZ",
                "health_card_expiry": _iso(today + timedelta(days=90)),
                "company_start_date": _iso(date(2018, 3, 1)),
                "date_of_hire": _iso(date(2018, 3, 1)),
                "wage": "$35.00/hr",
                "notes": "Demo Team Lead with a recorded promotion date. Raise follows that date.",
                "role": "team_lead",
                "specialty": "none",
                "millwright_level": "",
            },
            [_iso(_years_before(sam_promo_anniv, 2))],
        ),
        (
            {
                "name": "[DEMO] Casey Nguyen",
                "date_of_birth": _iso(date(1998, 4, 22)),
                "phone": "613-555-0104",
                "address": "22 Birch Lane, Redmond, ON K1A 3E4",
                "drivers_license_number": "N4444-33333-22222",
                "drivers_license_expiry": _iso(today + timedelta(days=100)),
                "health_card_number": "4444-333-222-AA",
                "health_card_expiry": _iso(today + timedelta(days=120)),
                "company_start_date": _iso(today - timedelta(days=70)),
                "date_of_hire": _iso(today - timedelta(days=70)),
                "wage": "$24.00/hr",
                "notes": "Demo recent hire. Orientation is overdue and probation is coming up.",
                "role": "mover_year_1",
                "specialty": "none",
                "millwright_level": "",
            },
            [],
        ),
        (
            {
                "name": "[DEMO] Riley Brooks",
                "date_of_birth": _iso(date(1991, 1, 9)),
                "phone": "613-555-0105",
                "address": "90 Cedar St, Redmond, ON K1A 4F5",
                "drivers_license_number": "B2222-44444-66666",
                "drivers_license_expiry": _iso(today + timedelta(days=200)),
                "health_card_number": "2222-444-666-BB",
                "health_card_expiry": _iso(today + timedelta(days=200)),
                "company_start_date": _iso(_years_before(riley_start_anniv, 4)),
                "date_of_hire": _iso(_years_before(riley_start_anniv, 4)),
                "wage": "$34.00/hr",
                "notes": "Demo Team Lead with no promotion date on file.",
                "role": "team_lead",
                "specialty": "none",
                "millwright_level": "",
            },
            [],
        ),
        (
            {
                "name": "[DEMO] Morgan Hale",
                "date_of_birth": _iso(_years_before(morgan_birthday, 34)),
                "phone": "613-555-0106",
                "address": "3 Elm Court, Redmond, ON K1A 5G6",
                "drivers_license_number": "H7777-88888-99999",
                "drivers_license_expiry": _iso(today + timedelta(days=200)),
                "health_card_number": "7777-888-999-CC",
                "health_card_expiry": _iso(today + timedelta(days=18)),
                "company_start_date": _iso(_years_before(morgan_milestone, 5)),
                "date_of_hire": _iso(_years_before(morgan_milestone, 5)),
                "wage": "$30.00/hr",
                "notes": "Demo employee approaching a 5 year company milestone.",
                "role": "mover_year_2",
                "specialty": "none",
                "millwright_level": "",
            },
            [],
        ),
    ]

    count = 0
    for payload, promotions in samples:
        eid = crud.create_employee(payload, is_demo=True)
        for effective in promotions:
            crud.add_wage_history(
                eid,
                "promotion",
                effective,
                amount=payload.get("wage"),
                note="Promoted to Team Lead",
            )
        count += 1
    return count
