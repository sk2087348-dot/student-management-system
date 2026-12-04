# Student Management System

A full-stack Student Management System built with **Python, Flask, MySQL, HTML, CSS, and JavaScript**.

It provides a responsive web dashboard and a REST API for managing student records stored in a MySQL database, along with a menu-driven CLI script (`student_management.py`).

## Features

- **Dashboard Overview**: Live counters for Total Students, Male, Female, and unique Departments.
- **Create (Add Student)**: Server-side and client-side validated student registration form, including duplicate ID conflict handling (`409 Conflict`).
- **Read (View & Filter)**: Responsive student directory table with quick client-side filtering and one-click Edit/Delete row actions.
- **Search**: Search students by exact Student ID or partial Student Name (with escaped SQL `LIKE` wildcards).
- **Update**: Load an existing student record by ID into the update form and save changes to MySQL.
- **Delete**: Delete confirmation modal before removing a student record.
- **Optional Administrator Authentication**: Configurable session-based login with password hashing (`werkzeug.security`), `HttpOnly` / `SameSite=Lax` session cookies, and CSRF token protection for public deployments.
- **Mobile Responsiveness**: Collapsible sidebar drawer on tablet/mobile viewports and stacked card table layout on small screens (`<= 700px`) to prevent horizontal overflow.
- **CLI Support**: Updated command-line interface in `student_management.py` sharing the same `.env` configuration and input validators.

## Technology Stack

- **Backend**: Python 3, Flask, Waitress (production WSGI server), `python-dotenv`
- **Database**: MySQL, `mysql-connector-python` (connection pooling & parameterized queries)
- **Frontend**: HTML5, CSS3 (responsive grid/sidebar), Vanilla JavaScript (`fetch` API, safe DOM rendering)
- **Testing**: `pytest`

## Project Structure

```text
STUDENT_MANAGEMENT DATABASE
│
├── app.py                        # Flask REST API and web server
├── db.py                         # MySQL connection pooling from .env
├── validators.py                 # Shared input validation & sanitization helpers
├── student_management.py         # Interactive CLI interface
├── database_setup.sql            # Clean SQL script to create database and table
├── student management system.sql # Legacy-named SQL schema script
├── requirements.txt              # Pinned Python dependencies
├── .env.example                  # Environment variable template
├── .gitignore                    # Git exclusion rules (.env, caches, backups)
├── README.md                     # Project documentation & deployment guide
│
├── frontend/
│   ├── index.html                # Responsive dashboard & login UI
│   ├── style.css                 # Blue/white theme & mobile layout styles
│   └── script.js                 # Frontend state, API calls, XSS-safe DOM updates
│
└── tests/
    ├── conftest.py               # Pytest fixtures using isolated test database
    ├── test_api.py               # API CRUD, validation, error & auth tests
    └── test_validators.py        # Unit tests for validation helpers
```

## Database Setup

1. Start your MySQL server.
2. Run [database_setup.sql](database_setup.sql) in MySQL Workbench or the MySQL CLI:

```sql
SOURCE database_setup.sql;
```

This creates the `management_system` database and the `students` table with columns:
`student_id`, `name`, `age`, `gender`, `city`, `department`.

## Installation & Configuration

1. **Clone the repository and navigate to the project folder:**

```bash
git clone <your-repository-url>
cd "STUDENT_MANAGEMENT DATABASE"
```

2. **Create and activate a virtual environment (recommended):**

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate
```

3. **Install dependencies:**

```bash
pip install -r requirements.txt
```

4. **Configure environment variables:**

Copy `.env.example` to `.env` and fill in your local MySQL credentials:

```bash
cp .env.example .env
```

Never commit `.env` to GitHub. To generate a strong `SECRET_KEY` and an admin password hash (for authenticated/public deployments):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('your-strong-password'))"
```

## Running the Application

### Development Mode

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Production Mode (Waitress)

Set `FLASK_ENV=production`, `AUTH_ENABLED=true`, `SECRET_KEY`, and `ADMIN_PASSWORD_HASH` in your `.env`, then run:

```bash
python app.py
```

### Command-Line Interface (CLI)

```bash
python student_management.py
```

## REST API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Check application and MySQL connection status |
| `GET` | `/api/auth/status` | Check authentication state and retrieve CSRF token |
| `POST` | `/api/auth/login` | Sign in as administrator (when `AUTH_ENABLED=true`) |
| `POST` | `/api/auth/logout` | Sign out and clear session |
| `GET` | `/api/students` | List all students ordered by `student_id` |
| `GET` | `/api/students/stats` | Get total, gender, and department counts |
| `POST` | `/api/students` | Add a new student (`201 Created` or `409 Conflict`) |
| `GET` | `/api/students/search?name=...` | Search students by partial name |
| `GET` | `/api/students/<student_id>` | Retrieve a single student by ID |
| `PUT` | `/api/students/<student_id>` | Update an existing student by ID |
| `DELETE` | `/api/students/<student_id>` | Delete a student by ID |

## Running Automated Tests

Automated tests run against a separate database (`TEST_DB_NAME=management_system_test`) so your main `management_system` database is never modified.

```bash
python -m pytest -v
```

## Screenshots

> Add screenshots of your running application in a `screenshots/` folder before publishing:
>
> - `screenshots/desktop-dashboard.png` — Desktop dashboard & student table
> - `screenshots/add-student.png` — Add Student form & validation
> - `screenshots/mobile-view.png` — Mobile responsive layout

## Deployment Guide

When deploying publicly (e.g., Render, Railway, PythonAnywhere, or a VPS):

1. **Hosted MySQL Database**: Provision a managed MySQL 8 database and run `database_setup.sql` to create the `students` table.
2. **Production Environment Variables**: Configure the following in your hosting provider's environment settings (never commit `.env`):
   - `FLASK_ENV=production`
   - `FLASK_DEBUG=false`
   - `HOST=0.0.0.0`
   - `PORT=5000` (or platform-assigned `$PORT`)
   - `SECRET_KEY=<64-char-random-hex>`
   - `AUTH_ENABLED=true`
   - `ADMIN_USERNAME=admin`
   - `ADMIN_PASSWORD_HASH=<werkzeug-hash>`
   - `SESSION_COOKIE_SECURE=true` (when served over HTTPS)
   - `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` pointing to the hosted MySQL instance.
3. **Production Server**: Run `python app.py` (which uses Waitress when `FLASK_ENV=production`), or on Linux run `gunicorn -w 2 -b 0.0.0.0:$PORT app:app` behind an HTTPS reverse proxy (Nginx / platform TLS).
4. **Verify Deployment**:
   - Check `GET /api/health` returns `{"status": "ok", "database": "connected"}`.
   - Open `/` from both desktop and mobile browsers, verify the Sign In prompt appears when `AUTH_ENABLED=true`, and test adding, searching, updating, and deleting a synthetic test record.

## Author

**Muhammad Saqib** — BS Artificial Intelligence Student
