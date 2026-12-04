# Team Handoff

## What's new

The backend smart estimate is implemented in `backend/queues.py`. It uses the
median of recent completion-to-completion intervals for a service, rounds up to
whole minutes, and multiplies that service rate by the customer's queue
position. It falls back to the service's configured expected duration until at
least three customers have been served. Queue responses now include
`estimated_wait_basis`, with the value `historical` or `configured`.

The historical interval is a throughput signal, not a precise measurement of
how long an individual order takes. Keep the UI wording approximate and show
which basis is being used.

## Feature details

The feature improves the existing estimated-wait value. Previously, the backend
used only the service's configured expected duration:

`estimated wait = queue position × configured duration`

Now it can adapt that per-customer duration to recent activity:

1. The backend reads the most recent 21 `served_at` timestamps for the selected
   service from persisted queue entries. These provide up to 20 intervals
   between completed customers.
2. With at least three completions, it takes the median of the positive
   completion-to-completion intervals. The median reduces the influence of an
   unusually long gap; the result is rounded up to whole minutes.
3. If there are fewer than three completions, it uses the service's configured
   expected duration instead.
4. It multiplies the chosen per-customer duration by the customer's current
   position in serving order. The API returns both `estimated_wait` and
   `estimated_wait_basis`, so the UI can say whether the estimate uses recent
   activity or the configured fallback.

This reuses Assignment 4's persisted `queue_entries.served_at` data; no new
table or schema change is needed. It estimates throughput from one completed
customer to the next, so idle periods can affect the result. We have to present it as an
approximation, not a guaranteed service time.

## Completed: My backend part

**Scope:** Implemented the historical wait-time estimator and its backend
coverage.

How the code changed:

- `get_recent_service_completion_times` queries Assignment 4's persisted
  completion timestamps for the selected service, newest first.
- `estimate_service_minutes` derives a per-customer estimate from that history
  and marks its basis as `historical`; when history is insufficient, it keeps
  the configured duration and marks the basis as `configured`.
- `calculate_wait` applies the per-customer estimate to the queue position.
  Customer status and admin queue responses now include the basis along with
  the wait in minutes, allowing the frontend to explain the number.
- No database schema changes were made. Focused tests cover the query,
  historical calculation, fallback, and response fields.

Files changed for this part:

- `backend/queues.py` — estimator, database query, and response fields.
- `backend/tests/fake_database.py` — configures fake queue tests to exercise the
  no-history fallback.
- `backend/tests/test_queue_entries_database.py` — covers the recent-history
  query, median estimate, and fallback.
- `backend/tests/test_queues.py` — covers estimate basis in customer and admin
  queue responses.

The focused queue tests passed: **53 passed**. A full backend test run had
database-backed failures because the local environment did not have
`DB_HOST`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` configured.

## Teammate 1: customer queue experience

**Scope:** `frontend/src/pages/QueueStatus.jsx` and
`frontend/src/pages/Dashboard.jsx`.

1. Read `estimated_wait` and `estimated_wait_basis` from the existing queue
   responses; don't calculate the estimate again in the browser.
2. Label historical estimates as based on recent queue activity. Label the
   configured fallback clearly (for example, based on the service's expected
   duration).
3. Keep the existing position and wait information visible, and describe the
   number as approximate.
4. Verify the views work for both basis values and when the user has no active
   queues.

## Teammate 2: admin view, integration, and demo

**Scope:** `frontend/src/pages/AdminQueue.jsx` and
`backend/tests/test_queues.py` (coordinate before editing files currently
being changed by someone else).

1. In the admin queue list, identify whether each estimate is historical or
   using the configured fallback; keep the existing serve-next workflow
   unchanged.
2. Add or adjust focused API tests for both estimate basis values and verify
   queue ordering and wait values remain consistent.
3. Prepare a short demo: show a service with too little history (configured
   fallback), serve at least three customers, then show that later queue
   estimates use historical activity.
4. Run the backend test suite and the frontend build, and report any failures
   without masking them.

## Completed: Teammate 2 part

- `frontend/src/pages/AdminQueue.jsx`: each person in the admin queue list now
  shows where their wait came from, for example "estimated wait about 10
  minutes (based on recent queue activity)". A small `waitBasisText` function
  turns `estimated_wait_basis` into that text, the same way the customer pages
  do. The serve-next workflow is unchanged.
- `backend/tests/test_queues.py`: two new tests use fake history (customers
  served 5 minutes apart) to check that the admin queue switches to
  `historical`, and that priority order, wait times and the customer's own
  status all agree.
- Results: backend tests **148 passed**, backend coverage **86%** (excluding
  test files), frontend build passes.

### Demo script (smart wait estimate)

Do this on a service where fewer than 3 customers have been served. You can
check by looking at the admin queue: it will say "based on the service's
expected time".

1. **Show the fallback.** Log in as a customer and join the queue. The Queue
   Status page says the wait is based on the service's expected time per person.
2. **Build some history.** Log in as the admin, open the Admin Queue for that
   service and click serve next. Have a customer rejoin, then serve again. Do
   this until **3 customers have been served**. Do it all within a few minutes:
   the estimate uses the gaps between serves, so a long break (for example,
   overnight) would make the estimate very large.
3. **Show the smart estimate.** Join the queue with a customer again. The
   customer page and the admin queue now both say the wait is based on recent
   queue activity, and the number reflects how fast you actually served people.
4. **Explain it.** The app looks at the gaps between recent serves, takes the
   median (so one slow customer doesn't throw it off), and multiplies it by
   your place in line. With too little history it falls back to the service's
   set duration.

## Integration checklist

- The customer and admin screens use the API's estimate and basis rather than
  re-implementing the formula.
- The estimate is explicitly presented as approximate.
- With insufficient service history, the configured duration remains the
  fallback.
- Existing report and queue behavior still works.
