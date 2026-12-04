"""Database configuration and MySQL connection pool management."""

import os
from dotenv import load_dotenv
from mysql.connector import pooling

# Load environment variables from .env if present
load_dotenv()

_pools = {}


def get_db_config(database=None):
    """Build MySQL connection configuration from environment variables."""
    host = os.getenv("DB_HOST", "localhost").strip()
    port_raw = os.getenv("DB_PORT", "3306").strip()
    user = os.getenv("DB_USER", "").strip()
    password = os.getenv("DB_PASSWORD")
    db_name = (database or os.getenv("DB_NAME", "")).strip()

    if not user:
        raise RuntimeError("DB_USER environment variable is not set.")
    if password is None:
        raise RuntimeError("DB_PASSWORD environment variable is not set.")
    if not db_name:
        raise RuntimeError("DB_NAME environment variable is not set.")

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise RuntimeError("DB_PORT must be a valid integer.") from exc

    config = {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "database": db_name,
        "charset": "utf8mb4",
    }

    if os.getenv("DB_SSL", "false").strip().lower() in {"1", "true", "yes", "on"}:
        config["ssl_disabled"] = False
        ssl_ca = os.getenv("DB_SSL_CA", "").strip()
        if ssl_ca:
            config["ssl_ca"] = ssl_ca

    return config


def get_connection(database=None):
    """Return a connection from a reusable MySQL connection pool."""
    config = get_db_config(database=database)
    pool_key = (
        config["host"],
        config["port"],
        config["user"],
        config["database"],
    )

    if pool_key not in _pools:
        _pools[pool_key] = pooling.MySQLConnectionPool(
            pool_name=f"sms_pool_{len(_pools) + 1}",
            pool_size=5,
            pool_reset_session=True,
            **config,
        )

    return _pools[pool_key].get_connection()


def reset_pools():
    """Clear cached connection pools (useful when switching test configs)."""
    _pools.clear()
