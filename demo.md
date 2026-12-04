# QueueSmart Project Demo

This guide starts the complete app locally: the React frontend, FastAPI backend,
and MySQL database. The frontend calls the backend through Vite's `/api` proxy,
so both servers need to be running during the demo.

## Prerequisites

- Node.js 22 or newer and npm
- Python 3.10 or newer
- MySQL 8.0 or newer, running locally (the schema uses MySQL-specific features)
- A terminal opened at the repository root

## 1. Create and seed the database in MySQL Workbench

1. Open MySQL Workbench and connect to your local MySQL server.
2. Open a new SQL query tab and run:

   ```sql
   CREATE DATABASE IF NOT EXISTS restaurant_management
     CHARACTER SET utf8mb4
     COLLATE utf8mb4_0900_ai_ci;
   ```

3. In the **SCHEMAS** panel, refresh the list and double-click
   `restaurant_management` so it becomes the default schema for the connection.
4. Open the project's `backend/schema.sql` in Workbench (**File → Open SQL
   Script**). Confirm `restaurant_management` is still the selected default
   schema, then click the lightning-bolt **Execute** button.
5. Refresh **SCHEMAS** and expand `restaurant_management → Tables`. You should
   see the project tables, including `services`, `queues`, and `queue_entries`.

The schema creates the tables, adds three sample services, and inserts starter
accounts. It uses `CREATE TABLE IF NOT EXISTS` and `INSERT IGNORE`, so it does
not reset existing records when run again.

The backend reads its connection details from environment variables. Set them
in the terminal where you will start the backend:

```bash
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_NAME=restaurant_management
export DB_USER=root
export DB_PASSWORD='your_mysql_password'
```

Use the same MySQL host, port, username, and password as your MySQL connection.
Replace `your_mysql_password` with your actual password; do not
commit real database credentials to the repository. Workbench is the database
client used to create/inspect the database; the backend still connects directly
to MySQL using these environment variables.

## 2. Start the backend

Open a terminal at the repository root and run:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set the database environment variables from step 1 in this same terminal, then
start the API:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Keep this terminal open. Check that the backend is responding by visiting
<http://localhost:8000/api/health>; it should return `{"status":"ok"}`. The API
documentation is available at <http://localhost:8000/docs>.

## 3. Start the frontend

Open a second terminal at the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints, normally <http://localhost:5173>. Keep this terminal
open too. Vite forwards requests under `/api` to the backend at
`http://localhost:8000`.

## 4. Live demo run-of-show

The schema seeds these local demo accounts:

| Role | Email | Password |
| --- | --- | --- |
| Administrator | `admin@queuesmart.com` | `admin1234` |
| User | `user@queuesmart.com` | `user1234` |

These are development/demo credentials only.

Use two browser profiles (or a regular and a private window): keep the
administrator signed in in one, and use the other for the customer. This avoids
logging one person out when switching roles.

### Walkthrough

1. **Show administrator login and service management.** Sign in to the first
   browser as `admin@queuesmart.com`. Open **Admin → Admin Services** and create
   a service named `Demo Pickup`, with a short description, expected duration
   of 5 minutes, and Medium priority. If reusing a service from a previous demo,
   use one with fewer than three served entries to demonstrate the switch from
   configured to historical estimates; otherwise create a new service name.
2. **Open its queue.** Go to **Admin → Admin Queue**, select `Demo Pickup`, and
   click **Open queue** if it is not already open.
3. **Show customer login and queue interaction.** In the second browser, sign
   in as `user@queuesmart.com`. Open **Queue → Join Queue**, select `Demo
   Pickup`, and join. Then open **Queue → Queue Status** to show the position
   and estimated wait.
4. **Show admin queue management.** Return to the administrator browser and
   reload the Admin Queue page to fetch the new entry. (Waiting entries do not
   auto-refresh when someone joins.) Point out the priority and wait estimate,
   then click **Serve next**. The entry becomes served and disappears from the
   waiting list.
5. **Demonstrate the smart wait estimator.** The implemented feature is a
   historical/statistical estimator, not a generative AI model. Initially it
   falls back to the service's configured 5-minute duration. To activate the
   historical estimate, repeat the customer's join/serve cycle until this
   service has at least **three served entries**. Leave at least two seconds
   between serves so their completion timestamps are distinct. Join once more
   and refresh Queue Status. The backend now estimates minutes per person from
   the median gap between recent completion timestamps (using up to 21 recent
   completions), then multiplies by queue position. For technical evidence,
   open <http://localhost:8000/docs>, run `GET /api/queues/mine` with
   `user@queuesmart.com`, and point out `estimated_wait_basis: "historical"`.
   Before three completions, it should say `"configured"` instead.
6. **Show database persistence in Workbench.** Open a SQL tab for
   `restaurant_management` and run:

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

   Show that served and waiting records are stored in MySQL. Refreshing the
   page or restarting the app does not erase them.
7. **Show reporting.** In the administrator browser, open **Admin → Reports**.
   Enter `admin@queuesmart.com`. Optionally set both date filters to today's
   date to focus on this demo, then click **Generate Reports**. Show the queue
   statistics, customer history, and service activity, and optionally click an
   **Export CSV** button.
8. **Optionally show closing a queue.** Return to Admin Queue and click
   **Close queue**. Explain that this cancels any customers still waiting; it
   does not delete the queue or its history.

The current customer join form submits priority `1` for everyone, so customers
joining through the UI are served in arrival order. The backend supports
priorities 1–5 and serves higher values first.

## Troubleshooting

- **Backend reports missing database settings:** export all five `DB_*`
  variables in the backend terminal, then restart Uvicorn.
- **Database connection error:** make sure MySQL is running and that the host,
  port, database name, user, and password are correct.
- **Login or service list fails:** confirm the schema import completed
  successfully and that the backend terminal has no database errors.
- **Frontend cannot reach the API:** keep the backend running on port `8000`;
  Vite's proxy is configured for that address.
- **Port already in use:** stop the old server with `Ctrl+C`, or use the new
  port printed by Vite and update the browser URL.

Queue and account data is stored in MySQL, so it remains after the servers stop.
For a clean presentation, close any old open queue and open a fresh one before
the walkthrough.
