
import csv
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import EmailStr

import auth
import database


router = APIRouter(prefix="/api/reports", tags=["reports"])


# ---------- 1. ACCESS CONTROL ----------

def check_admin(email: str):
    if not auth.is_admin(email):
        raise HTTPException(
            status_code=403,
            detail="Administrator access required"
        )


# ---------- 2. REPORT QUERIES ----------

def add_date_filters(where, params, column, date_from, date_to):
    if date_from is not None:
        where.append(f"{column} >= %s")
        params.append(date_from)

    if date_to is not None:
        where.append(f"{column} < DATE_ADD(%s, INTERVAL 1 DAY)")
        params.append(date_to)


def get_customer_history(date_from=None, date_to=None, service_id=None):
    where = ["1=1"]
    params = []

    add_date_filters(
        where, params, "qh.created_at", date_from, date_to
    )

    if service_id is not None:
        where.append("qh.service_id = %s")
        params.append(service_id)

    query = f"""
        SELECT
            uc.email,
            COALESCE(up.full_name, '') AS full_name,
            qh.service_id,
            qh.service_name,
            qh.outcome,
            qh.created_at
        FROM queue_history qh
        JOIN user_credentials uc
            ON uc.id = qh.user_id
        LEFT JOIN user_profiles up
            ON up.email = uc.email
        WHERE {" AND ".join(where)}
        ORDER BY qh.created_at DESC
    """

    with database.connection_scope() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, tuple(params))
            return list(cursor.fetchall())


def get_service_activity(date_from=None, date_to=None, service_id=None):
    queue_date_conditions = []
    params = []

    add_date_filters(
        queue_date_conditions,
        params,
        "qe.joined_at",
        date_from,
        date_to
    )

    join_conditions = " AND ".join(queue_date_conditions)

    query = f"""
        SELECT
            s.id AS service_id,
            s.name,
            s.description,
            s.expected_duration,
            COUNT(qe.id) AS total_entries,
            COALESCE(SUM(qe.status = 'served'), 0) AS users_served,
            COALESCE(SUM(qe.status = 'waiting'), 0) AS currently_waiting,
            COALESCE(SUM(qe.status = 'canceled'), 0) AS canceled_entries,
            AVG(
                CASE
                    WHEN qe.status = 'served'
                         AND qe.served_at IS NOT NULL
                    THEN TIMESTAMPDIFF(
                        SECOND, qe.joined_at, qe.served_at
                    ) / 60.0
                END
            ) AS average_wait_minutes
        FROM services s
        LEFT JOIN queues q
            ON q.service_id = s.id
        LEFT JOIN queue_entries qe
            ON qe.queue_id = q.id
            {"AND " + join_conditions if join_conditions else ""}
        {"WHERE s.id = %s" if service_id is not None else ""}
        GROUP BY
            s.id, s.name, s.description, s.expected_duration
        ORDER BY s.id
    """

    if service_id is not None:
        params.append(service_id)

    with database.connection_scope() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, tuple(params))
            return list(cursor.fetchall())


def get_queue_statistics(date_from=None, date_to=None, service_id=None):
    where = ["1=1"]
    params = []

    add_date_filters(
        where, params, "qe.joined_at", date_from, date_to
    )

    if service_id is not None:
        where.append("q.service_id = %s")
        params.append(service_id)

    query = f"""
        SELECT
            COUNT(qe.id) AS total_entries,
            COALESCE(SUM(qe.status = 'served'), 0) AS users_served,
            COALESCE(SUM(qe.status = 'waiting'), 0) AS currently_waiting,
            COALESCE(SUM(qe.status = 'canceled'), 0) AS canceled_entries,
            AVG(
                CASE
                    WHEN qe.status = 'served'
                         AND qe.served_at IS NOT NULL
                    THEN TIMESTAMPDIFF(
                        SECOND, qe.joined_at, qe.served_at
                    ) / 60.0
                END
            ) AS average_wait_minutes
        FROM queue_entries qe
        JOIN queues q ON q.id = qe.queue_id
        WHERE {" AND ".join(where)}
    """

    with database.connection_scope() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, tuple(params))
            return cursor.fetchone()


# ---------- 3. REPORT ROUTES ----------

@router.get("/customers")
def customer_history_report(
    email: EmailStr,
    date_from: date | None = None,
    date_to: date | None = None,
    service_id: int | None = Query(default=None, gt=0)
):
    check_admin(str(email))

    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="Invalid date range")

    return get_customer_history(date_from, date_to, service_id)


@router.get("/services")
def service_activity_report(
    email: EmailStr,
    date_from: date | None = None,
    date_to: date | None = None,
    service_id: int | None = Query(default=None, gt=0)
):
    check_admin(str(email))

    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="Invalid date range")

    return get_service_activity(date_from, date_to, service_id)


@router.get("/statistics")
def queue_statistics_report(
    email: EmailStr,
    date_from: date | None = None,
    date_to: date | None = None,
    service_id: int | None = Query(default=None, gt=0)
):
    check_admin(str(email))

    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="Invalid date range")

    return get_queue_statistics(date_from, date_to, service_id)


# ---------- 4. CSV EXPORT ----------

@router.get("/export")
def export_report(
    email: EmailStr,
    report_type: Literal[
        "customers", "services", "statistics"
    ],
    date_from: date | None = None,
    date_to: date | None = None,
    service_id: int | None = Query(default=None, gt=0)
):
    check_admin(str(email))

    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="Invalid date range")

    if report_type == "customers":
        rows = get_customer_history(date_from, date_to, service_id)

    elif report_type == "services":
        rows = get_service_activity(date_from, date_to, service_id)

    else:
        rows = [get_queue_statistics(date_from, date_to, service_id)]

    output = io.StringIO()
    
    if rows:
        writer = csv.DictWriter(
            output,
            fieldnames=list(rows[0].keys())
        )
        writer.writeheader()

        for row in rows:
            writer.writerow({
                key: value.isoformat() if hasattr(value, "isoformat") else value
                for key, value in row.items()
            })

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                f"attachment; filename={report_type}_report.csv"
        }
    )
