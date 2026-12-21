from decimal import Decimal

import pytest


@pytest.mark.integration
def test_dashboard_without_finance(
    client, auth_headers
):
    response = client.get(
        "/dashboard/summary",
        headers=auth_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert Decimal(data["monthly_allowance"]) == 0
    assert Decimal(data["total_spent"]) == 0
    assert Decimal(data["remaining_balance"]) == 0
    assert data["savings_rate"] == 0.0


@pytest.mark.integration
def test_dashboard_summary(
    client, auth_headers,
    finance_payload, expense_payload
):
    for amount in ["1500.00", "1000.00"]:
        response = client.post(
            "/expenses/",
            json={
                **expense_payload,
                "amount": amount,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201

    response = client.put(
        "/finances/monthly",
        json={
            **finance_payload,
            "available_money": "10000.00",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200

    response = client.get(
        "/dashboard/summary",
        headers=auth_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert Decimal(data["monthly_allowance"]) == 12500
    assert Decimal(data["total_spent"]) == 2500
    assert Decimal(data["remaining_balance"]) == 10000
    assert data["savings_rate"] == 80.0


@pytest.mark.integration
def test_dashboard_category_spending(
    client, auth_headers, expense_payload
):
    expenses = [
        ("Food", "500.00"),
        ("Food", "250.00"),
        ("Travel", "250.00"),
    ]

    for category, amount in expenses:
        response = client.post(
            "/expenses/",
            json={
                **expense_payload,
                "category": category,
                "amount": amount,
            },
            headers=auth_headers,
        )

        assert response.status_code == 201

    response = client.get(
        "/dashboard/by-category",
        headers=auth_headers,
    )

    assert response.status_code == 200

    categories = {
        item["category"]: item
        for item in response.json()
    }

    assert len(categories) == 2

    assert Decimal(categories["Food"]["amount"]) == 750
    assert categories["Food"]["percentage"] == 75.0

    assert Decimal(categories["Travel"]["amount"]) == 250
    assert categories["Travel"]["percentage"] == 25.0


@pytest.mark.integration
def test_dashboard_empty_categories(
    client, auth_headers
):
    response = client.get(
        "/dashboard/by-category",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.integration
def test_dashboard_user_isolation(
    client, auth_headers,
    second_user_headers,
    expense_payload
):
    response = client.post(
        "/expenses/",
        json=expense_payload,
        headers=auth_headers,
    )

    assert response.status_code == 201

    response = client.get(
        "/dashboard/by-category",
        headers=second_user_headers,
    )

    assert response.status_code == 200
    assert response.json() == []

    response = client.get(
        "/dashboard/by-category",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1