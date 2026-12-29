from __future__ import annotations

from datetime import timedelta
from typing import Any

import customtkinter as ctk

from . import auth, services, theme as T
from .config import now_bogota
from .ui_utils import (DataTable, Modal, badge, card, danger_button, form_entry, form_label,
                       form_optionmenu, muted_label, outline_button, primary_button,
                       show_error, show_info, title_label, ask_confirm)


class InicioView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        hero = ctk.CTkFrame(self, fg_color=T.BRAND, corner_radius=16)
        hero.pack(fill="x", pady=(0, 18))
        ctk.CTkLabel(hero, text="ONCLICK", font=T.font(34, True), text_color="#ffffff", anchor="w").pack(anchor="w", padx=32, pady=(28, 2))
        ctk.CTkLabel(hero, text='"Sintéticas a un click" · Fácil y seguro',
                     font=T.font(16), text_color=T.GOLD, anchor="w").pack(anchor="w", padx=32)
        ctk.CTkLabel(hero, text="Reserva canchas sintéticas en tiempo real, sincronizadas con la Web y la App móvil.",
                     font=T.font(13), text_color="#e4eee9", anchor="w").pack(anchor="w", padx=32, pady=(8, 22))
        buttons = ctk.CTkFrame(hero, fg_color="transparent")
        buttons.pack(anchor="w", padx=32, pady=(0, 28))
        primary_button(buttons, "Agendar ahora", lambda: self.app.navigate("reservar"), 160, 40).pack(side="left", padx=(0, 10))
        outline_button(buttons, "Explorar sedes", lambda: self.app.navigate("sedes"), 160, 40,
                       fg_color=T.BRAND, text_color="#ffffff", border_color="#ffffff").pack(side="left")

        self.kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_row.pack(fill="x", pady=(0, 18))
        self.kpi_cards = []
        for label in ("Sedes Activas", "Canchas Activas", "Mis Reservas", "Pagos Confirmados"):
            c = card(self.kpi_row)
            c.pack(side="left", fill="both", expand=True, padx=6)
            muted_label(c, label).pack(anchor="w", padx=18, pady=(14, 2))
            val = ctk.CTkLabel(c, text="0", font=T.font(26, True), text_color=T.BRAND, anchor="w")
            val.pack(anchor="w", padx=18, pady=(0, 14))
            self.kpi_cards.append(val)

        info = card(self)
        info.pack(fill="both", expand=True)
        title_label(info, "Por qué elegirnos", 17).pack(anchor="w", padx=22, pady=(18, 6))
        muted_label(info, "Nuestra aplicación está diseñada para ser intuitiva y fácil de usar para jugadores y administradores.", 13).pack(anchor="w", padx=22)
        features = ctk.CTkFrame(info, fg_color="transparent")
        features.pack(fill="x", padx=22, pady=20)
        for head, desc in [
            ("Fácil de pagar", "Seguro, fácil y rápido (Efectivo, Nequi, Daviplata, PSE y Tarjeta)."),
            ("Disponibilidad 24/7", "Consulta horarios exactos de 06:00 a 22:00 al instante."),
            ("Sin reservas duplicadas", "Conexión directa en tiempo real con la base de datos oficial."),
        ]:
            f = ctk.CTkFrame(features, fg_color=T.BG, corner_radius=12)
            f.pack(side="left", fill="both", expand=True, padx=6)
            ctk.CTkLabel(f, text=head, font=T.font(14, True), text_color=T.BRAND, anchor="w").pack(anchor="w", padx=14, pady=(14, 4))
            ctk.CTkLabel(f, text=desc, font=T.font(12), text_color=T.MUTED, anchor="w",
                         wraplength=250, justify="left").pack(anchor="w", padx=14, pady=(0, 14))

    def refresh(self) -> None:
        stats = services.get_stats()
        mis = services.get_reservas(self.app.user)
        values = [
            stats["kpis"]["sedes_activas"],
            stats["kpis"]["canchas_activas"],
            len(mis),
            sum(1 for r in mis if str(r.get("pago_estado") or "").lower() == "pagado"),
        ]
        for label, value in zip(self.kpi_cards, values):
            label.configure(text=str(value))


class SedesView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        top = card(self)
        top.pack(fill="x", pady=(0, 12))
        title_label(top, "Sedes Deportivas Activas", 18).pack(side="left", padx=18, pady=14)
        self.city = form_optionmenu(top, ["Todas"], width=200)
        self.city.pack(side="right", padx=18, pady=14)
        self.city.configure(command=lambda _v: self.refresh())
        self.table = DataTable(self, [
            ("Sede", 190), ("Ciudad", 130), ("Dirección", 240), ("Teléfono", 120),
            ("Canchas", 80), ("Parqueadero", 100), ("", 110),
        ])
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        cities = ["Todas"] + services.get_available_cities()
        current = self.city.get() if self.city.get() in cities else "Todas"
        self.city.configure(values=cities)
        self.city.set(current)
        centros = services.get_centros(activos_only=True, ciudad=None if current == "Todas" else current)
        self.table.set_rows([
            (c["nombre"], c["ciudad"] or "N/A", c["direccion"], c["telefono"] or "N/A",
             c["numero_canchas"], str(c["parqueadero"] or "N/A"), "")
            for c in centros
        ])
        for idx, c in enumerate(centros):
            actions = self.table.winfo_children()[1 + idx]
            ctk.CTkButton(actions, text="Ver canchas", width=94, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND_SOFT, hover_color=T.GOLD_SOFT,
                          text_color=T.BRAND,
                          command=lambda cid=c["id"]: self.app.select_centro(cid)).pack(side="left", padx=3)


class CanchasView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        self.pending_centro_id: int | None = None
        top = card(self)
        top.pack(fill="x", pady=(0, 12))
        title_label(top, "Canchas Disponibles", 18).pack(side="left", padx=18, pady=14)
        self.centro = form_optionmenu(top, ["Todas las sedes"], width=280)
        self.centro.pack(side="right", padx=18, pady=14)
        self.centro.configure(command=lambda _v: self.refresh())
        self.table = DataTable(self, [
            ("Cancha", 190), ("Sede", 190), ("Ciudad", 120), ("Precio / hora", 120), ("Descripción", 260), ("", 100),
        ])
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        centros = services.get_centros(activos_only=True)
        options = ["Todas las sedes"] + [c["nombre"] for c in centros]
        selected = self.centro.get() if self.centro.get() in options else "Todas las sedes"
        if self.pending_centro_id:
            selected = next((c["nombre"] for c in centros if c["id"] == self.pending_centro_id), selected)
            self.pending_centro_id = None
        self.centro.configure(values=options)
        self.centro.set(selected)
        centro_id = next((c["id"] for c in centros if c["nombre"] == selected), None)
        canchas = services.get_canchas(centro_id=centro_id, activas_only=True)
        self.table.set_rows([
            (c["nombre"], c["sede"] or "N/A", c["ciudad"] or "N/A",
             f"$ {int(c['precio']):,}".replace(",", "."), c["descripcion"] or "", "")
            for c in canchas
        ])
        for idx, c in enumerate(canchas):
            actions = self.table.winfo_children()[1 + idx]
            ctk.CTkButton(actions, text="Reservar", width=82, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND, hover_color=T.BRAND_HOVER,
                          text_color="#ffffff",
                          command=lambda cid=c["id"]: self.app.select_cancha(cid)).pack(side="left", padx=3)


class ReservarView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        self.canchas: list[dict[str, Any]] = []
        self.slots: list[dict[str, Any]] = []
        self.hora_inicio = ""

        left = card(self)
        left.pack(side="left", fill="y", padx=(0, 12))
        ctk.CTkLabel(left, text="Datos de la Reserva", font=T.font(17, True), text_color=T.BRAND,
                     anchor="w").pack(anchor="w", padx=18, pady=(16, 12))
        form_label(left, "Cancha *").pack(anchor="w", padx=18, pady=(0, 4))
        self.cancha = ctk.CTkComboBox(left, values=["Cargando..."], width=360, height=38,
                                      font=T.font(13), fg_color=T.WHITE, border_color=T.BORDER,
                                      button_color=T.BRAND, button_hover_color=T.BRAND_HOVER,
                                      dropdown_fg_color=T.WHITE, dropdown_text_color=T.TEXT,
                                      text_color=T.TEXT, command=lambda _v: self.consultar_disponibilidad())
        self.cancha.pack(padx=18, pady=(0, 12))

        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", padx=18)
        form_label(row, "Fecha (YYYY-MM-DD)").pack(anchor="w", pady=(0, 4))
        self.fecha = form_entry(row, now_bogota().strftime("%Y-%m-%d"), width=175)
        self.fecha.insert(0, now_bogota().strftime("%Y-%m-%d"))
        self.fecha.pack(side="left", padx=(0, 10))
        form_label(row, "Duración (horas)").pack(anchor="w", pady=(0, 4))
        self.duracion = form_optionmenu(row, ["1", "2", "3", "4", "5", "6"], width=110)
        self.duracion.pack(side="left")
        primary_button(row, "Consultar", self.consultar_disponibilidad, 120, 38).pack(side="left", padx=(10, 0), pady=(18, 0))

        form_label(left, "Horario seleccionado").pack(anchor="w", padx=18, pady=(14, 4))
        self.slot_info = ctk.CTkLabel(left, text="Selecciona un bloque disponible", font=T.font(12, True),
                                      text_color=T.MUTED, anchor="w")
        self.slot_info.pack(anchor="w", padx=18, pady=(0, 12))

        form_label(left, "Nombre del cliente *").pack(anchor="w", padx=18, pady=(0, 4))
        self.pending_cancha_id: int | None = None
        self.nombre = form_entry(left, "Nombre completo", width=360)
        self.nombre.pack(padx=18, pady=(0, 10))
        form_label(left, "Teléfono *").pack(anchor="w", padx=18, pady=(0, 4))
        self.telefono = form_entry(left, "3000000000", width=360)
        self.telefono.pack(padx=18, pady=(0, 10))
        form_label(left, "Correo electrónico *").pack(anchor="w", padx=18, pady=(0, 4))
        self.email = form_entry(left, "correo@ejemplo.com", width=360)
        self.email.pack(padx=18, pady=(0, 10))
        form_label(left, "Método de pago").pack(anchor="w", padx=18, pady=(0, 4))
        self.metodo = form_optionmenu(left, ["Efectivo", "Nequi", "Daviplata", "PSE", "Tarjeta"], width=360)
        self.metodo.pack(padx=18, pady=(0, 10))
        form_label(left, "Referencia de pago (digital)").pack(anchor="w", padx=18, pady=(0, 4))
        self.referencia = form_entry(left, "Número celular o referencia", width=360)
        self.referencia.pack(padx=18, pady=(0, 10))
        self.total = ctk.CTkLabel(left, text="Total: $ 0", font=T.font(16, True), text_color=T.BRAND, anchor="w")
        self.total.pack(anchor="w", padx=18, pady=(2, 10))
        primary_button(left, "Confirmar Reserva", self._submit, 360, 42).pack(padx=18, pady=(0, 18))

        right = card(self)
        right.pack(side="right", fill="both", expand=True)
        title_label(right, "Disponibilidad Horaria (06:00 – 22:00)", 16).pack(anchor="w", padx=18, pady=(16, 8))
        self.legend = muted_label(right, "Verde: disponible · Rojo: ocupado · Gris: pasado · Amarillo: mantenimiento", 11)
        self.legend.pack(anchor="w", padx=18, pady=(0, 12))
        self.slots_frame = ctk.CTkScrollableFrame(right, fg_color=T.BG, corner_radius=12)
        self.slots_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def refresh(self) -> None:
        self.canchas = services.get_canchas(activas_only=True)
        options = [f"{c['nombre']} — {c['sede']} ({c['ciudad']})" for c in self.canchas]
        current = self.cancha.get()
        self.cancha.configure(values=options or ["Sin canchas activas"])
        if self.pending_cancha_id:
            current = next((label for c, label in zip(self.canchas, options) if c["id"] == self.pending_cancha_id), current)
            self.pending_cancha_id = None
        if current in options:
            self.cancha.set(current)
        elif options:
            self.cancha.set(options[0])
        self.nombre.delete(0, "end")
        self.nombre.insert(0, f"{self.app.user['name']} {self.app.user['apellido']}")
        self.telefono.delete(0, "end")
        self.telefono.insert(0, self.app.user["telefono"])
        self.email.delete(0, "end")
        self.email.insert(0, self.app.user["email"])
        self.consultar_disponibilidad()

    def preselect(self, cancha_id: int | None) -> None:
        if cancha_id:
            self.pending_cancha_id = cancha_id
            self.refresh()

    def _labels(self) -> list[str]:
        return [f"{c['nombre']} — {c['sede']} ({c['ciudad']})" for c in self.canchas]

    def _selected_cancha(self) -> dict[str, Any] | None:
        return next((c for c, label in zip(self.canchas, self._labels()) if label == self.cancha.get()), None)

    def consultar_disponibilidad(self) -> None:
        cancha = self._selected_cancha()
        if not cancha:
            return
        try:
            data = services.get_daily_slots(cancha["id"], self.fecha.get().strip(), int(self.duracion.get()))
        except services.ServiceError as exc:
            show_error("Disponibilidad", str(exc))
            return
        self.slots = data["bloques"]
        self.hora_inicio = ""
        self.slot_info.configure(text="Selecciona un bloque disponible")
        self._update_total()
        for child in self.slots_frame.winfo_children():
            child.destroy()
        colors = {
            "disponible": (T.BRAND, T.BRAND_HOVER),
            "reservado": (T.DANGER_SOFT, T.DANGER_SOFT),
            "pasado": ("#e5e8e7", "#e5e8e7"),
            "mantenimiento": (T.GOLD_SOFT, T.GOLD_SOFT),
        }
        text_colors = {
            "disponible": "#ffffff", "reservado": T.DANGER,
            "pasado": T.MUTED, "mantenimiento": T.WARNING,
        }
        for idx, slot in enumerate(self.slots):
            fila = ctk.CTkFrame(self.slots_frame, fg_color="transparent")
            fila.pack(fill="x", pady=3)
            bg, hover = colors.get(slot["estado"], (T.BRAND_SOFT, T.BRAND_SOFT))
            fg = text_colors.get(slot["estado"], T.TEXT)
            ctk.CTkButton(
                fila, text=f"{slot['hora_inicio']} - {slot['hora_fin']}",
                width=150, height=34, corner_radius=999, font=T.font(12, True),
                fg_color=bg, hover_color=hover, text_color=fg,
                state="normal" if slot["estado"] == "disponible" else "disabled",
                command=lambda s=slot: self._pick_slot(s),
            ).pack(side="left", padx=6)
            ctk.CTkLabel(fila, text=slot["estado"].capitalize(), font=T.font(12),
                         text_color=fg, anchor="w").pack(side="left", padx=10)

    def _pick_slot(self, slot: dict[str, Any]) -> None:
        self.hora_inicio = slot["hora_inicio"]
        self.slot_info.configure(text=f"{slot['hora_inicio']} - {slot['hora_fin']} ({self.duracion.get()} h)",
                                 text_color=T.BRAND)
        self._update_total()

    def _update_total(self) -> None:
        cancha = self._selected_cancha()
        if cancha:
            total = int(cancha["precio"]) * int(self.duracion.get())
            self.total.configure(text=f"Total: $ {total:,}".replace(",", "."))

    def _submit(self) -> None:
        cancha = self._selected_cancha()
        if not cancha:
            show_error("Reservar", "Selecciona una cancha activa.")
            return
        if not self.hora_inicio:
            show_error("Reservar", "Selecciona un bloque horario disponible.")
            return
        if not all([self.nombre.get().strip(), self.telefono.get().strip(), self.email.get().strip()]):
            show_error("Reservar", "Completa nombre, teléfono y correo del cliente.")
            return
        duracion = int(self.duracion.get())
        total = int(cancha["precio"]) * duracion
        if not ask_confirm("Confirmar reserva",
                           f"Cancha: {cancha['nombre']} ({cancha['sede']})\n"
                           f"Fecha: {self.fecha.get()} {self.hora_inicio} · {duracion} h\n"
                           f"Total: $ {total:,}\nMétodo: {self.metodo.get()}\n\n¿Registrar la reserva en la base de datos oficial?"):
            return
        try:
            result = services.create_reserva({
                "cancha_id": cancha["id"],
                "nombre_cliente": self.nombre.get(),
                "telefono_cliente": self.telefono.get(),
                "email_cliente": self.email.get(),
                "fecha": self.fecha.get().strip(),
                "hora_inicio": self.hora_inicio,
                "duracion": duracion,
                "metodo_pago": self.metodo.get(),
                "referencia_pago": self.referencia.get(),
            }, self.app.user)
        except services.ServiceError as exc:
            show_error("Reserva", str(exc))
            self.consultar_disponibilidad()
            return
        show_info("Reserva confirmada", result["message"])
        self.consultar_disponibilidad()


class PagoModal(Modal):
    def __init__(self, master: Any, reserva: dict[str, Any], on_done: Any) -> None:
        super().__init__(master, "Simular Pago Digital", 440, 380)
        self.reserva = reserva
        self.on_done = on_done
        ctk.CTkLabel(self.body, text=f"Reserva: {reserva['codigo_comprobante']} · Total: $ {float(reserva['total_precio']):,.0f}",
                     font=T.font(13, True), text_color=T.BRAND, anchor="w").pack(anchor="w", pady=(4, 14))
        form_label(self.body, "Método de pago digital").pack(anchor="w", pady=(0, 4))
        self.metodo = form_optionmenu(self.body, ["Nequi", "Daviplata", "PSE", "Tarjeta"], width=380)
        self.metodo.pack(pady=(0, 14))
        form_label(self.body, "Número celular o referencia *").pack(anchor="w", pady=(0, 4))
        self.referencia = form_entry(self.body, "3000000000", width=380)
        self.referencia.pack(pady=(0, 20))
        primary_button(self.body, "Aprobar pago simulado", self._submit, 380, 40).pack()

    def _submit(self) -> None:
        try:
            txn = services.simular_pago(self.reserva["id"], self.metodo.get(), self.referencia.get(), self.on_done.app.user)
        except services.ServiceError as exc:
            show_error("Pago", str(exc))
            return
        show_info("Pago aprobado", f"Código de transacción: {txn}")
        self.destroy()
        self.on_done.refresh()


class CancelarModal(Modal):
    def __init__(self, master: Any, reserva: dict[str, Any], on_done: Any) -> None:
        super().__init__(master, "Cancelar Reserva", 440, 320)
        self.reserva = reserva
        self.on_done = on_done
        ctk.CTkLabel(self.body, text=f"Reserva: {reserva['codigo_comprobante']}",
                     font=T.font(13, True), text_color=T.BRAND, anchor="w").pack(anchor="w", pady=(4, 12))
        form_label(self.body, "Motivo de cancelación * (mínimo 5 caracteres)").pack(anchor="w", pady=(0, 4))
        self.motivo = ctk.CTkTextbox(self.body, width=380, height=100, font=T.font(13),
                                     fg_color=T.WHITE, border_color=T.BORDER, border_width=1, text_color=T.TEXT)
        self.motivo.pack(pady=(0, 16))
        danger_button(self.body, "Cancelar reserva", self._submit, 380, 40).pack()

    def _submit(self) -> None:
        if not ask_confirm("Confirmación", "La reserva se cancelará lógicamente y el horario quedará libre. ¿Continuar?"):
            return
        try:
            services.cancel_reserva(self.reserva["id"], self.motivo.get("1.0", "end"), self.on_done.app.user)
        except services.ServiceError as exc:
            show_error("Cancelación", str(exc))
            return
        self.destroy()
        show_info("Reserva cancelada", "El horario ha sido liberado y el historial conservado.")
        self.on_done.refresh()


class ComprobanteModal(Modal):
    def __init__(self, master: Any, reserva: dict[str, Any]) -> None:
        super().__init__(master, f"Comprobante {reserva['codigo_comprobante'] or '#' + str(reserva['id'])}", 500, 460)
        fields = [
            ("Código", reserva.get("codigo_comprobante") or f"#{reserva['id']}"),
            ("Cliente", reserva.get("nombre_cliente")),
            ("Teléfono", reserva.get("telefono_cliente")),
            ("Correo", reserva.get("email_cliente")),
            ("Sede / Cancha", f"{reserva.get('sede') or 'N/A'} - {reserva.get('cancha_nombre') or 'N/A'}"),
            ("Fecha y hora", f"{reserva.get('fecha_reserva')} ({reserva.get('duracion')} h)"),
            ("Total", f"$ {float(reserva.get('total_precio') or 0):,.0f}".replace(",", ".")),
            ("Estado reserva", str(reserva.get("estado") or "").capitalize()),
            ("Pago", reserva.get("pago_estado") or "Pendiente"),
            ("Método de pago", reserva.get("pago_metodo") or "N/A"),
            ("Transacción", reserva.get("codigo_transaccion") or "N/A"),
            ("Motivo cancelación", reserva.get("motivo_cancelacion") or "N/A"),
        ]
        for label, value in fields:
            fila = ctk.CTkFrame(self.body, fg_color=T.WHITE, corner_radius=8)
            fila.pack(fill="x", pady=3)
            ctk.CTkLabel(fila, text=label, font=T.font(12, True), text_color=T.MUTED,
                         width=150, anchor="w").pack(side="left", padx=12, pady=8)
            ctk.CTkLabel(fila, text=str(value), font=T.font(12), text_color=T.TEXT,
                         anchor="w").pack(side="left", padx=4, pady=8)


class MisReservasView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        title_label(self, "Mis Reservas", 20).pack(anchor="w", pady=(0, 12))
        self.table = DataTable(self, [
            ("Código", 150), ("Sede / Cancha", 210), ("Fecha y Hora", 165), ("Total", 90),
            ("Estado", 110), ("Pago", 100), ("Acciones", 230),
        ], row_height=46)
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        rows = services.get_reservas(self.app.user)
        self.table.set_rows([
            (r["codigo_comprobante"] or f"#{r['id']}",
             f"{r['sede'] or 'N/A'} - {r['cancha_nombre'] or 'N/A'}",
             f"{r['fecha_reserva']} ({r['duracion']}h)",
             f"$ {float(r['total_precio']):,.0f}".replace(",", "."),
             str(r["estado"]).capitalize(),
             str(r["pago_estado"] or "Pendiente").capitalize(),
             "")
            for r in rows
        ], badge_indices=(4, 5))
        for idx, r in enumerate(rows):
            actions = self.table.winfo_children()[1 + idx]
            if r["estado"] != "cancelada" and str(r.get("pago_estado") or "").lower() != "pagado":
                ctk.CTkButton(actions, text="Pagar", width=62, height=26, corner_radius=999,
                              font=T.font(11, True), fg_color=T.BRAND, hover_color=T.BRAND_HOVER,
                              text_color="#ffffff",
                              command=lambda res=r: PagoModal(self, res, self)).pack(side="left", padx=2)
            if r["estado"] != "cancelada":
                ctk.CTkButton(actions, text="Cancelar", width=70, height=26, corner_radius=999,
                              font=T.font(11, True), fg_color=T.DANGER_SOFT, hover_color=T.DANGER,
                              text_color=T.DANGER,
                              command=lambda res=r: CancelarModal(self, res, self)).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Detalle", width=64, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND_SOFT, hover_color=T.GOLD_SOFT,
                          text_color=T.BRAND,
                          command=lambda res=r: ComprobanteModal(self, res)).pack(side="left", padx=2)


class PerfilView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        panel = card(self)
        panel.pack(fill="both", expand=True, padx=40, pady=10)
        title_label(panel, "Mi Perfil", 20).pack(anchor="w", padx=26, pady=(20, 6))
        muted_label(panel, "Los cambios se guardan en la misma base de datos del proyecto web.", 12).pack(anchor="w", padx=26, pady=(0, 18))

        form = ctk.CTkFrame(panel, fg_color="transparent")
        form.pack(fill="x", padx=26)
        self.fields: dict[str, ctk.CTkEntry] = {}
        labels = [
            ("name", "Nombre *"), ("senombre", "Segundo nombre"),
            ("apellido", "Apellido *"), ("seapellido", "Segundo apellido"),
            ("telefono", "Teléfono *"), ("direccion", "Dirección *"),
            ("email", "Correo electrónico *"),
        ]
        for idx, (key, label) in enumerate(labels):
            column = idx % 2
            row = idx // 2
            cell = ctk.CTkFrame(form, fg_color="transparent")
            cell.grid(row=row, column=column, sticky="ew", padx=(0, 20), pady=6)
            form.columnconfigure(column, weight=1)
            form_label(cell, label).pack(anchor="w", pady=(0, 3))
            entry = form_entry(cell, width=320)
            entry.pack(fill="x")
            self.fields[key] = entry
        primary_button(panel, "Guardar cambios", self._save, 200, 40).pack(anchor="w", padx=26, pady=18)

        ctk.CTkFrame(panel, fg_color=T.BORDER, height=1).pack(fill="x", padx=26, pady=(4, 18))
        title_label(panel, "Cambiar Contraseña", 16).pack(anchor="w", padx=26, pady=(0, 12))
        pw_row = ctk.CTkFrame(panel, fg_color="transparent")
        pw_row.pack(fill="x", padx=26)
        form_label(pw_row, "Contraseña actual").pack(anchor="w", pady=(0, 3))
        self.actual = form_entry(pw_row, "Contraseña actual", show="•", width=300)
        self.actual.pack(side="left", padx=(0, 14), pady=(0, 14))
        form_label(pw_row, "Nueva contraseña").pack(anchor="w", pady=(0, 3))
        self.nueva = form_entry(pw_row, "Nueva contraseña", show="•", width=300)
        self.nueva.pack(side="left", padx=(0, 14), pady=(0, 14))
        outline_button(pw_row, "Actualizar", self._change_password, 130, 38).pack(side="left", pady=(18, 0))

    def refresh(self) -> None:
        for key, entry in self.fields.items():
            entry.delete(0, "end")
            entry.insert(0, str(self.app.user.get(key) or ""))
        self.actual.delete(0, "end")
        self.nueva.delete(0, "end")

    def _save(self) -> None:
        data = {key: entry.get() for key, entry in self.fields.items()}
        if not all([data["name"].strip(), data["apellido"].strip(), data["telefono"].strip(),
                    data["direccion"].strip(), data["email"].strip()]):
            show_error("Perfil", "Completa los campos obligatorios (*).")
            return
        try:
            self.app.user = auth.update_profile(self.app.user["id"], data)
        except auth.AuthError as exc:
            show_error("Perfil", str(exc))
            return
        show_info("Perfil actualizado", "Tus datos fueron actualizados correctamente.")

    def _change_password(self) -> None:
        try:
            auth.change_password(self.app.user["id"], self.actual.get(), self.nueva.get())
        except auth.AuthError as exc:
            show_error("Contraseña", str(exc))
            return
        self.actual.delete(0, "end")
        self.nueva.delete(0, "end")
        show_info("Contraseña actualizada", "Tu contraseña fue actualizada correctamente.")


def build_client_views(app: Any) -> dict[str, ctk.CTkFrame]:
    return {
        "inicio": InicioView(app),
        "sedes": SedesView(app),
        "canchas": CanchasView(app),
        "reservar": ReservarView(app),
        "mis_reservas": MisReservasView(app),
        "perfil": PerfilView(app),
    }
