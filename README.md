# QueueSmart

QueueSmart is a restaurant queue-management web app. Customers can register,
join a service queue, check their position and estimated wait, and view queue
activity. Administrators can manage services and queues, serve customers, and
view reports. The app uses a React frontend, a FastAPI backend, and MySQL for
persistent data.

## Features

- Customer registration and login, queue joining/leaving, status, history, and
  notifications.
- Admin service management, queue opening/closing, priority-aware serving, and
  reporting.
- Queue entries and queue sessions persist in MySQL.
- Wait estimates use recent served timestamps when enough history exists;
  otherwise, they use the service's configured expected duration. The API
  identifies which basis was used.

The wait estimator is a historical statistical estimate, not a trained AI model.
It uses the median gap between recent served-customer completion timestamps,
then multiplies that per-customer estimate by queue position. Queue order is
higher priority first, with earlier arrivals first among entries of equal
priority. The current customer join form assigns priority `1` to all customers;
the backend supports priorities from 1 to 5.

## Requirements

- Node.js 22.13+ or 24+ and npm
- Python 3.10+
- MySQL 8.0+ (the schema uses MySQL-specific features)
- Git

## Run locally

The app has three parts to run: MySQL, the API, and the frontend. The frontend
uses Vite to proxy `/api` requests to the backend at `http://localhost:8000`.

### 1. Create and initialize the database

Start MySQL, then create the database using MySQL Workbench or a MySQL client:

```sql
CREATE DATABASE IF NOT EXISTS restaurant_management
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

Select `restaurant_management` as the active schema, then execute
[`backend/schema.sql`](backend/schema.sql). It creates the tables and inserts
sample services and development accounts. Its `CREATE TABLE IF NOT EXISTS` and
`INSERT IGNORE` statements do not reset existing records when you run it again.

### 2. Configure and start the backend

From the repository root, create a virtual environment and install Python
dependencies:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

In the same terminal, configure the connection to your MySQL server. Replace
the example password with your own; do not commit real credentials:

```bash
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_NAME=restaurant_management
export DB_USER=root
export DB_PASSWORD='your_mysql_password'
```

Start the API:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Keep the backend terminal open. Verify it at
[`http://localhost:8000/api/health`](http://localhost:8000/api/health), which
should return `{"status":"ok"}`. Interactive API documentation is at
[`http://localhost:8000/docs`](http://localhost:8000/docs).

### 3. Start the frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints, normally
[`http://localhost:5173`](http://localhost:5173). Keep both the frontend and
backend running while using the app.

Run npm commands from `frontend/`; there is no `package.json` in the repository
root.

## Demo walkthrough

The schema seeds local demo accounts:

| Role | Email | Password |
| --- | --- | --- |
| Administrator | `admin@queuesmart.com` | `admin1234` |
| Customer | `user@queuesmart.com` | `user1234` |

These are development-only credentials. Do not use them in a deployed
environment. For a live walkthrough, use two browser profiles (or a regular and
private window) so the admin and customer can stay signed in separately.

1. **Create or choose a service.** In the admin browser, sign in as
   `admin@queuesmart.com`. Open **Admin → Admin Services** and create a service
   named `Demo Pickup`, with a short description, expected duration of 5
   minutes, and a priority. If reusing a service from an earlier demo, using one
   with fewer than three served entries makes the estimator transition easier
   to demonstrate.
2. **Open its queue.** Go to **Admin → Admin Queue**, select `Demo Pickup`, and
   choose **Open queue** if no queue is already open for the service.
3. **Join as a customer.** In the second browser, sign in as
   `user@queuesmart.com`. Open **Queue → Join Queue**, select `Demo Pickup`, and
   join. Then open **Queue → Queue Status** to see the position and estimated
   wait.
4. **Serve the customer.** Return to the admin browser and reload the Admin
   Queue page; the waiting list does not automatically refresh when a customer
   joins. Click **Serve next**. The customer should disappear from the waiting
   list.
5. **Show the historical estimate.** At first, the configured duration is
   used. Repeat the customer's join/serve cycle until the service has at least
   three served entries, leaving a short pause between serves so the completion
   timestamps differ. Join once more and refresh Queue Status. The estimate
   should now be based on recent completion history. To show the API value,
   open `/docs` and call `GET /api/queues/mine` with
   `user@queuesmart.com`; `estimated_wait_basis` should be `"historical"`
   rather than `"configured"`.
6. **Show persistence.** In MySQL Workbench, select the
   `restaurant_management` schema and run:

   ```sql
   SELECT
       s.name AS service,
       q.id AS queue_id,
       q.status AS queue_status,
       uc.email,
       qe.position,
       qe.priority,
       qe.status AS entry_status,
       qe.joined_at,
       qe.served_at
   FROM queue_entries AS qe
   JOIN queues AS q ON q.id = qe.queue_id
   JOIN services AS s ON s.id = q.service_id
   JOIN user_credentials AS uc ON uc.id = qe.user_id
   ORDER BY qe.id DESC
   LIMIT 20;
   ```

   This shows waiting and served entries stored in MySQL. Restarting the
   frontend or backend does not erase the records.
7. **Show reports.** In the admin browser, open **Admin → Reports**, enter
   `admin@queuesmart.com`, and select **Generate Reports**. Optionally filter by
   today's date and export a report as CSV.
8. **Optionally close the queue.** On Admin Queue, choose **Close queue**.
   Explain that this closes the queue session and cancels its entries that are
   still waiting; it does not delete the queue history.

## Tests and frontend checks

Run the backend tests from `backend/` with the virtual environment activated:

```bash
pytest
```

Run frontend lint and production-build checks from `frontend/`:

```bash
npm run lint
npm run build
```

## Project layout

```text
backend/
  main.py             FastAPI app and API router registration
  schema.sql          MySQL tables, relationships, and development seed data
  database.py         MySQL connection setup using DB_* environment variables
  queues.py           Queue operations, admin endpoints, and wait estimation
  services.py         Service CRUD operations and endpoints
  tests/              Backend unit and API tests
frontend/
  src/
    App.jsx           Client-side route table
    components/       Shared UI, including navigation
    pages/            Customer and administrator screens
  vite.config.js      Vite setup and /api development proxy
```

## Useful routes

| Path | Page |
| --- | --- |
| `/` | Dashboard |
| `/login` | Login |
| `/register` | Registration |
| `/join-queue` | Join a queue |
| `/queue-status` | View active queue status |
| `/history` | Customer queue history |
| `/admin` | Admin dashboard |
| `/admin/services` | Manage services |
| `/admin-queue` | Manage service queues |
| `/admin/reports` | Reports |

## Troubleshooting

- **Backend says database settings are missing:** set all five `DB_*`
  environment variables in the backend terminal and restart Uvicorn.
- **Database connection fails:** verify MySQL is running and that the host,
  port, database name, user, and password are correct.
- **Login or service loading fails:** confirm `backend/schema.sql` completed
  successfully and check the backend terminal for errors.
- **Frontend cannot reach the API:** make sure the backend is listening on port
  `8000`; the Vite proxy is configured for that address.
- **A port is already in use:** stop the other server with `Ctrl+C`, or use the
  alternate port printed by Vite and open the corresponding frontend URL.
- **Admin page does not show new customer entries:** refresh the Admin Queue
  page; its waiting list is loaded on page/service selection and after serving,
  not continuously polled.

Queue and account data is stored in MySQL and persists when the app servers
stop. For a clean demo, close any old open queue and open a fresh one.
