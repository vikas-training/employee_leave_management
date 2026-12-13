# Employee Leave Management System

A two-application Flask project for managing employee leave requests. The browser communicates only with the Client Flask application, which stores the API JWT and user identity in a server-side Flask session. The REST API owns authentication, authorization, validation, persistence, caching, and audit logging.

Repository: <https://github.com/vikas-training/employee_leave_management>

## Features

### Employee

- Sign in with email and password.
- View a dashboard summary of Pending, Approved, and Rejected requests.
- Create leave requests with a leave type, date range, and reason.
- View only the employee's own requests.
- Edit or cancel requests while they remain Pending.
- Submit requests only for today or future dates.
- Receive validation errors for missing fields, invalid dates, and overlapping active leave.

### Administrator

- View all employee requests with employee details.
- Filter requests by status, employee ID, or date range.
- Open a dedicated status page for Pending, Approved, or Rejected requests.
- Open a dedicated employee history page.
- Approve or reject Pending requests from a dedicated decision page.
- Add an optional administrator comment.
- Cannot change a request that has already been Approved or Rejected.

### Security and application behavior

- Passwords are hashed with Werkzeug security utilities.
- JWT authentication protects API routes.
- Employee ownership and administrator roles are enforced by the API.
- The Client stores the API token server-side; it is never exposed to JavaScript or URLs.
- State-changing Client routes use a per-session CSRF token.
- API responses use JSON and safe error messages.
- Leave-list caching uses a 30-second TTL and role/user/filter-scoped keys.
- Mutations invalidate cached leave lists.
- API and Client logs rotate at 500 KB and retain three backups.
- Sensitive values are excluded from logs and source control.

## Technology

- Python 3.10 or newer
- Flask 3
- Flask-SQLAlchemy
- Flask-JWT-Extended
- Flask-Caching
- Flask-Session
- Werkzeug password hashing
- python-dotenv
- jQuery and Bootstrap 5
- SQLite for local development
- pytest

## Project structure

```text
employee_leave_management/
├── api_app/
│   ├── app/
│   │   ├── routes/
│   │   │   ├── auth.py
│   │   │   └── leaves.py
│   │   ├── __init__.py
│   │   ├── models.py
│   │   └── utils.py
│   ├── __init__.py
│   ├── run.py
│   └── seed.py
├── client_app/
│   ├── static/css/style.css
│   ├── templates/
│   │   ├── base.html
│   │   ├── dashboard.html
│   │   ├── decide_leave.html
│   │   ├── edit_leave.html
│   │   ├── employee_history.html
│   │   ├── login.html
│   │   └── requests.html
│   ├── __init__.py
│   ├── app.py
│   └── run.py
├── tests/
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_cache.py
│   ├── test_client.py
│   ├── test_leaves_api.py
│   └── test_permissions.py
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## Setup

Run all commands from the project root.

### 1. Create and activate a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Create the local `.env`

Create `.env` in the project root:

```dotenv
SECRET_KEY=<different-random-client-secret-at-least-32-characters>
JWT_SECRET_KEY=<different-random-api-secret-at-least-32-characters>
SESSION_COOKIE_SECURE=false
API_BASE_URL=http://127.0.0.1:5001
DATABASE_URL=sqlite:///leave_management.db
```

Generate suitable values:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Run the command twice and use a different value for each key. `.env` is ignored by Git and must not be committed or shared.

For HTTPS deployment, set `SESSION_COOKIE_SECURE=true`. Local HTTP is intended only for classroom development.

### 3. Create the database and demo accounts

```bash
python -m api_app.seed
```

This creates the `employee` and `leave_request` tables and inserts demo accounts if their email addresses do not already exist.

## Demo accounts

All demo passwords are classroom-only values and are stored as hashes.

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@example.com` | `Admin@123` |
| Employee | `employee@example.com` | `Employee@123` |
| Employee | `alex@example.com` | `Employee@123` |
| Employee | `priya.sharma@example.com` | `Employee@123` |
| Employee | `jordan.lee@example.com` | `Employee@123` |
| Employee | `morgan.chen@example.com` | `Employee@123` |
| Employee | `sofia.patel@example.com` | `Employee@123` |

Change all demo credentials before deployment.

## Run the applications

Open two terminals in the project root and activate the same virtual environment in both.

Terminal 1 - REST API:

```bash
python -m api_app.run
```

The API listens at `http://127.0.0.1:5001`.

Terminal 2 - Client:

```bash
python -m client_app.run
```

Open `http://127.0.0.1:5000`.

The Client application loads the API URL from `API_BASE_URL`. The API token is kept in the server-side session and is never returned to browser JavaScript.

## Client routes

| Route | Access | Purpose |
|---|---|---|
| `GET /login` | Public | Sign-in page |
| `POST /client/login` | Public | Authenticate through the API and create a Client session |
| `POST /client/logout` | Authenticated | Clear the Client session |
| `GET /dashboard` | Authenticated | Role-specific dashboard and summary |
| `GET /requests?status=<status>` | Authenticated | View Pending, Approved, or Rejected requests |
| `GET /employees/<id>/history` | Administrator | View one employee's request history |
| `GET /leaves/<id>/edit` | Employee | Load a Pending request for editing |
| `GET /leaves/<id>/decision` | Administrator | Load a Pending request for approval or rejection |
| `GET /client/leaves` | Authenticated | Load filtered requests through AJAX |
| `POST /client/leaves` | Employee | Create a request |
| `PATCH /client/leaves/<id>` | Employee owner | Update a Pending request |
| `DELETE /client/leaves/<id>` | Employee owner | Cancel a Pending request |
| `PATCH /client/leaves/<id>/decision` | Administrator | Approve or reject a Pending request |

## REST API

Protected endpoints require:

```http
Authorization: Bearer <JWT>
```

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| `POST` | `/api/auth/login` | Public | Validate credentials and issue a JWT |
| `GET` | `/api/auth/me` | Authenticated | Return current user identity and role |
| `GET` | `/api/leaves` | Admin/Employee | List requests; employees receive only their own |
| `POST` | `/api/leaves` | Employee | Create a request |
| `GET` | `/api/leaves/<id>` | Admin/Owner | Read one request |
| `PUT` or `PATCH` | `/api/leaves/<id>` | Owner | Update a Pending request |
| `DELETE` | `/api/leaves/<id>` | Owner | Cancel/delete a Pending request |
| `PATCH` | `/api/leaves/<id>/decision` | Administrator | Approve or reject a Pending request |

Supported list filters:

- `status`: `Pending`, `Approved`, or `Rejected`
- `employee_id`: positive integer; available to administrators
- `start_date`: `YYYY-MM-DD`
- `end_date`: `YYYY-MM-DD`

The API returns JSON with appropriate status codes: `200`, `201`, `400`, `401`, `403`, `404`, `409`, and `500` for unexpected server errors. It does not expose password hashes, tokens, stack traces, or secret values.

## Business rules

- Employees can read, edit, and cancel only their own requests.
- Employees cannot approve or reject requests.
- Administrators can view all requests and decide only Pending requests.
- A request must contain a leave type, start date, end date, and reason.
- Start and end dates must be today or later.
- `start_date` must be on or before `end_date`.
- Pending and Approved leave periods for the same employee cannot overlap.
- Rejected requests do not block later requests.
- Employees cannot set `status`, `admin_comment`, or `employee_id`.
- Only Pending requests can be edited, cancelled, or decided.
- An administrator cannot change an already Approved or Rejected request.

## Caching

The API caches leave-list responses for 30 seconds. Cache keys include the actor role, actor ID, status, employee ID, and date filters. This prevents one employee from receiving another employee's cached private data.

Every successful create, update, delete, approval, or rejection clears the leave-list cache. Login responses and access tokens are never cached.

To demonstrate cache behavior:

1. Sign in as an employee and request `GET /api/leaves`.
2. The first response has `"cached": false`.
3. Repeat the request within 30 seconds; it has `"cached": true`.
4. Create, edit, or cancel a request.
5. Repeat the list request; it has `"cached": false` because the mutation invalidated the cache.

The automated test in `tests/test_cache.py` verifies the cache hit and invalidation sequence.

## Logging

Both applications write rotating logs under `logs/`:

- `logs/api.log`
- `logs/client.log`

Logs record authentication outcomes, authorization denials, leave activity, application startup, and unexpected server errors. Passwords, password hashes, JWTs, session cookies, and secret keys are never logged.

## Tests

Run the complete test suite:

```bash
pytest -v
```

The suite currently contains 51 tests covering:

- Authentication and invalid token handling
- Role and ownership authorization
- Employee leave creation and editing
- Past-date, date-range, and overlap validation
- Pending-only cancellation and decisions
- Administrator filtering and history
- Client session and CSRF behavior
- Dedicated edit, decision, and history pages
- Cache hits and mutation invalidation
- Required environment configuration

Tests use an in-memory SQLite database and Flask test clients. They do not require either development server to be running.

## Demonstration checklist

1. Start the API and Client applications.
2. Sign in as `employee@example.com`.
3. Create a future leave request and confirm that the dashboard summary updates.
4. Attempt to create an overlapping request and confirm the validation message.
5. Open the Pending status page and edit the request.
6. Sign in as `admin@example.com`.
7. Open a Pending request, approve or reject it, and add an optional comment.
8. Open an employee's history page and filter it by status.
9. Inspect `logs/api.log` and `logs/client.log`.
10. Run `pytest -v`.

## Deployment notes

- Use strong, unique secrets stored by the deployment platform.
- Set `SESSION_COOKIE_SECURE=true` and serve the application over HTTPS.
- Use a production session backend rather than filesystem sessions.
- Use a managed database instead of local SQLite.
- Replace demo accounts and passwords.
- Keep `.env`, database files, virtual environments, logs, and session files out of source control.
- Restrict network access and apply a suitable CORS policy only if cross-origin access is required.

## Repository branches

- `main` - stable integrated application
- `feature/authentication` - authentication and session work
- `feature/leave-api` - leave API and business rules
- `feature/client-ui` - dashboard and dedicated workflow pages
- `feature/testing` - automated test coverage
