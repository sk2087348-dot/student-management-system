"""Pytest fixtures using an isolated MySQL test database."""

import os
from dotenv import load_dotenv
import mysql.connector
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from db import reset_pools

load_dotenv()

TEST_DB_NAME = os.getenv("TEST_DB_NAME", "management_system_test").strip()
if TEST_DB_NAME == os.getenv("DB_NAME", "management_system").strip():
    raise RuntimeError(
        "TEST_DB_NAME must be different from DB_NAME to protect real data."
    )


def _connect_mysql_server():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost").strip(),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root").strip(),
        password=os.getenv("DB_PASSWORD"),
    )


@pytest.fixture(scope="session")
def setup_test_database():
    """Ensure the isolated test database and students table exist once per test run."""
    conn = _connect_mysql_server()
    cursor = conn.cursor()
    try:
        cursor.execute(f"USE `{TEST_DB_NAME}`")
        cursor.execute("SELECT 1 FROM students LIMIT 1")
        cursor.fetchall()
    except mysql.connector.Error:
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{TEST_DB_NAME}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cursor.execute(f"USE `{TEST_DB_NAME}`")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                student_id INT NOT NULL AUTO_INCREMENT,
                name VARCHAR(100) NOT NULL,
                age INT NOT NULL,
                gender VARCHAR(20) NOT NULL,
                city VARCHAR(100) NOT NULL,
                department VARCHAR(100) NOT NULL,
                PRIMARY KEY (student_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    yield

    reset_pools()


@pytest.fixture
def clean_students_table(setup_test_database):
    """Clear the test students table before each test for isolation."""
    conn = _connect_mysql_server()
    cursor = conn.cursor()
    cursor.execute(f"USE `{TEST_DB_NAME}`")
    cursor.execute("DELETE FROM students")
    conn.commit()
    cursor.close()
    conn.close()


@pytest.fixture
def client(clean_students_table):
    """Flask test client with authentication disabled (local mode)."""
    reset_pools()
    app = create_app(
        {
            "TESTING": True,
            "DB_NAME": TEST_DB_NAME,
            "AUTH_ENABLED": False,
        }
    )
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture
def auth_client(clean_students_table):
    """Flask test client with administrator authentication and CSRF enabled."""
    reset_pools()
    app = create_app(
        {
            "TESTING": True,
            "DB_NAME": TEST_DB_NAME,
            "AUTH_ENABLED": True,
            "ADMIN_USERNAME": "admin_test",
            "ADMIN_PASSWORD_HASH": generate_password_hash("StrongPass!2026"),
        }
    )
    with app.test_client() as test_client:
        yield test_client
