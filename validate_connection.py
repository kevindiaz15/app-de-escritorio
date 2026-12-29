from __future__ import annotations

import json
import sys
import urllib.request
from datetime import timedelta

import bcrypt

from src import services
from src.config import BASE_DIR, now_bogota
from src.db import DatabaseError, connection, fetch_all, fetch_one, test_connection

WEB_API_HEALTH = "https://onclick-0ffw.onrender.com/api/health"


def main() -> int:
    failures: list[str] = []
    info = test_connection()
    print(f"[OK] Conexión: {info['database_name']} en {info['version']} ({info['current_user']})")
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SHOW STATUS LIKE 'Ssl_cipher'")
            ssl_row = cur.fetchone()
    cipher = ssl_row["Value"] if ssl_row else ""
    if not cipher:
        failures.append("La conexión no está cifrada con SSL")
    else:
        print(f"[OK] SSL activo (cipher: {cipher})")

    for table in ("tipo_personas", "departamentos", "municipios", "users", "centro_deportivos",
                  "canchas", "horario_centro_deportivos", "reservas", "pagos", "facturas", "verification_codes"):
        row = fetch_one(f"SELECT COUNT(*) AS total FROM {table}")
        print(f"[OK] Lectura {table}: {row['total']} registros")

    stats = services.get_stats()
    print(f"[OK] Estadísticas: ingresos mes ${stats['kpis']['ingresos_mes_actual']:,.0f}, "
          f"reservas mes {stats['kpis']['reservas_mes_actual']}, "
          f"sedes {stats['kpis']['sedes_activas']}, canchas {stats['kpis']['canchas_activas']}")
    canchas = services.get_canchas(activas_only=True)
    if not canchas:
        failures.append("No hay canchas activas para probar disponibilidad")
    else:
        slots = services.get_daily_slots(canchas[0]["id"], now_bogota().strftime("%Y-%m-%d"))
        print(f"[OK] Disponibilidad de '{canchas[0]['nombre']}': {len(slots['bloques'])} bloques, "
              f"{len(slots['available_slots'])} disponibles")
    reservas = services.get_reservas()
    print(f"[OK] Reservas visibles desde la app: {len(reservas)}")
    pagos = services.get_pagos()
    print(f"[OK] Pagos visibles desde la app: {len(pagos)}")

    user_row = fetch_one("SELECT id, password, activo FROM users WHERE activo = 1 LIMIT 1")
    if not user_row:
        failures.append("No hay usuarios activos para verificar bcrypt")
    else:
        if bcrypt.checkpw(b"credencial_incorrecta", user_row["password"].encode("utf-8")):
            failures.append("bcrypt aceptó una contraseña incorrecta")
        else:
            print("[OK] Verificación bcrypt: rechaza credenciales incorrectas")

    try:
        with connection() as conn:
            conn.begin()
            with conn.cursor() as cur:
                cur.execute("SELECT id, precio FROM canchas WHERE activo = 1 LIMIT 1")
                cancha = cur.fetchone()
                cur.execute("SELECT id, email FROM users WHERE activo = 1 LIMIT 1")
                user = cur.fetchone()
                cur.execute("SELECT COUNT(*) AS total FROM reservas")
                before = cur.fetchone()["total"]

                tomorrow = (now_bogota() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
                code = "ONC-ROLLBACK-TEST"
                total = float(cancha["precio"])
                cur.execute(
                    "INSERT INTO reservas (cancha_id, user_id, nombre_cliente, telefono_cliente, "
                    "email_cliente, fecha_reserva, duracion, total_precio, estado, codigo_comprobante, "
                    "created_at, updated_at) VALUES (%s, %s, 'Prueba Rollback', '3000000000', %s, "
                    "%s, 1, %s, 'confirmada', %s, NOW(), NOW())",
                    (cancha["id"], user["id"], user["email"], tomorrow, total, code),
                )
                rid = int(cur.lastrowid)
                cur.execute(
                    "INSERT INTO pagos (reserva_id, user_id, monto, metodo_pago, estado, "
                    "created_at, updated_at) VALUES (%s, %s, %s, 'Nequi', 'Pagado', NOW(), NOW())",
                    (rid, user["id"], total),
                )
                pid = int(cur.lastrowid)
                cur.execute(
                    "INSERT INTO facturas (reserva_id, precio, estadodepago, estado_pago, "
                    "`metodo de pago`, metodo_pago, created_at, updated_at) "
                    "VALUES (%s, %s, 'pagado', 'pagado', 'nequi', 'nequi', NOW(), NOW())",
                    (rid, str(total)),
                )
                fid = int(cur.lastrowid)
                cur.execute("SELECT COUNT(*) AS total FROM reservas WHERE id = %s", (rid,))
                if cur.fetchone()["total"] != 1:
                    failures.append("No se pudo verificar el registro insertado")

                cur.execute("UPDATE reservas SET estado = 'cancelada', motivo_cancelacion = 'Prueba' WHERE id = %s", (rid,))
                cur.execute("UPDATE pagos SET estado = 'Reembolsado' WHERE id = %s", (pid,))
                cur.execute("SELECT estado FROM reservas WHERE id = %s", (rid,))
                cur.execute("SELECT estado FROM pagos WHERE id = %s", (pid,))
                if cur.fetchone()["estado"] != "Reembolsado":
                    failures.append("No se pudo verificar la actualización")

                cur.execute("DELETE FROM facturas WHERE id = %s", (fid,))
                cur.execute("DELETE FROM pagos WHERE id = %s", (pid,))
                cur.execute("DELETE FROM reservas WHERE id = %s", (rid,))
                cur.execute("SELECT COUNT(*) AS total FROM reservas")
                if cur.fetchone()["total"] != before:
                    failures.append("No se pudo verificar la eliminación")
            conn.rollback()
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) AS total FROM reservas")
            after = cur.fetchone()["total"]
            cur.execute("SELECT COUNT(*) AS total FROM reservas WHERE codigo_comprobante = %s", (code,))
            test_rows = cur.fetchone()["total"]
        if after != before or test_rows != 0:
            failures.append("El ROLLBACK no dejó la base de datos intacta")
        else:
            print("[OK] INSERT / UPDATE / DELETE validados dentro de transacción ROLLBACK (BD intacta)")
    except DatabaseError as exc:
        failures.append(f"Falló la validación de escritura: {exc}")

    try:
        with urllib.request.urlopen(WEB_API_HEALTH, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        print(f"[OK] API Web en producción responde: {payload.get('status')} ({payload.get('app')})")
    except Exception as exc:
        print(f"[AVISO] No se pudo consultar el health check de la API Web: {exc}")

    print("\n" + ("VALIDACIÓN COMPLETA: todos los controles pasaron." if not failures
                  else "VALIDACIÓN CON FALLOS: " + "; ".join(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
