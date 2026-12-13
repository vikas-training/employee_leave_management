# Employee Leave Management System

A two-application Flask project. The browser talks only to the Client Flask app through jQuery AJAX. The Client app keeps the API JWT in a server-side filesystem session and calls the separate REST API. The API owns authentication, authorization, validation, business rules, persistence, caching and audit logging.

## Requirements

- Python 3.10+
- pip
- A modern browser

SQLite is used for local development. No separate database server is required.

## Setup

Run these commands from this project directory.

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Both applications load settings from the root `.env` file. It is ignored by Git. Generate two different random keys (each at least 32 characters) and put them in `SECRET_KEY` and `JWT_SECRET_KEY`; keep them stable across restarts:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

The `.env` file should also contain `SESSION_COOKIE_SECURE=false` for local HTTP, `API_BASE_URL=http://127.0.0.1:5001`, and `DATABASE_URL=sqlite:///leave_management.db`. Do not commit `.env` or share its secret values. For HTTPS deployments, set `SESSION_COOKIE_SECURE=true`.

## Create the database and demo accounts

In the activated virtual environment, run:

```bash
python -m api_app.seed
```

With `JWT_SECRET_KEY` configured in the current terminal, this creates the two required business tables and inserts demo accounts if they do not already exist. Passwords are hashed with Werkzeug.

Demo accounts:

| Role | Email | Password |
|---|---|---|
| Admin | admin@example.com | Admin@123 |
| Employee | employee@example.com | Employee@123 |
| Employee | alex@example.com | Employee@123 |
| Employee | priya.sharma@example.com | Employee@123 |
| Employee | jordan.lee@example.com | Employee@123 |
| Employee | morgan.chen@example.com | Employee@123 |
| Employee | sofia.patel@example.com | Employee@123 |

These are classroom demo credentials only. Employee passwords are hashed before storage. Change them before any deployment. The database is created locally and is excluded from Git.

## Run the applications

Open two terminals in the project root and activate the same virtual environment in both. The `.env` file supplies the required keys to both applications.

**Terminal 1 — REST API (port 5001):**

```powershell
python -m api_app.seed
python -m api_app.run
```

**Terminal 2 — Client UI (port 5000):**

```bash
python -m client_app.run
```

Open <http://127.0.0.1:5000>.

Both keys are required at startup, and each must contain at least 32 characters.

## Run tests

From the project root, with the virtual environment activated:

```bash
pytest -v
```

The tests use a separate in-memory SQLite database and Flask test clients. They do not require either development server to be running.

## Main API endpoints

All protected endpoints require `Authorization: Bearer <JWT>`.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/login` | Authenticate and issue JWT |
| GET | `/api/auth/me` | Current user |
| GET | `/api/leaves` | List requests (admin: all; employee: own) |
| POST | `/api/leaves` | Create own request (employee) |
| GET | `/api/leaves/<id>` | Read request (admin or owner) |
| PUT/PATCH | `/api/leaves/<id>` | Update pending own request |
| DELETE | `/api/leaves/<id>` | Cancel pending own request |
| PATCH | `/api/leaves/<id>/decision` | Admin approves/rejects pending request |

Optional list filters: `status`, `employee_id`, `start_date`, `end_date`. Employee scope is always enforced by the API regardless of supplied filters.

## Design notes

- **Database:** exactly two business tables: `Employee` and `LeaveRequest`. The role is a field on `Employee`; the relationship is bidirectional.
- **Authentication:** API JWTs are returned only to the Client Flask server. Browser JavaScript never receives the JWT.
- **Client session:** Flask-Session stores the client session on the server filesystem. The cookie contains only the session identifier.
- **CSRF:** the client creates a per-session token. AJAX requests send it in `X-CSRF-Token`; mutating client routes validate it.
- **Authorization:** role and ownership checks happen in API endpoints, not only in the UI. Employees cannot set `status` or `admin_comment`.
- **Leave rules:** leave dates must be today or later, and start dates must be on or before end dates. Pending or approved requests for the same employee cannot overlap; rejected requests do not block a later request. Only pending requests can be edited, cancelled or decided.
- **Caching:** the API caches leave lists for 30 seconds with role/user/filter-scoped keys. Every successful mutation clears the leave-list cache. Login and tokens are never cached.
- **Logging:** both applications write rotating logs under `logs/`; each log rotates at 500 KB and retains three backups. Passwords, hashes, tokens, cookies and secrets are not logged.
- **Errors:** expected validation/authentication/authorization errors return safe JSON. Unexpected errors are logged server-side and return a generic message.
- **Local security:** HTTP is used only for local classroom execution. Use HTTPS, secure cookies, a production session backend, managed secrets and a production database when deploying. The client redirects back to login when the API reports an expired or invalid token.

### Demonstrate API cache behavior

The API list response includes a `cached` flag. With the API running, this PowerShell example shows a cache miss, a cache hit, then a fresh read after a mutation:

```powershell
$login = Invoke-RestMethod -Uri http://127.0.0.1:5001/api/auth/login -Method Post -ContentType application/json -Body '{"email":"employee@example.com","password":"Employee@123"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
(Invoke-RestMethod -Uri http://127.0.0.1:5001/api/leaves -Headers $headers).cached # False
(Invoke-RestMethod -Uri http://127.0.0.1:5001/api/leaves -Headers $headers).cached # True
$start = (Get-Date).Date.AddDays((Get-Random -Minimum 3000 -Maximum 30000)).ToString("yyyy-MM-dd")
$body = @{ leave_type = "Annual"; start_date = $start; end_date = $start; reason = "Cache demonstration" } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:5001/api/leaves -Method Post -Headers $headers -ContentType application/json -Body $body | Out-Null
(Invoke-RestMethod -Uri http://127.0.0.1:5001/api/leaves -Headers $headers).cached # False after mutation
```

The cache TTL is 30 seconds; the automated test `tests/test_cache.py` verifies this sequence too.

## Demonstration checklist

1. Start the API and Client in separate terminals.
2. Sign in as `employee@example.com`; create a request and see the list update without a page reload.
3. Sign in as `admin@example.com`; inspect all requests and approve/reject a pending request.
4. Try an employee action against another employee's request through the API; it should return 404/403.
5. Inspect `logs/api.log` and `logs/client.log`.
6. Run `pytest -v` to demonstrate authorization, validation, client session and cache invalidation tests.

## Project layout

```text
employee_leave_management/
├── api_app/                 # REST API application
│   ├── app/                 # app factory, config, models, routes, services
│   ├── tests/               # API tests
│   ├── seed.py
│   └── run.py
├── client_app/              # separate browser-facing Flask application
│   ├── templates/
│   ├── static/
│   ├── tests/
│   └── run.py
├── requirements.txt
└── README.md
```
