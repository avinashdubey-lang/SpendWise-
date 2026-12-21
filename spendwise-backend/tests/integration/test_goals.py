import pytest
from decimal import Decimal


@pytest.mark.integration
def test_create_and_list_goal(
    client, auth_headers, goal_payload
):
    response = client.post(
        "/goals/",
        json=goal_payload,
        headers=auth_headers
    )

    assert response.status_code == 201

    goal = response.json()

    assert goal["name"] == goal_payload["name"]
    assert Decimal(
        goal["target_amount"]
    ) == Decimal("50000.00")

    response = client.get(
        "/goals/",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert goal["id"] in [
        item["id"] for item in response.json()
    ]


@pytest.mark.integration
def test_update_goal(
    client, auth_headers, goal_payload
):
    response = client.post(
        "/goals/",
        json=goal_payload,
        headers=auth_headers
    )

    assert response.status_code == 201
    goal_id = response.json()["id"]

    response = client.put(
        f"/goals/{goal_id}",
        json={"saved_amount": "10000.00"},
        headers=auth_headers
    )

    assert response.status_code == 200

    goal = response.json()

    assert Decimal(
        goal["saved_amount"]
    ) == Decimal("10000.00")

    assert Decimal(
        goal["target_amount"]
    ) == Decimal("50000.00")


@pytest.mark.integration
@pytest.mark.parametrize(
    "field, value",
    [
        ("target_amount", "0"),
        ("target_amount", "-1000"),
        ("saved_amount", "-500")
    ]
)
def test_invalid_goal(
    client, auth_headers, goal_payload, field, value
):
    goal_payload[field] = value

    response = client.post(
        "/goals/",
        json=goal_payload,
        headers=auth_headers
    )

    assert response.status_code == 422


@pytest.mark.integration
def test_delete_goal(
    client, auth_headers, goal_payload
):
    response = client.post(
        "/goals/",
        json=goal_payload,
        headers=auth_headers
    )

    assert response.status_code == 201
    goal_id = response.json()["id"]

    response = client.delete(
        f"/goals/{goal_id}",
        headers=auth_headers
    )

    assert response.status_code == 204

    response = client.get(
        "/goals/",
        headers=auth_headers
    )

    assert response.status_code == 200
    assert goal_id not in [
        item["id"] for item in response.json()
    ]


@pytest.mark.integration
def test_goal_user_isolation(
    client, auth_headers,
    second_user_headers, goal_payload
):
    response = client.post(
        "/goals/",
        json=goal_payload,
        headers=auth_headers
    )

    assert response.status_code == 201
    goal_id = response.json()["id"]

    response = client.get(
        "/goals/",
        headers=second_user_headers
    )

    assert response.status_code == 200
    assert response.json() == []

    response = client.put(
        f"/goals/{goal_id}",
        json={"saved_amount": "20000.00"},
        headers=second_user_headers
    )

    assert response.status_code == 404

    response = client.delete(
        f"/goals/{goal_id}",
        headers=second_user_headers
    )

    assert response.status_code == 404

    response = client.get(
        "/goals/",
        headers=auth_headers
    )

    assert response.status_code == 200

    goal = next(
        item for item in response.json()
        if item["id"] == goal_id
    )

    assert Decimal(
        goal["saved_amount"]
    ) == Decimal("5000.00")