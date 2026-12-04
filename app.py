"""Flask REST API and web server for the Student Management System."""

from datetime import timedelta
from functools import wraps
import hmac
import logging
import os
import secrets

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
import mysql.connector
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash

from db import get_connection
from validators import (
    escape_like_pattern,
    validate_student_id,
    validate_student_payload,
)

load_dotenv()

STUDENT_COLUMNS = (
    "student_id, name, age AS age, gender AS gender, city AS city, department"
)


def _is_truthy(value):
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def create_app(test_config=None):
    """Application factory for the Student Management System."""
    app = Flask(
        __name__,
        template_folder="frontend",
        static_folder="frontend",
    )

    flask_env = os.getenv("FLASK_ENV", "development").strip().lower()
    is_production = flask_env == "production"

    secret_key = os.getenv("SECRET_KEY", "").strip()
    if not secret_key:
        if is_production and not test_config:
            raise RuntimeError(
                "SECRET_KEY environment variable must be set in production."
            )
        secret_key = secrets.token_hex(32)

    auth_env = os.getenv("AUTH_ENABLED")
    if auth_env is None:
        auth_enabled = is_production
    else:
        auth_enabled = _is_truthy(auth_env)

    cookie_secure_default = "true" if is_production else "false"
    cookie_secure = _is_truthy(
        os.getenv("SESSION_COOKIE_SECURE", cookie_secure_default)
    )

    app.config.update(
        SECRET_KEY=secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=cookie_secure,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        JSON_SORT_KEYS=False,
        AUTH_ENABLED=auth_enabled,
        ADMIN_USERNAME=os.getenv("ADMIN_USERNAME", "admin").strip(),
        ADMIN_PASSWORD_HASH=os.getenv("ADMIN_PASSWORD_HASH", "").strip(),
        DB_NAME=os.getenv("DB_NAME", "management_system").strip(),
    )

    if test_config:
        app.config.update(test_config)

    if is_production and not app.config.get("TESTING"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    def _get_db():
        return get_connection(database=app.config.get("DB_NAME"))

    def _ensure_csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return session["csrf_token"]

    def _verify_csrf():
        if not app.config.get("AUTH_ENABLED"):
            return True
        expected = session.get("csrf_token", "")
        provided = request.headers.get("X-CSRF-Token", "")
        if not expected or not provided:
            return False
        return hmac.compare_digest(expected, provided)

    def auth_required(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if app.config.get("AUTH_ENABLED"):
                if not session.get("authenticated"):
                    return jsonify(
                        {
                            "success": False,
                            "message": "Authentication required. Please log in.",
                        }
                    ), 401
                if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                    if not _verify_csrf():
                        return jsonify(
                            {
                                "success": False,
                                "message": "Invalid or missing CSRF token.",
                            }
                        ), 403
            return view_func(*args, **kwargs)

        return wrapped

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'self'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def _db_error_response(error):
        app.logger.exception("Database operation failed: %s", error)
        if isinstance(error, mysql.connector.InterfaceError):
            return jsonify(
                {
                    "success": False,
                    "message": "Database connection is currently unavailable.",
                }
            ), 503
        return jsonify(
            {
                "success": False,
                "message": "A database error occurred. Please try again later.",
            }
        ), 500

    # ===============================
    # WEB ENTRYPOINT & HEALTH
    # ===============================

    @app.route("/", methods=["GET"])
    def home():
        return render_template("index.html")

    @app.route("/api/health", methods=["GET"])
    def health_check():
        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            return jsonify({"status": "ok", "database": "connected"}), 200
        except (mysql.connector.Error, RuntimeError) as error:
            app.logger.error("Health check failed: %s", error)
            return jsonify(
                {"status": "error", "database": "unavailable"}
            ), 503
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # AUTHENTICATION & SESSION
    # ===============================

    @app.route("/api/auth/status", methods=["GET"])
    def auth_status():
        auth_enabled = bool(app.config.get("AUTH_ENABLED"))
        csrf_token = _ensure_csrf_token()
        return jsonify(
            {
                "auth_enabled": auth_enabled,
                "authenticated": bool(session.get("authenticated"))
                if auth_enabled
                else True,
                "username": session.get("username") if auth_enabled else None,
                "csrf_token": csrf_token,
            }
        ), 200

    @app.route("/api/auth/login", methods=["POST"])
    def login():
        if not app.config.get("AUTH_ENABLED"):
            return jsonify(
                {
                    "success": True,
                    "message": "Authentication is disabled in this environment.",
                    "csrf_token": _ensure_csrf_token(),
                }
            ), 200

        if not _verify_csrf():
            return jsonify(
                {
                    "success": False,
                    "message": "Invalid or missing CSRF token.",
                }
            ), 403

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(
                {"success": False, "message": "Invalid JSON request body."}
            ), 400

        username = str(data.get("username", "")).strip()
        password = data.get("password")

        if not username or not isinstance(password, str) or not password:
            return jsonify(
                {
                    "success": False,
                    "message": "Username and password are required.",
                }
            ), 400

        expected_username = app.config.get("ADMIN_USERNAME", "")
        expected_hash = app.config.get("ADMIN_PASSWORD_HASH", "")
        if not expected_username or not expected_hash:
            app.logger.error(
                "Authentication enabled but ADMIN_PASSWORD_HASH is not configured."
            )
            return jsonify(
                {
                    "success": False,
                    "message": "Server authentication is not configured.",
                }
            ), 503

        username_ok = hmac.compare_digest(username, expected_username)
        password_ok = check_password_hash(expected_hash, password)

        if not (username_ok and password_ok):
            return jsonify(
                {
                    "success": False,
                    "message": "Invalid username or password.",
                }
            ), 401

        session.clear()
        session["authenticated"] = True
        session["username"] = expected_username
        session["csrf_token"] = secrets.token_hex(32)
        session.permanent = True

        return jsonify(
            {
                "success": True,
                "message": "Logged in successfully.",
                "username": expected_username,
                "csrf_token": session["csrf_token"],
            }
        ), 200

    @app.route("/api/auth/logout", methods=["POST"])
    def logout():
        if app.config.get("AUTH_ENABLED") and not _verify_csrf():
            return jsonify(
                {
                    "success": False,
                    "message": "Invalid or missing CSRF token.",
                }
            ), 403

        session.clear()
        new_csrf = _ensure_csrf_token()
        return jsonify(
            {
                "success": True,
                "message": "Logged out successfully.",
                "csrf_token": new_csrf,
            }
        ), 200

    # ===============================
    # VIEW ALL STUDENTS & STATS
    # ===============================

    @app.route("/api/students", methods=["GET"])
    @auth_required
    def get_students():
        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                f"SELECT {STUDENT_COLUMNS} FROM students ORDER BY student_id ASC"
            )
            students = cursor.fetchall()
            return jsonify(students), 200
        except (mysql.connector.Error, RuntimeError) as error:
            return _db_error_response(error)
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    @app.route("/api/students/stats", methods=["GET"])
    @auth_required
    def get_student_stats():
        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COALESCE(SUM(CASE WHEN LOWER(gender) = 'male' THEN 1 ELSE 0 END), 0) AS male,
                    COALESCE(SUM(CASE WHEN LOWER(gender) = 'female' THEN 1 ELSE 0 END), 0) AS female,
                    COALESCE(SUM(CASE WHEN LOWER(gender) NOT IN ('male', 'female') THEN 1 ELSE 0 END), 0) AS other,
                    COUNT(DISTINCT LOWER(department)) AS departments
                FROM students
                """
            )
            stats = cursor.fetchone() or {}
            return jsonify(
                {
                    "total": int(stats.get("total", 0)),
                    "male": int(stats.get("male", 0)),
                    "female": int(stats.get("female", 0)),
                    "other": int(stats.get("other", 0)),
                    "departments": int(stats.get("departments", 0)),
                }
            ), 200
        except (mysql.connector.Error, RuntimeError) as error:
            return _db_error_response(error)
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # ADD STUDENT
    # ===============================

    @app.route("/api/students", methods=["POST"])
    @auth_required
    def add_student():
        data = request.get_json(silent=True)
        cleaned, validation_error = validate_student_payload(
            data, allow_student_id=True
        )
        if validation_error:
            return jsonify({"success": False, "message": validation_error}), 400

        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor()

            if "student_id" in cleaned:
                query = """
                    INSERT INTO students
                    (student_id, name, age, gender, city, department)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """
                values = (
                    cleaned["student_id"],
                    cleaned["name"],
                    cleaned["age"],
                    cleaned["gender"],
                    cleaned["city"],
                    cleaned["department"],
                )
            else:
                query = """
                    INSERT INTO students
                    (name, age, gender, city, department)
                    VALUES (%s, %s, %s, %s, %s)
                """
                values = (
                    cleaned["name"],
                    cleaned["age"],
                    cleaned["gender"],
                    cleaned["city"],
                    cleaned["department"],
                )

            cursor.execute(query, values)
            connection.commit()

            assigned_id = cleaned.get("student_id") or cursor.lastrowid
            return jsonify(
                {
                    "success": True,
                    "message": "Student added successfully!",
                    "student_id": assigned_id,
                    "student": {
                        "student_id": assigned_id,
                        "name": cleaned["name"],
                        "age": cleaned["age"],
                        "gender": cleaned["gender"],
                        "city": cleaned["city"],
                        "department": cleaned["department"],
                    },
                }
            ), 201

        except mysql.connector.IntegrityError as error:
            if connection:
                connection.rollback()
            if error.errno == 1062:
                return jsonify(
                    {
                        "success": False,
                        "message": "Student ID already exists.",
                    }
                ), 409
            return _db_error_response(error)

        except (mysql.connector.Error, RuntimeError) as error:
            if connection:
                connection.rollback()
            return _db_error_response(error)

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # SEARCH BY NAME
    # ===============================

    @app.route("/api/students/search", methods=["GET"])
    @auth_required
    def search_by_name():
        name = request.args.get("name", "").strip()
        if not name:
            return jsonify(
                {
                    "success": False,
                    "message": "Please enter a student name.",
                }
            ), 400

        if len(name) > 100:
            return jsonify(
                {
                    "success": False,
                    "message": "Search query must be 100 characters or fewer.",
                }
            ), 400

        escaped_name = escape_like_pattern(name)
        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor(dictionary=True)
            query = f"""
                SELECT {STUDENT_COLUMNS}
                FROM students
                WHERE name LIKE %s ESCAPE '\\\\'
                ORDER BY student_id ASC
            """
            cursor.execute(query, (f"%{escaped_name}%",))
            students = cursor.fetchall()
            return jsonify(students), 200
        except (mysql.connector.Error, RuntimeError) as error:
            return _db_error_response(error)
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # SEARCH BY ID
    # ===============================

    @app.route("/api/students/<int:student_id>", methods=["GET"])
    @auth_required
    def search_by_id(student_id):
        valid_id, id_error = validate_student_id(student_id)
        if id_error:
            return jsonify({"success": False, "message": id_error}), 400

        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor(dictionary=True)
            query = f"SELECT {STUDENT_COLUMNS} FROM students WHERE student_id = %s"
            cursor.execute(query, (valid_id,))
            student = cursor.fetchone()

            if not student:
                return jsonify(
                    {"success": False, "message": "Student ID not found."}
                ), 404

            return jsonify(student), 200
        except (mysql.connector.Error, RuntimeError) as error:
            return _db_error_response(error)
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # UPDATE STUDENT
    # ===============================

    @app.route("/api/students/<int:student_id>", methods=["PUT"])
    @auth_required
    def update_student(student_id):
        valid_id, id_error = validate_student_id(student_id)
        if id_error:
            return jsonify({"success": False, "message": id_error}), 400

        data = request.get_json(silent=True)
        cleaned, validation_error = validate_student_payload(
            data, allow_student_id=False
        )
        if validation_error:
            return jsonify({"success": False, "message": validation_error}), 400

        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor()

            cursor.execute(
                "SELECT student_id FROM students WHERE student_id = %s",
                (valid_id,),
            )
            if cursor.fetchone() is None:
                return jsonify(
                    {"success": False, "message": "Student ID not found."}
                ), 404

            query = """
                UPDATE students
                SET
                    name = %s,
                    age = %s,
                    gender = %s,
                    city = %s,
                    department = %s
                WHERE student_id = %s
            """
            values = (
                cleaned["name"],
                cleaned["age"],
                cleaned["gender"],
                cleaned["city"],
                cleaned["department"],
                valid_id,
            )
            cursor.execute(query, values)
            connection.commit()

            return jsonify(
                {
                    "success": True,
                    "message": "Student updated successfully!",
                    "student": {
                        "student_id": valid_id,
                        "name": cleaned["name"],
                        "age": cleaned["age"],
                        "gender": cleaned["gender"],
                        "city": cleaned["city"],
                        "department": cleaned["department"],
                    },
                }
            ), 200

        except (mysql.connector.Error, RuntimeError) as error:
            if connection:
                connection.rollback()
            return _db_error_response(error)

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # DELETE STUDENT
    # ===============================

    @app.route("/api/students/<int:student_id>", methods=["DELETE"])
    @auth_required
    def delete_student(student_id):
        valid_id, id_error = validate_student_id(student_id)
        if id_error:
            return jsonify({"success": False, "message": id_error}), 400

        connection = None
        cursor = None
        try:
            connection = _get_db()
            cursor = connection.cursor()
            cursor.execute(
                "DELETE FROM students WHERE student_id = %s",
                (valid_id,),
            )

            if cursor.rowcount == 0:
                return jsonify(
                    {"success": False, "message": "Student ID not found."}
                ), 404

            connection.commit()
            return jsonify(
                {
                    "success": True,
                    "message": "Student deleted successfully!",
                }
            ), 200

        except (mysql.connector.Error, RuntimeError) as error:
            if connection:
                connection.rollback()
            return _db_error_response(error)

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    # ===============================
    # JSON ERROR HANDLERS FOR API
    # ===============================

    @app.errorhandler(404)
    def handle_not_found(error):
        if request.path.startswith("/api/"):
            return jsonify(
                {"success": False, "message": "API endpoint not found."}
            ), 404
        return error

    @app.errorhandler(405)
    def handle_method_not_allowed(error):
        if request.path.startswith("/api/"):
            return jsonify(
                {"success": False, "message": "HTTP method not allowed."}
            ), 405
        return error

    @app.errorhandler(500)
    def handle_internal_error(error):
        app.logger.exception("Unhandled server error: %s", error)
        if request.path.startswith("/api/"):
            return jsonify(
                {"success": False, "message": "Internal server error."}
            ), 500
        return error

    return app


app = create_app()


if __name__ == "__main__":
    flask_env = os.getenv("FLASK_ENV", "development").strip().lower()
    default_host = "0.0.0.0" if flask_env == "production" else "127.0.0.1"
    host = os.getenv("HOST", default_host).strip()
    port = int(os.getenv("PORT", "5000"))
    debug = _is_truthy(os.getenv("FLASK_DEBUG", "false"))

    if flask_env == "production":
        from waitress import serve

        app.logger.info("Starting production Waitress server on %s:%s", host, port)
        serve(app, host=host, port=port)
    else:
        app.run(host=host, port=port, debug=debug)
