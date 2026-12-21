import pytest
from decimal import Decimal


@pytest.mark.integration
def test_create_and_get_finance(
    client, auth_headers, finance_payload
):
    response = client.put(
        "/finances/monthly",
        json=finance_payload,
        headers=auth_headers
    )

    assert response.status_code == 200

    finance = response.json()

    assert Decimal(
        finance["available_money"]
    ) == Decimal("10000.00")

    response = client.get(
        "/finances/current",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == finance["id"]


@pytest.mark.integration
def test_update_monthly_finance(
    client, auth_headers, finance_payload
):
    response = client.put(
        "/finances/monthly",
        json=finance_payload,
        headers=auth_headers
    )

    assert response.status_code == 200
    original_id = response.json()["id"]

    finance_payload["available_money"] = "15000.00"

    response = client.put(
        "/finances/monthly",
        json=finance_payload,
        headers=auth_headers
    )

    assert response.status_code == 200

    finance = response.json()

    assert finance["id"] == original_id
    assert Decimal(
        finance["available_money"]
    ) == Decimal("15000.00")

    response = client.get(
        "/finances/current",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert Decimal(
        response.json()["available_money"]
    ) == Decimal("15000.00")


@pytest.mark.integration
def test_missing_monthly_finance(client, auth_headers):
    response = client.get(
        "/finances/current",
        headers=auth_headers
    )

    assert response.status_code == 404


@pytest.mark.integration
@pytest.mark.parametrize(
    "field, value",
    [
        ("month", 0),
        ("month", 13),
        ("year", 1999),
        ("year", 2101),
        ("available_money", "0"),
        ("available_money", "-500")
    ]
)
def test_invalid_monthly_finance(
    client, auth_headers, finance_payload, field, value
):
    finance_payload[field] = value

    response = client.put(
        "/finances/monthly",
        json=finance_payload,
        headers=auth_headers
    )

    assert response.status_code == 422


@pytest.mark.integration
def test_finance_user_isolation(
    client, auth_headers,
    second_user_headers, finance_payload
):
    response = client.put(
        "/finances/monthly",
        json=finance_payload,
        headers=auth_headers
    )

    assert response.status_code == 200

    response = client.get(
        "/finances/current",
        headers=second_user_headers
    )

    assert response.status_code == 404

    response = client.put(
        "/finances/monthly",
        json={
            **finance_payload,
            "available_money": "20000.00"
        },
        headers=second_user_headers
    )

    assert response.status_code == 200

    response = client.get(
        "/finances/current",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert Decimal(
        response.json()["available_money"]
    ) == Decimal("10000.00")