from datetime import datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from main import app
import reports

client = TestClient(app)

ADMIN = "admin@queuesmart.com"


@pytest.fixture(autouse=True)
def fake_report_data(monkeypatch):
    # Only admin@queuesmart.com is an admin in these tests.
    monkeypatch.setattr(reports.auth, "is_admin", lambda email: email == ADMIN)

    # Fake report rows, so the tests don't need a real database.
    monkeypatch.setattr(reports, "get_customer_history", lambda date_from, date_to, service_id: [
        {
            "email": "alice@gmail.com",
            "full_name": "Alice",
            "service_id": 1,
            "service_name": "Dine In",
            "outcome": "Served",
            "created_at": datetime(2026, 12, 4, 10, 50),
        },
    ])
    monkeypatch.setattr(reports, "get_service_activity", lambda date_from, date_to, service_id: [
        {
            "service_id": 1,
            "name": "Fish & Chips",  # the & checks special characters don't break the PDF
            "users_served": Decimal("3"),
            "average_wait_minutes": Decimal("2.09"),
        },
    ])
    monkeypatch.setattr(reports, "get_queue_statistics", lambda date_from, date_to, service_id: {
        "total_entries": 4,
        "users_served": Decimal("3"),
        "average_wait_minutes": None,
    })


@pytest.mark.parametrize("report_type", ["customers", "services", "statistics"])
def test_admin_can_export_each_report_as_pdf(report_type):
    response = client.get(f"/api/reports/export?email={ADMIN}&report_type={report_type}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert f"{report_type}_report.pdf" in response.headers["content-disposition"]
    # Every PDF file starts with these bytes.
    assert response.content.startswith(b"%PDF")


def test_export_works_with_filters():
    response = client.get(
        f"/api/reports/export?email={ADMIN}&report_type=customers"
        "&date_from=2026-12-01&date_to=2026-12-31&service_id=1"
    )

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")


def test_export_with_no_rows_still_makes_a_pdf(monkeypatch):
    monkeypatch.setattr(reports, "get_customer_history", lambda date_from, date_to, service_id: [])

    response = client.get(f"/api/reports/export?email={ADMIN}&report_type=customers")

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")


def test_export_requires_admin():
    response = client.get("/api/reports/export?email=user@queuesmart.com&report_type=customers")

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access required"


def test_export_rejects_start_date_after_end_date():
    response = client.get(
        f"/api/reports/export?email={ADMIN}&report_type=customers"
        "&date_from=2026-12-31&date_to=2026-12-01"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid date range"


def test_export_rejects_unknown_report_type():
    response = client.get(f"/api/reports/export?email={ADMIN}&report_type=pizza")

    assert response.status_code == 422


def test_format_cell_turns_values_into_text():
    assert reports.format_cell(None) == ""
    assert reports.format_cell(datetime(2026, 12, 4, 10, 50)) == "2026-12-04 10:50"
    assert reports.format_cell(Decimal("3")) == "3"  # whole number, no ".0"
    assert reports.format_cell(Decimal("2.09446")) == "2.1"  # rounded to 1 decimal
    assert reports.format_cell("Dine In") == "Dine In"
