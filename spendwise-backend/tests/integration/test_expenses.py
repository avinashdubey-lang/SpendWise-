import pytest
from decimal import Decimal


@pytest.mark.integration
def test_create_and_list_expense(
    client, auth_headers, expense_payload, registered_user
):
    response = client.post(
        "/expenses/",
        json=expense_payload,
        headers=auth_headers
    )

    assert response.status_code == 201

    expense = response.json()

    assert expense["user_id"] == registered_user["id"]
    assert Decimal(expense["amount"]) == Decimal("500.00")
    assert expense["description"] == expense_payload["description"]

    response = client.get(
        "/expenses/",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert expense["id"] in [
        item["id"] for item in response.json()
    ]


@pytest.mark.integration
def test_expense_summary(
    client, auth_headers, expense_payload
):
    for amount in ["500.00", "250.00", "750.00"]:
        payload = {
            **expense_payload,
            "amount": amount
        }

        response = client.post(
            "/expenses/",
            json=payload,
            headers=auth_headers
        )

        assert response.status_code == 201

    response = client.get(
        "/expenses/summary",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert Decimal(
        response.json()["total_spending"]
    ) == Decimal("1500.00")


@pytest.mark.integration
def test_expense_category_filter(
    client, auth_headers, expense_payload
):
    for category in ["Food", "Travel"]:
        response = client.post(
            "/expenses/",
            json={**expense_payload, "category": category},
            headers=auth_headers
        )

        assert response.status_code == 201

    response = client.get(
        "/expenses/",
        params={"category": "Food"},
        headers=auth_headers
    )

    assert response.status_code == 200

    expenses = response.json()

    assert len(expenses) == 1
    assert expenses[0]["category"] == "Food"


@pytest.mark.integration
def test_invalid_expense_amount(
    client, auth_headers, expense_payload
):
    expense_payload["amount"] = "invalid"

    response = client.post(
        "/expenses/",
        json=expense_payload,
        headers=auth_headers
    )

    assert response.status_code == 422


@pytest.mark.integration
def test_delete_expense(
    client, auth_headers, expense_payload
):
    response = client.post(
        "/expenses/",
        json=expense_payload,
        headers=auth_headers
    )

    assert response.status_code == 201
    expense_id = response.json()["id"]

    response = client.delete(
        f"/expenses/{expense_id}",
        headers=auth_headers
    )

    assert response.status_code == 204

    response = client.get(
        "/expenses/",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert expense_id not in [
        item["id"] for item in response.json()
    ]


@pytest.mark.integration
def test_expense_user_isolation(
    client, auth_headers,
    second_user_headers, expense_payload
):
    response = client.post(
        "/expenses/",
        json=expense_payload,
        headers=auth_headers
    )

    assert response.status_code == 201
    expense_id = response.json()["id"]

    # Second user attempts to retrieve expenses
    response = client.get(
        "/expenses/",
        headers=second_user_headers
    )

    assert response.status_code == 200
    assert response.json() == []

    # Second user attempts unauthorized deletion
    response = client.delete(
        f"/expenses/{expense_id}",
        headers=second_user_headers
    )

    assert response.status_code == 404

    # Verify the original expense still exists
    response = client.get(
        "/expenses/",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert expense_id in [
        item["id"] for item in response.json()
    ]