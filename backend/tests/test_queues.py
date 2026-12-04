from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from fake_database import use_fake_history, use_fake_notifications, use_fake_queue_entries
from main import app
import queues
import services

client = TestClient(app)


@pytest.fixture(autouse=True)
def open_queue_for_service_tests(monkeypatch):
    monkeypatch.setattr(
        queues,
        "get_active_queue",
        lambda service_id: {
            "id": 1,
            "service_id": service_id,
            "status": "open",
        },
    )
    monkeypatch.setattr(queues.auth, "is_admin", lambda email: email == "admin@queuesmart.com")
    use_fake_notifications(monkeypatch)
    use_fake_history(monkeypatch)
    return use_fake_queue_entries(monkeypatch)


def setup_function():
    services.services.clear()
    services.next_service_id = 1


def create_test_service(expected_duration=15, priority=3):
    response = client.post("/api/services/?email=admin@queuesmart.com", json={
        "name": "Takeout",
        "description": "Order food for pickup",
        "expected_duration": expected_duration,
        "priority": priority
    })

    return response.json()["id"]


def test_join_queue_success():
    service_id = create_test_service(expected_duration=10)

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    assert response.status_code == 200
    assert response.json()["position"] == 1
    assert response.json()["estimated_wait"] == 10
    assert response.json()["estimated_wait_basis"] == "configured"


def test_join_queue_returns_historical_wait_basis(monkeypatch):
    service_id = create_test_service(expected_duration=20)
    # A history-based rate should replace the configured duration and reach the API response.
    monkeypatch.setattr(
        queues,
        "estimate_service_minutes",
        lambda service_id: (8, "historical"),
    )

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3,
    })

    assert response.status_code == 200
    assert response.json()["estimated_wait"] == 8
    assert response.json()["estimated_wait_basis"] == "historical"


def test_join_queue_adds_history_entry():
    service_id = create_test_service()

    client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    response = client.get("/api/history?email=alice@gmail.com")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["outcome"] == "Joined Queue"


def test_join_queue_default_priority():
    service_id = create_test_service()

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id
    })

    assert response.status_code == 200
    assert response.json()["priority"] == 1


def test_join_queue_service_not_found():
    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": 999,
        "priority": 3
    })

    assert response.status_code == 404
    assert response.json()["detail"] == "Service not found"


def test_join_queue_rejected_when_service_queue_is_closed(monkeypatch, open_queue_for_service_tests):
    service_id = create_test_service()
    monkeypatch.setattr(queues, "get_active_queue", lambda _: None)

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3,
    })

    assert response.status_code == 409
    assert response.json()["detail"] == "Queue is not open for this service"
    assert open_queue_for_service_tests == []
    assert client.get("/api/history?email=alice@gmail.com").json() == []


def test_join_queue_duplicate_user():
    service_id = create_test_service()

    client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    assert response.status_code == 400


def test_join_queue_email_is_not_case_sensitive():
    service_id = create_test_service()

    client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    response = client.post("/api/queues/join", json={
        "email": "ALICE@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    assert response.status_code == 400


def test_join_queue_missing_email():
    service_id = create_test_service()

    response = client.post("/api/queues/join", json={
        "service_id": service_id,
        "priority": 3
    })

    assert response.status_code == 422


def test_join_queue_invalid_email():
    service_id = create_test_service()

    response = client.post("/api/queues/join", json={
        "email": "not-an-email",
        "service_id": service_id,
        "priority": 3
    })

    assert response.status_code == 422


def test_join_queue_missing_service_id():
    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "priority": 3
    })

    assert response.status_code == 422


def test_join_queue_invalid_priority_too_high():
    service_id = create_test_service()

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 6
    })

    assert response.status_code == 422


def test_join_queue_invalid_priority_too_low():
    service_id = create_test_service()

    response = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 0
    })

    assert response.status_code == 422


def test_leave_queue_success():
    service_id = create_test_service()

    client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    response = client.post("/api/queues/leave", json={
        "email": "alice@gmail.com",
        "service_id": service_id
    })

    assert response.status_code == 200

    rejoin = client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    assert rejoin.status_code == 200


def test_leave_queue_adds_history_entry():
    service_id = create_test_service()

    client.post("/api/queues/join", json={
        "email": "alice@gmail.com",
        "service_id": service_id,
        "priority": 3
    })

    client.post("/api/queues/leave", json={
        "email": "alice@gmail.com",
        "service_id": service_id
    })

    response = client.get("/api/history?email=alice@gmail.com")

    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["outcome"] == "Left Queue"
    assert response.json()[1]["outcome"] == "Joined Queue"


def test_leave_queue_service_not_found():
    response = client.post("/api/queues/leave", json={
        "email": "alice@gmail.com",
        "service_id": 999
    })

    assert response.status_code == 404


def test_leave_queue_user_not_in_queue():
    service_id = create_test_service()

    response = client.post("/api/queues/leave", json={
        "email": "alice@gmail.com",
        "service_id": service_id
    })

    assert response.status_code == 404


def test_leave_queue_missing_fields():
    response = client.post("/api/queues/leave", json={
        "email": "alice@gmail.com"
    })

    assert response.status_code == 422


def test_queue_ordering_by_priority():
    service_id = create_test_service()

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 2})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 5})
    client.post("/api/queues/join", json={"email": "carol@gmail.com", "service_id": service_id, "priority": 3})

    pos_bob = client.get(f"/api/queues/{service_id}/position/bob@gmail.com").json()["position"]
    pos_carol = client.get(f"/api/queues/{service_id}/position/carol@gmail.com").json()["position"]
    pos_alice = client.get(f"/api/queues/{service_id}/position/alice@gmail.com").json()["position"]

    assert pos_bob == 1
    assert pos_carol == 2
    assert pos_alice == 3


def test_queue_ordering_tiebreak_by_arrival():
    service_id = create_test_service()

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "carol@gmail.com", "service_id": service_id, "priority": 3})

    pos_alice = client.get(f"/api/queues/{service_id}/position/alice@gmail.com").json()["position"]
    pos_bob = client.get(f"/api/queues/{service_id}/position/bob@gmail.com").json()["position"]
    pos_carol = client.get(f"/api/queues/{service_id}/position/carol@gmail.com").json()["position"]

    assert pos_alice == 1
    assert pos_bob == 2
    assert pos_carol == 3


def test_wait_time_calculation():
    service_id = create_test_service(expected_duration=10)

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "carol@gmail.com", "service_id": service_id, "priority": 3})

    wait_alice = client.get(f"/api/queues/{service_id}/position/alice@gmail.com").json()["estimated_wait"]
    wait_bob = client.get(f"/api/queues/{service_id}/position/bob@gmail.com").json()["estimated_wait"]
    wait_carol = client.get(f"/api/queues/{service_id}/position/carol@gmail.com").json()["estimated_wait"]

    assert wait_alice == 10
    assert wait_bob == 20
    assert wait_carol == 30


def test_wait_time_with_mixed_priority():
    service_id = create_test_service(expected_duration=10)

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 1})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 5})

    wait_alice = client.get(f"/api/queues/{service_id}/position/alice@gmail.com").json()["estimated_wait"]
    wait_bob = client.get(f"/api/queues/{service_id}/position/bob@gmail.com").json()["estimated_wait"]

    assert wait_bob < wait_alice


def test_get_position_route_success():
    service_id = create_test_service()

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})

    response = client.get(f"/api/queues/{service_id}/position/alice@gmail.com")

    assert response.status_code == 200
    assert response.json()["position"] == 1


def test_get_position_route_user_not_in_queue():
    service_id = create_test_service()

    response = client.get(f"/api/queues/{service_id}/position/alice@gmail.com")

    assert response.status_code == 404


def test_get_position_route_service_not_found():
    response = client.get("/api/queues/999/position/alice@gmail.com")

    assert response.status_code == 404


def test_get_my_queues_route():
    service_id_1 = create_test_service()
    service_id_2 = create_test_service()

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id_1, "priority": 3})
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id_2, "priority": 3})

    response = client.get("/api/queues/mine?email=alice@gmail.com")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_my_queues_route_empty():
    response = client.get("/api/queues/mine?email=alice@gmail.com")

    assert response.status_code == 200
    assert response.json() == []


def test_get_queue_count_route():
    service_id = create_test_service()

    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 3})

    response = client.get(f"/api/queues/{service_id}/count")

    assert response.status_code == 200
    assert response.json()["count"] == 2


def test_get_queue_count_route_service_not_found():
    response = client.get("/api/queues/999/count")

    assert response.status_code == 404


def test_admin_can_view_queue_in_priority_and_arrival_order():
    service_id = create_test_service(expected_duration=10)
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 5})
    client.post("/api/queues/join", json={"email": "carol@gmail.com", "service_id": service_id, "priority": 5})

    response = client.get(f"/api/queues/{service_id}/admin?email=admin@queuesmart.com")

    assert response.status_code == 200
    assert [entry["email"] for entry in response.json()] == [
        "bob@gmail.com",
        "carol@gmail.com",
        "alice@gmail.com",
    ]
    assert [entry["position"] for entry in response.json()] == [1, 2, 3]
    assert [entry["estimated_wait"] for entry in response.json()] == [10, 20, 30]
    assert all(
        entry["estimated_wait_basis"] == "configured"
        for entry in response.json()
    )


def pretend_customers_were_served_every_5_minutes(monkeypatch):
    # Fake history: 4 customers served at 12:15, 12:10, 12:05 and 12:00 (newest first).
    # The gap between each one is 5 minutes, so the estimate should be 5 minutes per person.
    served_times = [
        datetime(2026, 12, 1, 12, 15),
        datetime(2026, 12, 1, 12, 10),
        datetime(2026, 12, 1, 12, 5),
        datetime(2026, 12, 1, 12, 0),
    ]
    monkeypatch.setattr(
        queues,
        "get_recent_service_completion_times",
        lambda service_id: served_times,
    )


def test_admin_queue_view_uses_historical_wait_basis(monkeypatch):
    # The service says 30 minutes per person, but history says 5 minutes.
    service_id = create_test_service(expected_duration=30)
    pretend_customers_were_served_every_5_minutes(monkeypatch)
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 3})

    response = client.get(f"/api/queues/{service_id}/admin?email=admin@queuesmart.com")

    assert response.status_code == 200
    queue = response.json()
    # History is used instead of the 30 minute setting: 1 x 5 and 2 x 5.
    assert [entry["estimated_wait"] for entry in queue] == [5, 10]
    assert [entry["estimated_wait_basis"] for entry in queue] == ["historical", "historical"]


def test_admin_queue_order_and_waits_match_with_history(monkeypatch):
    service_id = create_test_service(expected_duration=30)
    pretend_customers_were_served_every_5_minutes(monkeypatch)
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 1})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 5})

    admin_queue = client.get(f"/api/queues/{service_id}/admin?email=admin@queuesmart.com").json()
    alice_status = client.get(f"/api/queues/{service_id}/position/alice@gmail.com").json()

    # Bob has higher priority, so he is first even though Alice joined first.
    assert [entry["email"] for entry in admin_queue] == ["bob@gmail.com", "alice@gmail.com"]
    assert [entry["estimated_wait"] for entry in admin_queue] == [5, 10]
    # The customer sees the same number and basis as the admin.
    assert alice_status["estimated_wait"] == admin_queue[1]["estimated_wait"]
    assert alice_status["estimated_wait_basis"] == "historical"


def test_admin_queue_view_requires_admin():
    service_id = create_test_service()

    response = client.get(f"/api/queues/{service_id}/admin?email=user@queuesmart.com")

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access required"


def test_admin_queue_view_service_not_found():
    response = client.get("/api/queues/999/admin?email=admin@queuesmart.com")

    assert response.status_code == 404
    assert response.json()["detail"] == "Service not found"


def test_admin_can_serve_next_user():
    service_id = create_test_service()
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 2})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 5})

    response = client.post(
        f"/api/queues/{service_id}/serve-next",
        json={"email": "admin@queuesmart.com"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "bob@gmail.com"
    assert client.get(f"/api/queues/{service_id}/count").json()["count"] == 1
    history_response = client.get("/api/history?email=bob@gmail.com")
    assert history_response.json()[0]["outcome"] == "Served"


def test_serving_next_requires_admin():
    service_id = create_test_service()

    response = client.post(
        f"/api/queues/{service_id}/serve-next",
        json={"email": "user@queuesmart.com"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access required"


def test_serving_next_from_empty_queue_returns_not_found():
    service_id = create_test_service()

    response = client.post(
        f"/api/queues/{service_id}/serve-next",
        json={"email": "admin@queuesmart.com"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Queue is empty"


def test_admin_can_serve_a_specific_user():
    service_id = create_test_service()
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 3})

    # Bob is second in line, but the admin serves him first.
    response = client.post(
        f"/api/queues/{service_id}/serve",
        json={"email": "admin@queuesmart.com", "customer_email": "bob@gmail.com"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "bob@gmail.com"
    # Alice is still waiting and is now the only one in the queue.
    admin_queue = client.get(f"/api/queues/{service_id}/admin?email=admin@queuesmart.com").json()
    assert [entry["email"] for entry in admin_queue] == ["alice@gmail.com"]
    history_response = client.get("/api/history?email=bob@gmail.com")
    assert history_response.json()[0]["outcome"] == "Served"


def test_admin_can_remove_a_specific_user():
    service_id = create_test_service()
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})
    client.post("/api/queues/join", json={"email": "bob@gmail.com", "service_id": service_id, "priority": 3})

    response = client.post(
        f"/api/queues/{service_id}/remove",
        json={"email": "admin@queuesmart.com", "customer_email": "alice@gmail.com"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "alice@gmail.com"
    # Bob moves up to position 1.
    assert client.get(f"/api/queues/{service_id}/position/bob@gmail.com").json()["position"] == 1
    history_response = client.get("/api/history?email=alice@gmail.com")
    assert history_response.json()[0]["outcome"] == "Left Queue"


def test_serving_or_removing_a_user_requires_admin():
    service_id = create_test_service()
    client.post("/api/queues/join", json={"email": "alice@gmail.com", "service_id": service_id, "priority": 3})

    for action in ["serve", "remove"]:
        response = client.post(
            f"/api/queues/{service_id}/{action}",
            json={"email": "user@queuesmart.com", "customer_email": "alice@gmail.com"},
        )

        assert response.status_code == 403
        assert response.json()["detail"] == "Administrator access required"

    # Alice is still in the queue because nothing happened.
    assert client.get(f"/api/queues/{service_id}/count").json()["count"] == 1


def test_serving_or_removing_a_user_not_in_queue_returns_not_found():
    service_id = create_test_service()

    for action in ["serve", "remove"]:
        response = client.post(
            f"/api/queues/{service_id}/{action}",
            json={"email": "admin@queuesmart.com", "customer_email": "nobody@gmail.com"},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "User not in queue for this service"


def test_serving_or_removing_a_user_for_missing_service_returns_not_found():
    for action in ["serve", "remove"]:
        response = client.post(
            f"/api/queues/999/{action}",
            json={"email": "admin@queuesmart.com", "customer_email": "alice@gmail.com"},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Service not found"
