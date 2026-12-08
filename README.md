# Student Dashboard System

A student-record management application built with FastAPI, PostgreSQL,
SQLAlchemy, Docker Compose, and a vanilla HTML/CSS/JavaScript frontend.

The application supports creating, viewing, updating, deleting, filtering,
sorting, and paginating student records. PostgreSQL stores the records
persistently, while FastAPI exposes the API and serves the web dashboard.

## Architecture

```mermaid
flowchart LR
    Browser["Browser<br/>http://localhost:8000"] -->|HTTP| API["FastAPI API<br/>student-fastapi"]
    API -->|SQLAlchemy / psycopg<br/>db:5432| DB["PostgreSQL 17<br/>student-postgres-db"]
    DB --> Volume[("postgres_data<br/>persistent volume")]
    API --> Web["web/<br/>HTML + CSS + JavaScript"]
```

### How the containers communicate

Docker Compose creates a private network for the services:

```text
Browser
  |
  | localhost:8000
  v
FastAPI container (student-fastapi)
  |
  | postgresql+psycopg://student_user:student_password@db:5432/student_db
  v
PostgreSQL container (student-postgres-db)
  |
  v
postgres_data volume
```

The API must use `db` as the database hostname inside Compose. `localhost`
inside the API container would refer to the API container itself, not
PostgreSQL.

## Project layout

```text
C:\FastAPI
├── postgress-infra
│   ├── compose.yml       # PostgreSQL and FastAPI services
│   ├── Dockerfile        # FastAPI image definition
│   ├── main.py           # Database-backed FastAPI application
│   └── README.md         # Container-specific notes
├── web
│   ├── index.html         # Dashboard page
│   ├── app.js             # Frontend API calls and interactions
│   └── styles.css         # Dashboard styling
├── templates              # Older server-rendered examples
├── revision              # Earlier learning/example code
├── pyproject.toml         # Local Python project dependencies
└── README.md              # This documentation
```

The production-style Compose image copies only `postgress-infra/main.py` and
the `web/` directory. The older example folders are not required by the
containerized application.

## Requirements

- Docker Desktop with Docker Compose
- PowerShell on Windows
- Ports `8000` and `5432` available

You do not need to install Python or PostgreSQL on the host to run the
containerized stack.

## Start the application

From the repository root:

```powershell
cd C:\FastAPI
docker compose -f postgress-infra\compose.yml up --build
```

Or start it in the background:

```powershell
docker compose -f postgress-infra\compose.yml up -d --build
```

The PostgreSQL healthcheck runs first. The API starts only after PostgreSQL is
healthy, and the FastAPI startup hook also retries the database connection.

Open the dashboard at:

```text
http://localhost:8000/
```

Open interactive API documentation at:

```text
http://localhost:8000/docs
```

Use `localhost`, not `0.0.0.0`, in the browser.

## Stop the application

Stop and remove the containers and Compose network:

```powershell
docker compose -f postgress-infra\compose.yml down
```

This keeps the `postgres_data` volume and its records.

Stop the containers and delete all stored database records:

```powershell
docker compose -f postgress-infra\compose.yml down -v
```

The `-v` option is destructive for the database data. The next startup
creates a new empty database and table.

## Useful Docker commands

View container status:

```powershell
docker compose -f postgress-infra\compose.yml ps
```

View API logs:

```powershell
docker compose -f postgress-infra\compose.yml logs -f api
```

View PostgreSQL logs:

```powershell
docker compose -f postgress-infra\compose.yml logs -f db
```

Rebuild after changing Python or frontend files:

```powershell
docker compose -f postgress-infra\compose.yml up -d --build
```

Validate the Compose file without starting services:

```powershell
docker compose -f postgress-infra\compose.yml config
```

## Database configuration

The Compose database uses:

```text
Database: student_db
User:     student_user
Password: student_password
Host:     db (inside Compose)
Port:     5432
```

The API receives this connection string from Compose:

```text
postgresql+psycopg://student_user:student_password@db:5432/student_db
```

The database is stored in the named Docker volume `postgres_data`, so normal
`docker compose down` and container recreation do not delete student records.
The API creates the `student_records` table automatically if it does not
already exist. It does not seed or reset data automatically.

For a real deployment, replace the example database password with a secret and
avoid committing credentials to source control.

## API endpoints

### Current database-backed endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/students` | List students with filtering, sorting, and pagination |
| `GET` | `/students/{student_id}` | Get one student |
| `POST` | `/CreateStudent` | Create a student |
| `PUT` | `/updateStudent/{student_id}` | Update a student |
| `DELETE` | `/deleteStudent/{student_id}` | Delete a student |

Example request:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/CreateStudent `
  -ContentType "application/json" `
  -Body '{"id":"001","name":"John Doe","age":20,"course":"Computer Science","email":"john@example.com","marks":85}'
```

Example list request:

```powershell
Invoke-RestMethod "http://localhost:8000/students?page=1&limit=10&sort_by=marks&order=desc"
```

### Frontend compatibility endpoints

The existing `web/app.js` uses these routes, which are also provided by
`postgress-infra/main.py`:

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/student` | Get all students as an ID-keyed object |
| `GET` | `/student/{student_id}` | Find one student |
| `GET` | `/paginate` | Paginated dashboard data |
| `GET` | `/filter?course=...` | Filter by course |
| `GET` | `/sort?sort_by=...&order=...` | Sort students |
| `POST` | `/create` | Create from the dashboard |
| `PUT` | `/update/{student_id}` | Edit from the dashboard |
| `DELETE` | `/delete/{student_id}` | Delete from the dashboard |

These compatibility routes allow the existing frontend to work without
rewriting the dashboard around the newer endpoint names.

## Student model

Each student record contains:

```json
{
  "id": "001",
  "name": "John Doe",
  "age": 20,
  "course": "Computer Science",
  "email": "john@example.com",
  "marks": 85
}
```

Validation includes:

- Required student ID, name, age, course, email, and marks
- Age between `0` and `150`
- Marks between `0` and `100`
- Valid email format
- Names containing letters and spaces
- Unique student IDs and email addresses
- Computed grades in API responses

## Local development without Docker

The supported complete workflow is Docker Compose because it provides both
services consistently. For API-only development, install the project
dependencies and provide a reachable PostgreSQL `DATABASE_URL`:

```powershell
cd C:\FastAPI
uv sync
$env:DATABASE_URL = "postgresql+psycopg://student_user:student_password@localhost:5432/student_db"
Set-Location postgress-infra
uv run uvicorn main:app --reload
```

Because `postgress-infra` contains a hyphen, direct local module execution may
be less convenient than running the Compose image. Docker Compose is the
recommended path.

## Local employee authentication API

The separate company employee/authentication API is in `Security/main1.py`.

### Employee portal: frontend and backend

This repository contains two FastAPI applications: the student dashboard and
the separate employee portal. The employee portal's browser interface is
plain HTML, CSS, and JavaScript; FastAPI and Pydantic run on the server as part
of its backend. There is no React, Angular, or Python code running in the
browser.

| Part | Files or technology | Responsibility |
| --- | --- | --- |
| Browser interface | `Security/static/index.html`, `styles.css`, and `app.js` | HTML defines the page, CSS styles it, and JavaScript handles clicks/forms, sends HTTP requests, and renders API responses. |
| Web/API backend | FastAPI in `Security/main1.py` | Matches HTTP methods and paths to Python route functions, handles authentication dependencies, and returns responses. It also serves the static portal files and provides Swagger at `/docs`. |
| Request/response schemas | Pydantic models in `Security/main1.py` | Validates and converts API input, applies field rules, and shapes API output. FastAPI uses these models to describe request and response formats in Swagger. |
| Database access | SQLAlchemy, PostgreSQL, and Alembic | SQLAlchemy reads and writes database rows; Alembic applies database schema migrations. Pydantic models describe API data and are not the SQLAlchemy database tables. |

The browser downloads the HTML page and its CSS and JavaScript from FastAPI.
The JavaScript runs in the browser, not in FastAPI. When a user performs an
action, it sends an HTTP request to a URL such as `/login`,
`/employees/me/skills`, or `/admin/employees`. FastAPI matches the request's
HTTP method and path to a route in `Security/main1.py`; the route path is
written in both places, and HTTP is how the browser and server communicate.

A typical protected API request follows this path:

```text
Browser JavaScript
  -> sends JSON and an access token over HTTP
FastAPI
  -> matches the route and validates its request with a Pydantic model
  -> runs authentication/role dependencies
Python route function
  -> uses SQLAlchemy to read or update PostgreSQL
FastAPI
  -> serializes the result using its response model and returns JSON
Browser JavaScript
  -> reads the JSON and updates the page
```

For example, creating an employee sends JSON to `POST /admin/employees`.
FastAPI validates it against `EmployeeCreate` and its nested
`EmployeeProfileInput` Pydantic models, checks the admin dependency, then the
route function writes the account and profile through SQLAlchemy. The
`EmployeeProfileOut` response model shapes the returned data. Invalid input
is rejected by FastAPI/Pydantic before the route performs its database work.
Login is a special case: `/login` accepts OAuth2 form-encoded credentials,
then returns a token that JavaScript includes as a bearer token in later
protected requests.

Pydantic does not draw the UI or create database tables. For example, the
calendar control comes from an HTML `input` with `type="date"`; JavaScript
sends the chosen value, Pydantic validates it as a Python `date`, and
SQLAlchemy stores it in the database.

Configure `DATABASE_URL` and a stable, private `SECRET_KEY` in the repository
root `.env` before running it. Generate a key once with
`python -c "import secrets; print(secrets.token_hex(32))"` and keep it out of
source control. Do not generate a different key on every restart, because
existing access tokens will stop verifying.

From the repository root, start PostgreSQL, apply the schema migrations,
create the first privileged account, and run the API:

```powershell
docker compose -f postgress-infra\compose.yml up -d db
uv run alembic upgrade head
uv run python -m Security.create_privileged_user
uv run uvicorn Security.main1:app --reload
```

Open <http://127.0.0.1:8000/> for the role-aware employee portal. The FastAPI
Swagger interface remains available at <http://127.0.0.1:8000/docs> for direct
API testing. Administrators can create and manage employee records, employees
can view their profile and add skills and education, and CEOs can view
aggregate dashboard counts. The migration creates the initial tables and
applies later schema changes; Alembic tracks the current revision and runs only
migrations that have not already been applied.

### Run the employee portal in Docker Compose

The employee portal has a separate Compose file so it does not replace or
interfere with the student app in `postgress-infra/compose.yml`. Its PostgreSQL
container is private to the Compose network and stores data in a named volume.

Create a separate environment file and fill in both secrets:

```powershell
cd C:\FastAPI
Copy-Item .env.employee.example .env.employee
python -c "import secrets; print(secrets.token_hex(32))"
notepad .env.employee
```

Paste a generated random value into `EMPLOYEE_DB_PASSWORD` and generate a
different value for `SECRET_KEY`. Keep `.env.employee` private; it is ignored
by Git. Use hex values as shown so the database password is safe inside the
connection URL. On a VPS, set `DOMAIN` to the domain name whose DNS points to
that server.

Build the API image, start PostgreSQL, apply the schema, and create the first
privileged account:

```powershell
docker compose --env-file .env.employee -f compose.employee.yml build employee-api
docker compose --env-file .env.employee -f compose.employee.yml up -d employee-db
docker compose --env-file .env.employee -f compose.employee.yml run --rm employee-api uv run --no-sync alembic upgrade head
docker compose --env-file .env.employee -f compose.employee.yml run --rm -it employee-api uv run --no-sync python -m Security.create_privileged_user
docker compose --env-file .env.employee -f compose.employee.yml up -d employee-api
```

Open <http://127.0.0.1:8000/> for the portal and
<http://127.0.0.1:8000/docs> for Swagger. The first privileged-account command
is a one-time setup step, not a normal server startup command.

To run it on a VPS with HTTPS, point your domain's DNS at the server, allow
inbound ports 80 and 443 in its firewall, set `DOMAIN` in `.env.employee`, then
start the public profile:

```powershell
docker compose --env-file .env.employee -f compose.employee.yml --profile public up -d --build
```

The included Caddy service obtains and renews HTTPS certificates for that
domain. The API port is bound only to the server's loopback interface; public
traffic should go through Caddy. This Compose setup is for a server you
administer; a managed hosting platform can instead provide HTTPS and a managed
PostgreSQL database.

Stop the employee services while keeping the database data:

```powershell
docker compose --env-file .env.employee -f compose.employee.yml --profile public down
```

Do not add `-v` unless you intentionally want to delete the database and
Caddy's stored certificate data. For an update that adds a database migration,
build the image, run `alembic upgrade head` with the one-off `run` command above,
then restart the API service.

## Troubleshooting

### The browser shows a connection error

Check that the containers are running:

```powershell
docker compose -f postgress-infra\compose.yml ps
```

If they are stopped, start them:

```powershell
docker compose -f postgress-infra\compose.yml up -d --build
```

Use `http://localhost:8000/`, not `http://0.0.0.0:8000/`.

### The API container exits

Read its logs:

```powershell
docker compose -f postgress-infra\compose.yml logs api
```

Then check the PostgreSQL health status:

```powershell
docker compose -f postgress-infra\compose.yml ps
```

The database should show `healthy`.

### Port 8000 is already in use

Find the process using the port:

```powershell
Get-NetTCPConnection -LocalPort 8000
```

Stop that application or change the host side of the API mapping in
`postgress-infra/compose.yml`, for example `8001:8000`, and then open
`http://localhost:8001/`.

### Port 5432 is already in use

If PostgreSQL is already running on the host, either stop it or change the
host side of the database mapping. The API container still connects to the
Compose service as `db:5432`.

### Data disappeared

Do not use `docker compose down -v` unless you intentionally want to delete the
database volume. Check existing volumes with:

```powershell
docker volume ls
```

## Verification performed

The stack was verified with:

- Python syntax compilation for `postgress-infra/main.py`
- FastAPI route and static frontend smoke tests
- `docker compose ... config`
- Successful API Docker image build
- Live PostgreSQL and FastAPI Compose startup
- Successful requests to `/` and `/docs`
