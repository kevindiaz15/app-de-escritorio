from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import pymysql
from pymysql.cursors import DictCursor

from .config import ENV_FILE, db_settings


class DatabaseError(Exception):
    pass


def _connect() -> pymysql.connections.Connection:
    settings = db_settings()
    missing = [k for k in ("host", "user", "database", "password") if not settings[k]]
    if missing:
        names = {"host": "DB_HOST", "user": "DB_USERNAME", "database": "DB_DATABASE", "password": "DB_PASSWORD"}
        raise DatabaseError(f"Faltan parámetros de conexión en {ENV_FILE}: " + ", ".join(names[k] for k in missing))

    options: dict[str, Any] = {
        "host": settings["host"],
        "port": settings["port"],
        "user": settings["user"],
        "password": settings["password"],
        "database": settings["database"],
        "charset": settings["charset"],
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 15,
        "read_timeout": 30,
        "write_timeout": 30,
    }
    if settings["ssl_mode"] == "REQUIRED":
        options["ssl"] = {"ssl": {}}

    try:
        return pymysql.connect(**options)
    except pymysql.MySQLError as exc:
        raise DatabaseError(f"No se pudo conectar al servidor MySQL ({exc.args[0] if exc.args else 'error'}): {exc}") from None


@contextmanager
def connection() -> Iterator[pymysql.connections.Connection]:
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


def fetch_all(sql: str, params: tuple | list | None = None) -> list[dict[str, Any]]:
    try:
        with connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return list(cur.fetchall())
    except DatabaseError:
        raise
    except pymysql.MySQLError as exc:
        raise DatabaseError(f"Error al consultar la base de datos: {exc}") from None


def fetch_one(sql: str, params: tuple | list | None = None) -> dict[str, Any] | None:
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction() -> Iterator[pymysql.connections.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except pymysql.MySQLError as exc:
        conn.rollback()
        raise DatabaseError(f"Error en la operación de base de datos: {exc}") from None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def test_connection() -> dict[str, Any]:
    row = fetch_one("SELECT VERSION() AS version, DATABASE() AS database_name, CURRENT_USER() AS `current_user`")
    if not row:
        raise DatabaseError("No se obtuvo respuesta del servidor de base de datos.")
    return row
