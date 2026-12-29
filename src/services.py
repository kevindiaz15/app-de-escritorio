from __future__ import annotations

import random
import string
from datetime import datetime, timedelta
from typing import Any

from .auth import format_user
from .config import now_bogota
from .db import DatabaseError, fetch_all, fetch_one, transaction

OPENING_HOUR = 6
CLOSING_HOUR = 22
DIGITAL_PAYMENT_METHODS = ("Nequi", "Daviplata", "PSE", "Tarjeta")
PAYMENT_STATES = ("Pendiente", "Pagado", "Reembolsado")
MONTH_NAMES_SHORT = {
    1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic",
}
MONTH_NAMES_FULL = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}
WEEKDAYS = [
    ("lun", "Lun", "Lunes"), ("mar", "Mar", "Martes"), ("mie", "Mié", "Miércoles"),
    ("jue", "Jue", "Jueves"), ("vie", "Vie", "Viernes"), ("sab", "Sáb", "Sábado"),
    ("dom", "Dom", "Domingo"),
]


class ServiceError(Exception):
    pass


def _db_error(exc: DatabaseError) -> ServiceError:
    return ServiceError(str(exc))


def _as_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def _random_code(length: int) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(random.SystemRandom().choice(alphabet) for _ in range(length))


def normalize_payment_method(method: str) -> str:
    clean = str(method or "").strip().lower()
    if "nequi" in clean:
        return "Nequi"
    if "daviplata" in clean:
        return "Daviplata"
    if "pse" in clean:
        return "PSE"
    if "tarjeta" in clean:
        return "Tarjeta"
    return "Efectivo"


def get_departamentos() -> list[dict[str, Any]]:
    try:
        return fetch_all("SELECT id, nombre, codigo FROM departamentos ORDER BY nombre")
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_municipios(departamento_id: int | None = None) -> list[dict[str, Any]]:
    sql = (
        "SELECT m.id, m.codigo, m.nombre, m.departamento_id, d.nombre AS departamento "
        "FROM municipios m LEFT JOIN departamentos d ON d.id = m.departamento_id"
    )
    params: tuple = ()
    if departamento_id:
        sql += " WHERE m.departamento_id = %s"
        params = (departamento_id,)
    sql += " ORDER BY m.nombre"
    try:
        return fetch_all(sql, params)
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_horarios() -> list[dict[str, Any]]:
    try:
        return fetch_all("SELECT id, horarioapertura, horariocierre FROM horario_centro_deportivos ORDER BY id")
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_centros(activos_only: bool = False, ciudad: str | None = None) -> list[dict[str, Any]]:
    sql = (
        "SELECT c.*, m.nombre AS ciudad, d.nombre AS departamento, "
        "(SELECT COUNT(*) FROM canchas ca WHERE ca.centro_deportivo_id = c.id) AS canchas_registradas "
        "FROM centro_deportivos c "
        "LEFT JOIN municipios m ON m.id = c.municipio_id "
        "LEFT JOIN departamentos d ON d.id = m.departamento_id "
        "WHERE 1=1"
    )
    params: list[Any] = []
    if activos_only:
        sql += " AND c.activo = 1"
    if ciudad:
        sql += " AND m.nombre = %s"
        params.append(ciudad)
    sql += " ORDER BY c.nombre"
    try:
        return fetch_all(sql, tuple(params))
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_available_cities() -> list[str]:
    try:
        rows = fetch_all(
            "SELECT DISTINCT m.nombre FROM municipios m "
            "JOIN centro_deportivos c ON c.municipio_id = m.id AND c.activo = 1 "
            "ORDER BY m.nombre"
        )
        return [r["nombre"] for r in rows if r["nombre"]]
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_canchas(centro_id: int | None = None, activas_only: bool = False) -> list[dict[str, Any]]:
    sql = (
        "SELECT ca.*, c.nombre AS sede, c.activo AS sede_activa, "
        "m.nombre AS ciudad, d.nombre AS departamento "
        "FROM canchas ca "
        "LEFT JOIN centro_deportivos c ON c.id = ca.centro_deportivo_id "
        "LEFT JOIN municipios m ON m.id = c.municipio_id "
        "LEFT JOIN departamentos d ON d.id = m.departamento_id "
        "WHERE 1=1"
    )
    params: list[Any] = []
    if centro_id:
        sql += " AND ca.centro_deportivo_id = %s"
        params.append(centro_id)
    if activas_only:
        sql += " AND ca.activo = 1 AND (c.activo = 1 OR c.id IS NULL)"
    sql += " ORDER BY ca.nombre"
    try:
        return fetch_all(sql, tuple(params))
    except DatabaseError as exc:
        raise _db_error(exc) from None


def create_centro(data: dict[str, Any]) -> int:
    sql = (
        "INSERT INTO centro_deportivos (nombre, direccion, telefono, numero_canchas, municipio_id, "
        "descripcion, parqueadero, imagen, activo, created_at, updated_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1, NOW(), NOW())"
    )
    params = (
        data["nombre"].strip(), data["direccion"].strip(), data["telefono"].strip(),
        int(data["numero_canchas"]), int(data["municipio_id"]),
        data.get("descripcion") or "", data["parqueadero"], data.get("imagen") or "estadio1.webp",
    )
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return int(cur.lastrowid)
    except DatabaseError as exc:
        raise _db_error(exc) from None


def update_centro(centro_id: int, data: dict[str, Any]) -> None:
    sql = (
        "UPDATE centro_deportivos SET nombre = %s, direccion = %s, telefono = %s, "
        "numero_canchas = %s, municipio_id = %s, descripcion = %s, parqueadero = %s, "
        "activo = %s, updated_at = NOW() WHERE id = %s"
    )
    params = (
        data["nombre"].strip(), data["direccion"].strip(), data["telefono"].strip(),
        int(data["numero_canchas"]), int(data["municipio_id"]),
        data.get("descripcion") or "", data["parqueadero"],
        1 if data.get("activo", True) else 0, centro_id,
    )
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
    except DatabaseError as exc:
        raise _db_error(exc) from None


def toggle_centro(centro_id: int) -> str:
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT nombre, activo FROM centro_deportivos WHERE id = %s", (centro_id,))
                row = cur.fetchone()
                if not row:
                    raise ServiceError("Sede no encontrada.")
                nuevo = 0 if row["activo"] else 1
                cur.execute("UPDATE centro_deportivos SET activo = %s, updated_at = NOW() WHERE id = %s", (nuevo, centro_id))
                return f"La sede {row['nombre']} fue {'activada' if nuevo else 'desactivada'}."
    except DatabaseError as exc:
        raise _db_error(exc) from None


def remove_centro(centro_id: int) -> tuple[str, str]:
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT nombre FROM centro_deportivos WHERE id = %s", (centro_id,))
                row = cur.fetchone()
                if not row:
                    raise ServiceError("Sede no encontrada.")
                cur.execute("SELECT COUNT(*) AS total FROM canchas WHERE centro_deportivo_id = %s", (centro_id,))
                canchas_count = int(cur.fetchone()["total"])
                cur.execute(
                    "SELECT COUNT(*) AS total FROM centro_deportivos WHERE horario_id = %s AND id <> %s",
                    (centro_id, centro_id),
                )
                horario_refs = int(cur.fetchone()["total"])
                if canchas_count > 0 or horario_refs > 0:
                    cur.execute("UPDATE centro_deportivos SET activo = 0, updated_at = NOW() WHERE id = %s", (centro_id,))
                    if canchas_count > 0:
                        msg = (
                            f"No se eliminó definitivamente la sede '{row['nombre']}' porque tiene "
                            f"{canchas_count} cancha(s) asociada(s). Fue desactivada para conservar "
                            "el historial de reservas y pagos."
                        )
                    else:
                        msg = (
                            f"No se eliminó definitivamente la sede '{row['nombre']}' porque tiene "
                            f"{horario_refs} sede(s) referenciando su horario. "
                            "Fue desactivada para conservar la integridad de los datos."
                        )
                    return "deactivated", msg
                cur.execute("DELETE FROM centro_deportivos WHERE id = %s", (centro_id,))
                return "deleted", f"Sede '{row['nombre']}' eliminada definitivamente."
    except DatabaseError as exc:
        raise _db_error(exc) from None


def create_cancha(data: dict[str, Any]) -> int:
    sql = (
        "INSERT INTO canchas (centro_deportivo_id, nombre, precio, imagen, descripcion, activo, created_at, updated_at) "
        "VALUES (%s, %s, %s, %s, %s, 1, NOW(), NOW())"
    )
    params = (
        int(data["centro_deportivo_id"]), data["nombre"].strip(), int(data["precio"]),
        data.get("imagen") or "can1.jpg", data.get("descripcion") or "",
    )
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return int(cur.lastrowid)
    except DatabaseError as exc:
        raise _db_error(exc) from None


def update_cancha(cancha_id: int, data: dict[str, Any]) -> None:
    sql = (
        "UPDATE canchas SET centro_deportivo_id = %s, nombre = %s, precio = %s, "
        "descripcion = %s, activo = %s, updated_at = NOW() WHERE id = %s"
    )
    params = (
        int(data["centro_deportivo_id"]), data["nombre"].strip(), int(data["precio"]),
        data.get("descripcion") or "", 1 if data.get("activo", True) else 0, cancha_id,
    )
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
    except DatabaseError as exc:
        raise _db_error(exc) from None


def toggle_cancha(cancha_id: int) -> str:
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT nombre, activo FROM canchas WHERE id = %s", (cancha_id,))
                row = cur.fetchone()
                if not row:
                    raise ServiceError("Cancha no encontrada.")
                nuevo = 0 if row["activo"] else 1
                cur.execute("UPDATE canchas SET activo = %s, updated_at = NOW() WHERE id = %s", (nuevo, cancha_id))
                return f"La cancha {row['nombre']} fue {'activada' if nuevo else 'puesta en mantenimiento'}."
    except DatabaseError as exc:
        raise _db_error(exc) from None


def remove_cancha(cancha_id: int) -> tuple[str, str]:
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT nombre FROM canchas WHERE id = %s", (cancha_id,))
                row = cur.fetchone()
                if not row:
                    raise ServiceError("Cancha no encontrada.")
                cur.execute("SELECT COUNT(*) AS total FROM reservas WHERE cancha_id = %s", (cancha_id,))
                reservas_count = int(cur.fetchone()["total"])
                if reservas_count > 0:
                    cur.execute("UPDATE canchas SET activo = 0, updated_at = NOW() WHERE id = %s", (cancha_id,))
                    msg = (
                        f"No se eliminó definitivamente la cancha '{row['nombre']}' porque tiene "
                        f"{reservas_count} reserva(s) asociada(s). Fue desactivada para conservar "
                        "el historial de reservas y pagos."
                    )
                    return "deactivated", msg
                cur.execute("DELETE FROM canchas WHERE id = %s", (cancha_id,))
                return "deleted", f"Cancha '{row['nombre']}' eliminada definitivamente."
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_daily_slots(cancha_id: int, fecha: str, duracion: int = 1) -> dict[str, Any]:
    cancha = fetch_one(
        "SELECT ca.*, c.nombre AS sede, c.activo AS sede_activo, m.nombre AS ciudad "
        "FROM canchas ca LEFT JOIN centro_deportivos c ON c.id = ca.centro_deportivo_id "
        "LEFT JOIN municipios m ON m.id = c.municipio_id WHERE ca.id = %s",
        (cancha_id,),
    )
    if not cancha:
        raise ServiceError("Cancha no encontrada.")
    try:
        target = datetime.strptime(fecha, "%Y-%m-%d")
    except ValueError:
        raise ServiceError("Formato de fecha inválido (YYYY-MM-DD).") from None
    target = target.replace(hour=0, minute=0, second=0, microsecond=0)
    duracion = max(1, int(duracion))
    is_available = bool(cancha["activo"]) and bool(cancha.get("sede_activo", 1))

    try:
        existing = fetch_all(
            "SELECT fecha_reserva, duracion FROM reservas WHERE cancha_id = %s "
            "AND estado <> 'cancelada' AND fecha_reserva >= %s AND fecha_reserva < %s",
            (cancha_id, target, target + timedelta(days=1)),
        )
    except DatabaseError as exc:
        raise _db_error(exc) from None

    bloques: list[dict[str, Any]] = []
    available: list[dict[str, Any]] = []
    now = now_bogota().replace(tzinfo=None)
    for hour in range(OPENING_HOUR, CLOSING_HOUR):
        start = target.replace(hour=hour)
        end = start + timedelta(hours=duracion)
        display_end = start + timedelta(hours=1)
        if not is_available:
            estado, motivo = "mantenimiento", "Mantenimiento"
        elif start <= now:
            estado, motivo = "pasado", "Pasado"
        elif _has_overlap(start, end, existing):
            estado, motivo = "reservado", "Ocupado"
        else:
            estado, motivo = "disponible", None
        bloque = {
            "hora_inicio": start.strftime("%H:%M"),
            "hora_fin": display_end.strftime("%H:%M"),
            "estado": estado,
            "motivo_bloqueo": motivo,
        }
        bloques.append(bloque)
        if estado == "disponible":
            available.append(bloque)

    return {
        "cancha": cancha,
        "fecha": target.strftime("%Y-%m-%d"),
        "es_hoy": target.date() == now.date(),
        "hora_actual": now.strftime("%H:%M"),
        "bloques": bloques,
        "available_slots": available,
    }


def _has_overlap(start: datetime, end: datetime, existing: list[dict[str, Any]]) -> bool:
    for booking in existing:
        existing_start = _as_datetime(booking["fecha_reserva"])
        if not existing_start:
            continue
        existing_end = existing_start + timedelta(hours=max(1, int(booking["duracion"])))
        if start < existing_end and end > existing_start:
            return True
    return False


def get_calendar_events(cancha_id: int | None = None) -> list[dict[str, Any]]:
    sql = "SELECT id, cancha_id, fecha_reserva, duracion FROM reservas WHERE estado <> 'cancelada'"
    params: tuple = ()
    if cancha_id:
        sql += " AND cancha_id = %s"
        params = (cancha_id,)
    try:
        rows = fetch_all(sql, params)
    except DatabaseError as exc:
        raise _db_error(exc) from None
    events = []
    for row in rows:
        start = _as_datetime(row["fecha_reserva"])
        if not start:
            continue
        events.append({
            "title": f"{start.strftime('%H:%M')} Ocupado",
            "start": start.strftime("%Y-%m-%dT%H:%M:%S"),
            "end": (start + timedelta(hours=max(1, int(row["duracion"])))).strftime("%Y-%m-%dT%H:%M:%S"),
            "color": "#c62828",
        })
    return events


def _reserva_select() -> str:
    return (
        "SELECT r.*, ca.nombre AS cancha_nombre, ca.precio AS cancha_precio, "
        "c.nombre AS sede, m.nombre AS ciudad, "
        "p.id AS pago_id, p.monto AS pago_monto, p.metodo_pago AS pago_metodo, "
        "p.estado AS pago_estado, p.referencia_pago, p.codigo_transaccion, p.fecha_pago, "
        "f.id AS factura_id, f.estado_pago AS factura_estado_pago, f.estadodepago AS factura_estadodepago, "
        "f.metodo_pago AS factura_metodo_pago "
        "FROM reservas r "
        "LEFT JOIN canchas ca ON ca.id = r.cancha_id "
        "LEFT JOIN centro_deportivos c ON c.id = ca.centro_deportivo_id "
        "LEFT JOIN municipios m ON m.id = c.municipio_id "
        "LEFT JOIN pagos p ON p.reserva_id = r.id "
        "LEFT JOIN facturas f ON f.reserva_id = r.id"
    )


def get_reservas(
    user: dict[str, Any] | None = None,
    fecha: str | None = None,
    cancha_id: int | None = None,
    estado: str | None = None,
) -> list[dict[str, Any]]:
    sql = _reserva_select() + " WHERE 1=1"
    params: list[Any] = []
    if user and user["role"] != "Administrador":
        sql += " AND (r.user_id = %s OR r.email_cliente = %s)"
        params.extend([user["id"], user["email"]])
    if fecha:
        sql += " AND DATE(r.fecha_reserva) = %s"
        params.append(fecha)
    if cancha_id:
        sql += " AND r.cancha_id = %s"
        params.append(cancha_id)
    if estado:
        sql += " AND r.estado = %s"
        params.append(estado)
    sql += " ORDER BY r.fecha_reserva DESC, r.id DESC"
    try:
        return fetch_all(sql, tuple(params))
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_reserva(reserva_id: int) -> dict[str, Any] | None:
    try:
        return fetch_one(_reserva_select() + " WHERE r.id = %s", (reserva_id,))
    except DatabaseError as exc:
        raise _db_error(exc) from None


def _can_access_reserva(reserva: dict[str, Any], user: dict[str, Any]) -> bool:
    if user["role"] == "Administrador":
        return True
    return reserva.get("user_id") == user["id"] or reserva.get("email_cliente") == user["email"]


def create_reserva(data: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    duracion = int(data.get("duracion") or 1)
    if duracion < 1 or duracion > 6:
        raise ServiceError("La duración debe estar entre 1 y 6 horas.")

    raw = (
        f"{data['fecha']} {data['hora_inicio']}:00"
        if data.get("fecha") and data.get("hora_inicio")
        else str(data.get("fecha_reserva") or "")
    )
    try:
        start = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise ServiceError("Debes seleccionar una fecha y hora válida.") from None

    if start.minute != 0 or start.second != 0:
        raise ServiceError("Solo se permiten reservas en horas exactas en punto (HH:00).")
    if start <= now_bogota().replace(tzinfo=None):
        raise ServiceError("No puedes agendar una reserva en una fecha u hora que ya pasó.")
    end = start + timedelta(hours=duracion)
    if (
        start.hour < OPENING_HOUR
        or end.hour > CLOSING_HOUR
        or (end.hour == CLOSING_HOUR and end.minute > 0)
        or end.date() != start.date()
    ):
        raise ServiceError("El rango horario solicitado excede el horario de atención (06:00 a 22:00).")

    cancha_id = int(data["cancha_id"])
    metodo = normalize_payment_method(data.get("metodo_pago") or "Efectivo")
    is_digital = metodo in DIGITAL_PAYMENT_METHODS
    referencia = (data.get("referencia_pago") or "").strip() or None

    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT ca.*, c.activo AS sede_activo FROM canchas ca "
                    "LEFT JOIN centro_deportivos c ON c.id = ca.centro_deportivo_id "
                    "WHERE ca.id = %s FOR UPDATE",
                    (cancha_id,),
                )
                cancha = cur.fetchone()
                if not cancha:
                    raise ServiceError("La cancha seleccionada no existe.")
                if not cancha["activo"] or not cancha.get("sede_activo", 1):
                    raise ServiceError("La cancha o su sede se encuentra desactivada o en mantenimiento.")

                next_day = (start + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
                cur.execute(
                    "SELECT fecha_reserva, duracion FROM reservas WHERE cancha_id = %s "
                    "AND estado <> 'cancelada' AND fecha_reserva >= %s AND fecha_reserva < %s FOR UPDATE",
                    (cancha_id, start.strftime("%Y-%m-%d 00:00:00"), next_day),
                )
                existing = list(cur.fetchall())
                if _has_overlap(start, end, existing):
                    raise ServiceError(
                        f"El bloque {start.strftime('%H:%M')} - {end.strftime('%H:%M')} "
                        f"ya está ocupado para {cancha['nombre']}."
                    )

                total = float(cancha["precio"]) * duracion
                codigo = f"ONC-{start.strftime('%Y%m%d')}-{_random_code(5)}"
                txn = f"TXN-{start.strftime('%Y%m%d')}-{_random_code(6)}" if is_digital else None
                estado_pago = "Pagado" if is_digital else "Pendiente"

                cur.execute(
                    "INSERT INTO reservas (cancha_id, user_id, nombre_cliente, telefono_cliente, "
                    "email_cliente, fecha_reserva, duracion, total_precio, estado, "
                    "codigo_comprobante, created_at, updated_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'confirmada', %s, NOW(), NOW())",
                    (
                        cancha_id, user["id"], data["nombre_cliente"].strip(),
                        data["telefono_cliente"].strip(), data["email_cliente"].strip().lower(),
                        start, duracion, total, codigo,
                    ),
                )
                reserva_id = int(cur.lastrowid)

                cur.execute(
                    "INSERT INTO pagos (reserva_id, user_id, monto, metodo_pago, estado, "
                    "referencia_pago, codigo_transaccion, fecha_pago, created_at, updated_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())",
                    (
                        reserva_id, user["id"], total, metodo, estado_pago,
                        referencia, txn, now_bogota().replace(tzinfo=None) if is_digital else None,
                    ),
                )
                cur.execute(
                    "INSERT INTO facturas (reserva_id, precio, estadodepago, estado_pago, "
                    "`metodo de pago`, metodo_pago, created_at, updated_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())",
                    (reserva_id, str(total), estado_pago.lower(), estado_pago.lower(), metodo.lower(), metodo.lower()),
                )
    except DatabaseError as exc:
        raise _db_error(exc) from None

    message = (
        f"Pago simulado aprobado ({txn}) y reserva confirmada."
        if is_digital else "Reserva confirmada con pago pendiente en sede."
    )
    return {
        "reserva_id": reserva_id,
        "codigo_comprobante": codigo,
        "message": f"{message} Comprobante: {codigo}",
    }


def cancel_reserva(reserva_id: int, motivo: str, user: dict[str, Any]) -> None:
    motivo = (motivo or "").strip()
    if len(motivo) < 5:
        raise ServiceError("El motivo de cancelación debe tener al menos 5 caracteres.")
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM reservas WHERE id = %s", (reserva_id,))
                row = cur.fetchone()
                if not row:
                    raise ServiceError("Reserva no encontrada.")
                if not _can_access_reserva(row, user):
                    raise ServiceError("No puedes cancelar una reserva que no te pertenece.")
                if row["estado"] == "cancelada":
                    raise ServiceError("Esta reserva ya se encontraba cancelada.")
                cur.execute(
                    "UPDATE reservas SET estado = 'cancelada', motivo_cancelacion = %s, "
                    "updated_at = NOW() WHERE id = %s",
                    (motivo[:255], reserva_id),
                )
    except DatabaseError as exc:
        raise _db_error(exc) from None


def simular_pago(reserva_id: int, metodo_pago: str, referencia: str, user: dict[str, Any]) -> str:
    referencia = (referencia or "").strip()
    if len(referencia) < 4:
        raise ServiceError("Ingresa el número celular o referencia de pago (mínimo 4 caracteres).")
    metodo = normalize_payment_method(metodo_pago)
    if metodo not in DIGITAL_PAYMENT_METHODS:
        metodo = "Nequi"
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM reservas WHERE id = %s", (reserva_id,))
                reserva = cur.fetchone()
                if not reserva:
                    raise ServiceError("Reserva no encontrada.")
                if not _can_access_reserva(reserva, user):
                    raise ServiceError("No tienes permisos para pagar esta reserva.")
                if reserva["estado"] == "cancelada":
                    raise ServiceError("No es posible pagar una reserva cancelada.")
                cur.execute("SELECT * FROM pagos WHERE reserva_id = %s LIMIT 1", (reserva_id,))
                pago = cur.fetchone()
                if pago and pago["estado"] == "Pagado":
                    raise ServiceError("Esta reserva ya figura como pagada.")
                txn = f"TXN-{now_bogota().strftime('%Y%m%d')}-{_random_code(6)}"
                if pago:
                    cur.execute(
                        "UPDATE pagos SET user_id = %s, monto = %s, metodo_pago = %s, estado = 'Pagado', "
                        "referencia_pago = %s, codigo_transaccion = %s, fecha_pago = %s, updated_at = NOW() "
                        "WHERE id = %s",
                        (
                            reserva["user_id"] or user["id"], reserva["total_precio"], metodo,
                            referencia, txn, now_bogota().replace(tzinfo=None), pago["id"],
                        ),
                    )
                else:
                    cur.execute(
                        "INSERT INTO pagos (reserva_id, user_id, monto, metodo_pago, estado, "
                        "referencia_pago, codigo_transaccion, fecha_pago, created_at, updated_at) "
                        "VALUES (%s, %s, %s, %s, 'Pagado', %s, %s, %s, NOW(), NOW())",
                        (
                            reserva_id, reserva["user_id"] or user["id"], reserva["total_precio"],
                            metodo, referencia, txn, now_bogota().replace(tzinfo=None),
                        ),
                    )
                cur.execute(
                    "UPDATE facturas SET precio = %s, estadodepago = 'pagado', estado_pago = 'pagado', "
                    "`metodo de pago` = %s, metodo_pago = %s, updated_at = NOW() WHERE reserva_id = %s",
                    (str(reserva["total_precio"]), metodo.lower(), metodo.lower(), reserva_id),
                )
                return txn
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_pagos(estado: str | None = None) -> list[dict[str, Any]]:
    sql = (
        "SELECT p.*, r.codigo_comprobante, r.nombre_cliente, r.fecha_reserva, "
        "ca.nombre AS cancha_nombre, c.nombre AS sede, u.name AS usuario_nombre "
        "FROM pagos p LEFT JOIN reservas r ON r.id = p.reserva_id "
        "LEFT JOIN canchas ca ON ca.id = r.cancha_id "
        "LEFT JOIN centro_deportivos c ON c.id = ca.centro_deportivo_id "
        "LEFT JOIN users u ON u.id = p.user_id WHERE 1=1"
    )
    params: tuple = ()
    if estado:
        sql += " AND p.estado = %s"
        params = (estado,)
    sql += " ORDER BY p.id DESC"
    try:
        return fetch_all(sql, params)
    except DatabaseError as exc:
        raise _db_error(exc) from None


def update_pago(pago_id: int, estado: str) -> None:
    normalized = estado.strip().capitalize()
    if normalized not in PAYMENT_STATES:
        raise ServiceError("Estado de pago inválido.")
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM pagos WHERE id = %s", (pago_id,))
                pago = cur.fetchone()
                if not pago:
                    raise ServiceError("Pago no encontrado.")
                fecha_pago = pago["fecha_pago"] or (now_bogota().replace(tzinfo=None) if normalized == "Pagado" else None)
                txn = pago["codigo_transaccion"]
                if normalized == "Pagado" and not txn:
                    txn = f"TXN-{now_bogota().strftime('%Y%m%d')}-{_random_code(6)}"
                cur.execute(
                    "UPDATE pagos SET estado = %s, fecha_pago = %s, codigo_transaccion = %s, "
                    "updated_at = NOW() WHERE id = %s",
                    (normalized, fecha_pago, txn, pago_id),
                )
                if pago["reserva_id"]:
                    cur.execute(
                        "UPDATE facturas SET estado_pago = %s, estadodepago = %s, updated_at = NOW() "
                        "WHERE reserva_id = %s",
                        (normalized.lower(), normalized.lower(), pago["reserva_id"]),
                    )
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_usuarios() -> list[dict[str, Any]]:
    try:
        rows = fetch_all(
            "SELECT u.*, tp.tipo_persona, m.nombre AS municipio, d.nombre AS departamento "
            "FROM users u LEFT JOIN tipo_personas tp ON tp.id = u.tipo_persona_id "
            "LEFT JOIN municipios m ON m.id = u.municipio_id "
            "LEFT JOIN departamentos d ON d.id = m.departamento_id ORDER BY u.name"
        )
        return [{**format_user(r), "municipio": r.get("municipio"), "departamento": r.get("departamento")} for r in rows]
    except DatabaseError as exc:
        raise _db_error(exc) from None


def _role_id(cur: Any, role: str) -> int:
    cur.execute("SELECT id FROM tipo_personas WHERE tipo_persona = %s LIMIT 1", (role,))
    row = cur.fetchone()
    if row:
        return int(row["id"])
    cur.execute("INSERT INTO tipo_personas (tipo_persona) VALUES (%s)", (role,))
    return int(cur.lastrowid)


def update_usuario_rol(target_id: int, role: str, actor: dict[str, Any]) -> None:
    if role not in ("Usuario", "Administrador"):
        raise ServiceError("Rol inválido.")
    if target_id == actor["id"] and role != "Administrador":
        raise ServiceError("No puedes quitarte el rol de Administrador a ti mismo.")
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE id = %s", (target_id,))
                if not cur.fetchone():
                    raise ServiceError("Usuario no encontrado.")
                cur.execute("UPDATE users SET tipo_persona_id = %s, updated_at = NOW() WHERE id = %s", (_role_id(cur, role), target_id))
    except DatabaseError as exc:
        raise _db_error(exc) from None


def toggle_usuario_estado(target_id: int, actor: dict[str, Any]) -> None:
    if target_id == actor["id"]:
        raise ServiceError("No puedes desactivar tu propia cuenta.")
    try:
        with transaction() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT activo FROM users WHERE id = %s", (target_id,))
                row = cur.fetchone()
                if not row:
                    raise ServiceError("Usuario no encontrado.")
                cur.execute(
                    "UPDATE users SET activo = %s, updated_at = NOW() WHERE id = %s",
                    (0 if row["activo"] else 1, target_id),
                )
    except DatabaseError as exc:
        raise _db_error(exc) from None


def get_stats() -> dict[str, Any]:
    now = now_bogota()
    current_month = now.strftime("%Y-%m")
    six_months: dict[str, dict[str, Any]] = {}
    for i in range(5, -1, -1):
        year, month = _shift_month(now.year, now.month, -i)
        key = f"{year:04d}-{month:02d}"
        six_months[key] = {
            "key": key,
            "label": MONTH_NAMES_SHORT[month],
            "full_label": f"{MONTH_NAMES_FULL[month]} {year}",
            "total": 0.0,
            "cantidad_pagos": 0,
        }

    try:
        paid_pagos = fetch_all("SELECT monto, fecha_pago, created_at FROM pagos WHERE estado = 'Pagado'")
        reservas = fetch_all(
            "SELECT r.id, r.cancha_id, r.fecha_reserva, r.total_precio, r.estado, "
            "ca.nombre AS cancha_nombre, c.nombre AS sede FROM reservas r "
            "LEFT JOIN canchas ca ON ca.id = r.cancha_id "
            "LEFT JOIN centro_deportivos c ON c.id = ca.centro_deportivo_id"
        )
        kpis_rows = fetch_all(
            "SELECT "
            "(SELECT COUNT(*) FROM pagos WHERE estado = 'Pendiente') AS pagos_pendientes, "
            "(SELECT COUNT(*) FROM centro_deportivos WHERE activo = 1) AS sedes_activas, "
            "(SELECT COUNT(*) FROM centro_deportivos) AS sedes_total, "
            "(SELECT COUNT(*) FROM canchas WHERE activo = 1) AS canchas_activas, "
            "(SELECT COUNT(*) FROM canchas) AS canchas_total, "
            "(SELECT COUNT(*) FROM users) AS usuarios_total"
        )
    except DatabaseError as exc:
        raise _db_error(exc) from None

    ingresos_total = 0.0
    ingresos_mes = 0.0
    for pago in paid_pagos:
        monto = float(pago["monto"] or 0)
        ingresos_total += monto
        fecha = _as_datetime(pago["fecha_pago"] or pago["created_at"])
        if not fecha:
            continue
        key = fecha.strftime("%Y-%m")
        if key == current_month:
            ingresos_mes += monto
        if key in six_months:
            six_months[key]["total"] += monto
            six_months[key]["cantidad_pagos"] += 1

    desglose = {"confirmadas": 0, "pendientes": 0, "canceladas": 0, "finalizadas": 0}
    reservas_hoy = 0
    reservas_mes = 0
    demanda = [{"day_iso": i + 1, "key": k, "label": short, "full_label": full, "reservas_count": 0}
               for i, (k, short, full) in enumerate(WEEKDAYS)]
    canchas_count: dict[int, dict[str, Any]] = {}

    for r in reservas:
        estado = str(r["estado"] or "").lower()
        fecha = _as_datetime(r["fecha_reserva"])
        if fecha:
            if fecha.date() == now.date() and estado != "cancelada":
                reservas_hoy += 1
            if fecha.strftime("%Y-%m") == current_month:
                reservas_mes += 1
                if estado in desglose:
                    desglose[estado] += 1
            if estado != "cancelada":
                demanda[fecha.weekday()]["reservas_count"] += 1
        if estado == "cancelada" or not r["cancha_id"]:
            continue
        cid = int(r["cancha_id"])
        if cid not in canchas_count:
            canchas_count[cid] = {
                "cancha_id": cid,
                "nombre": r["cancha_nombre"] or f"Cancha #{cid}",
                "sede": r["sede"] or "Sin sede",
                "reservas_count": 0,
                "ingresos": 0.0,
            }
        canchas_count[cid]["reservas_count"] += 1
        canchas_count[cid]["ingresos"] += float(r["total_precio"] or 0)

    top = sorted(canchas_count.values(), key=lambda item: (-item["reservas_count"], -item["ingresos"]))[:8]
    for item in top:
        item["ingresos"] = round(item["ingresos"], 2)

    counts = kpis_rows[0] if kpis_rows else {}
    return {
        "kpis": {
            "ingresos_mes_actual": round(ingresos_mes, 2),
            "ingresos_total_acumulado": round(ingresos_total, 2),
            "pagos_pendientes": int(counts.get("pagos_pendientes") or 0),
            "reservas_hoy": reservas_hoy,
            "reservas_mes_actual": reservas_mes,
            "reservas_mes_desglose": desglose,
            "sedes_activas": int(counts.get("sedes_activas") or 0),
            "sedes_total": int(counts.get("sedes_total") or 0),
            "canchas_activas": int(counts.get("canchas_activas") or 0),
            "canchas_total": int(counts.get("canchas_total") or 0),
            "usuarios_total": int(counts.get("usuarios_total") or 0),
        },
        "ingresos_por_mes": [dict(v, total=round(v["total"], 2)) for v in six_months.values()],
        "canchas_mas_solicitadas": top,
        "demanda_por_dia": demanda,
        "generado_en": now.isoformat(),
    }


def get_recent_reservas(limit: int = 8) -> list[dict[str, Any]]:
    try:
        return fetch_all(_reserva_select() + " ORDER BY r.id DESC LIMIT %s", (limit,))
    except DatabaseError as exc:
        raise _db_error(exc) from None
