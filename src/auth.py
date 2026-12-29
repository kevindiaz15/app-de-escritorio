from __future__ import annotations

import re
from typing import Any

import bcrypt

from .db import DatabaseError, fetch_one, transaction


class AuthError(Exception):
    pass


def _pw_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_pw_bytes(password), bcrypt.gensalt(rounds=12)).decode("utf-8")


def validate_password(password: str) -> str | None:
    if len(password) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if not re.search(r"[a-z]", password) or not re.search(r"[A-Z]", password):
        return "La contraseña debe contener mayúsculas y minúsculas."
    if not re.search(r"\d", password):
        return "La contraseña debe contener al menos un número."
    return None


def role_name(tipo_persona: str | None) -> str:
    if tipo_persona in ("Administrador", "SuperAdmin"):
        return "Administrador"
    return "Usuario"


def format_user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "senombre": row.get("senombre"),
        "apellido": row["apellido"],
        "seapellido": row.get("seapellido"),
        "telefono": row["telefono"],
        "direccion": row["direccion"],
        "email": row["email"],
        "municipio_id": row.get("municipio_id"),
        "role": role_name(row.get("tipo_persona")),
        "activo": bool(row["activo"]),
    }


def authenticate(email: str, password: str) -> dict[str, Any]:
    try:
        row = fetch_one(
            "SELECT u.*, tp.tipo_persona FROM users u "
            "LEFT JOIN tipo_personas tp ON tp.id = u.tipo_persona_id "
            "WHERE u.email = %s LIMIT 1",
            (email.strip().lower(),),
        )
    except DatabaseError as exc:
        raise AuthError(str(exc)) from None

    if not row or not row["activo"]:
        raise AuthError("Las credenciales son incorrectas o la cuenta está desactivada.")
    try:
        valid = bcrypt.checkpw(_pw_bytes(password), row["password"].encode("utf-8"))
    except (ValueError, AttributeError):
        valid = False
    if not valid:
        raise AuthError("Las credenciales son incorrectas o la cuenta está desactivada.")
    return format_user(row)


def register_user(data: dict[str, Any]) -> dict[str, Any]:
    email = data["email"].strip().lower()
    password_error = validate_password(data["password"])
    if password_error:
        raise AuthError(password_error)
    if data["password"] != data["password_confirmation"]:
        raise AuthError("La confirmación de contraseña no coincide.")

    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE email = %s LIMIT 1", (email,))
                if cur.fetchone():
                    raise AuthError("Ya existe un usuario registrado con ese correo electrónico.")
                cur.execute("SELECT id FROM municipios WHERE id = %s LIMIT 1", (data["municipio_id"],))
                if not cur.fetchone():
                    raise AuthError("El municipio seleccionado no existe.")
                cur.execute("SELECT id FROM tipo_personas WHERE tipo_persona = 'Usuario' LIMIT 1")
                role_row = cur.fetchone()
                if role_row:
                    role_id = role_row["id"]
                else:
                    cur.execute("INSERT INTO tipo_personas (tipo_persona) VALUES ('Usuario')")
                    role_id = cur.lastrowid
                cur.execute(
                    "INSERT INTO users (name, senombre, apellido, seapellido, telefono, direccion, "
                    "email, password, municipio_id, tipo_persona_id, activo, created_at, updated_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, NOW(), NOW())",
                    (
                        data["name"].strip(),
                        data.get("senombre") or None,
                        data["apellido"].strip(),
                        data.get("seapellido") or None,
                        data["telefono"].strip(),
                        data["direccion"].strip(),
                        email,
                        hash_password(data["password"]),
                        data["municipio_id"],
                        role_id,
                    ),
                )
                user_id = cur.lastrowid
    except DatabaseError as exc:
        raise AuthError(str(exc)) from None

    row = fetch_one(
        "SELECT u.*, tp.tipo_persona FROM users u "
        "LEFT JOIN tipo_personas tp ON tp.id = u.tipo_persona_id WHERE u.id = %s",
        (user_id,),
    )
    return format_user(row)


def update_profile(user_id: int, data: dict[str, Any]) -> dict[str, Any]:
    email = data["email"].strip().lower()
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE email = %s AND id <> %s LIMIT 1", (email, user_id))
                if cur.fetchone():
                    raise AuthError("Ya existe otro usuario con ese correo electrónico.")
                cur.execute(
                    "UPDATE users SET name = %s, senombre = %s, apellido = %s, seapellido = %s, "
                    "telefono = %s, direccion = %s, email = %s, "
                    "email_verified_at = CASE WHEN email <> %s THEN NULL ELSE email_verified_at END, "
                    "updated_at = NOW() WHERE id = %s",
                    (
                        data["name"].strip(),
                        data.get("senombre") or None,
                        data["apellido"].strip(),
                        data.get("seapellido") or None,
                        data["telefono"].strip(),
                        data["direccion"].strip(),
                        email,
                        email,
                        user_id,
                    ),
                )
    except DatabaseError as exc:
        raise AuthError(str(exc)) from None

    row = fetch_one(
        "SELECT u.*, tp.tipo_persona FROM users u "
        "LEFT JOIN tipo_personas tp ON tp.id = u.tipo_persona_id WHERE u.id = %s",
        (user_id,),
    )
    return format_user(row)


def change_password(user_id: int, current_password: str, new_password: str) -> None:
    error = validate_password(new_password)
    if error:
        raise AuthError(error)
    row = fetch_one("SELECT password FROM users WHERE id = %s", (user_id,))
    if not row or not bcrypt.checkpw(_pw_bytes(current_password), row["password"].encode("utf-8")):
        raise AuthError("La contraseña actual es incorrecta.")
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE users SET password = %s, updated_at = NOW() WHERE id = %s",
                    (hash_password(new_password), user_id),
                )
    except DatabaseError as exc:
        raise AuthError(str(exc)) from None
