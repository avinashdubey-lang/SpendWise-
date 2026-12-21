from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.goals import analysis
from app.goals.analysis import (
    calculate_remaining_amount,
    calculate_progress_percentage,
    calculate_months_remaining,
    calculate_required_monthly_saving,
    analyze_goal,
)


@pytest.fixture
def fixed_today(monkeypatch):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 1, 15)

    monkeypatch.setattr(analysis, "date", FixedDate)


@pytest.mark.unit
@pytest.mark.parametrize(
    "target, saved, expected",
    [
        ("10000", "3000", "7000"),
        ("10000", "10000", "0"),
        ("10000", "12000", "0"),
    ],
)
def test_remaining_amount(target, saved, expected):
    assert calculate_remaining_amount(
        Decimal(target),
        Decimal(saved),
    ) == Decimal(expected)


@pytest.mark.unit
@pytest.mark.parametrize(
    "target, saved, expected",
    [
        ("10000", "2500", "25"),
        ("10000", "0", "0"),
        ("10000", "10000", "100"),
        ("10000", "15000", "100"),
        ("0", "500", "0"),
    ],
)
def test_progress_percentage(target, saved, expected):
    assert calculate_progress_percentage(
        Decimal(target),
        Decimal(saved),
    ) == Decimal(expected)


@pytest.mark.unit
@pytest.mark.parametrize(
    "deadline, expected",
    [
        (date(2026, 1, 14), 0),
        (date(2026, 1, 15), 1),
        (date(2026, 1, 16), 1),
        (date(2026, 4, 15), 3),
        (date(2026, 4, 16), 4),
        (date(2027, 1, 15), 12),
    ],
)
def test_months_remaining(
    fixed_today, deadline, expected
):
    assert calculate_months_remaining(
        deadline
    ) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    "target, saved, months, expected",
    [
        ("10000", "4000", 3, "2000"),
        ("10000", "10000", 3, "0"),
        ("10000", "12000", 3, "0"),
        ("10000", "4000", 0, "6000"),
    ],
)
def test_required_monthly_saving(
    target, saved, months, expected
):
    assert calculate_required_monthly_saving(
        Decimal(target),
        Decimal(saved),
        months,
    ) == Decimal(expected)


@pytest.mark.unit
@pytest.mark.parametrize(
    "saved, deadline, expected_status",
    [
        ("10000", date(2026, 4, 15), "completed"),
        ("4000", date(2026, 1, 14), "overdue"),
        ("4000", date(2026, 4, 15), "on_track"),
    ],
)
def test_goal_status(
    fixed_today, saved, deadline, expected_status
):
    goal = SimpleNamespace(
        name="Laptop",
        target_amount=Decimal("10000"),
        saved_amount=Decimal(saved),
        deadline=deadline,
    )

    result = analyze_goal(goal)

    assert result.goal_name == "Laptop"
    assert result.status == expected_status


@pytest.mark.unit
def test_complete_goal_analysis(fixed_today):
    goal = SimpleNamespace(
        name="Laptop",
        target_amount=Decimal("10000"),
        saved_amount=Decimal("4000"),
        deadline=date(2026, 4, 15),
    )

    result = analyze_goal(goal)

    assert result.remaining_amount == Decimal("6000")
    assert result.progress_percentage == Decimal("40")
    assert result.months_remaining == 3
    assert result.required_monthly_saving == Decimal("2000")
    assert result.status == "on_track"