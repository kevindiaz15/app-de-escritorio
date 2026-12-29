from __future__ import annotations

from typing import Any, Callable, Sequence

import customtkinter as ctk

from . import services, theme as T
from .config import now_bogota
from .ui_utils import (DataTable, badge, card, danger_button, form_entry, form_label,
                       form_optionmenu, muted_label, outline_button, primary_button,
                       show_error, show_info, title_label, ask_confirm)
from .views_client import ComprobanteModal, PerfilView


def draw_bar_chart(canvas: ctk.CTkCanvas, items: Sequence[tuple[str, float]],
                   horizontal: bool = False, highlight_from: int | None = None) -> None:
    canvas.delete("all")
    width = max(200, canvas.winfo_width())
    height = max(140, canvas.winfo_height())
    if not items:
        canvas.create_text(width // 2, height // 2, text="Sin datos para mostrar",
                           font=T.font(12), fill=T.MUTED)
        return
    max_val = max((float(v) for _, v in items), default=0) or 1
    pad = 26
    if horizontal:
        n = len(items)
        row_h = (height - 2 * pad) / max(n, 1)
        bar_h = max(10, row_h * 0.6)
        label_w = min(180, width * 0.36)
        for i, (label, value) in enumerate(items):
            y = pad + i * row_h + (row_h - bar_h) / 2
            bar_w = max(2, (width - label_w - pad - 70) * float(value) / max_val)
            color = T.GOLD if highlight_from is not None and i >= highlight_from else T.BRAND
            canvas.create_text(6, y + bar_h / 2, text=label[:28], anchor="w", font=T.font(10), fill=T.TEXT)
            canvas.create_rectangle(label_w, y, label_w + bar_w, y + bar_h, fill=color, outline="")
            canvas.create_text(label_w + bar_w + 6, y + bar_h / 2, text=f"{float(value):,.0f}".replace(",", "."),
                               anchor="w", font=T.font(10, True), fill=T.TEXT)
    else:
        n = len(items)
        slot = (width - 2 * pad) / max(n, 1)
        bar_w = max(16, slot * 0.55)
        base = height - pad
        for i, (label, value) in enumerate(items):
            x = pad + i * slot + (slot - bar_w) / 2
            bar_h = max(2, (height - 2 * pad - 22) * float(value) / max_val)
            color = T.GOLD if highlight_from is not None and i >= highlight_from else T.BRAND
            canvas.create_rectangle(x, base - bar_h, x + bar_w, base, fill=color, outline="")
            canvas.create_text(x + bar_w / 2, base - bar_h - 8,
                               text=f"{float(value):,.0f}".replace(",", "."),
                               font=T.font(10, True), fill=T.TEXT)
            canvas.create_text(x + bar_w / 2, base + 14, text=label[:12],
                               font=T.font(10), fill=T.TEXT)


class DashboardView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        self.kpi_cards = []
        kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        kpi_row.pack(fill="x", pady=(0, 14))
        specs = [
            ("Ingresos del Mes", T.SUCCESS), ("Reservas del Mes", T.BRAND),
            ("Sedes y Canchas Activas", T.BRAND), ("Usuarios / Pagos Pend.", T.WARNING),
        ]
        for label, color in specs:
            c = card(kpi_row)
            c.pack(side="left", fill="both", expand=True, padx=5)
            muted_label(c, label).pack(anchor="w", padx=16, pady=(14, 2))
            value = ctk.CTkLabel(c, text="0", font=T.font(23, True), text_color=color, anchor="w")
            value.pack(anchor="w", padx=16, pady=(0, 2))
            detail = muted_label(c, "", 11)
            detail.pack(anchor="w", padx=16, pady=(0, 14))
            self.kpi_cards.append((value, detail))

        charts = ctk.CTkFrame(self, fg_color="transparent")
        charts.pack(fill="x", pady=(0, 14))
        self.chart_ingresos = self._chart_card(charts, "Pagos Confirmados (Últimos 6 Meses)")
        self.chart_demanda = self._chart_card(charts, "Demanda por Día de la Semana")
        self.chart_canchas = self._chart_card(self, "Canchas Más Solicitadas (Top 8)", 210)

        recent = card(self)
        recent.pack(fill="both", expand=True)
        title_label(recent, "Reservas Recientes (Web / APK / Escritorio)", 15).pack(anchor="w", padx=16, pady=(12, 8))
        self.table = DataTable(recent, [
            ("Código", 145), ("Cliente", 150), ("Sede / Cancha", 220),
            ("Fecha y Hora", 150), ("Total", 90), ("Estado", 100), ("Pago", 100),
        ], row_height=38)
        self.table.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _chart_card(self, master: Any, title: str, height: int = 190) -> ctk.CTkCanvas:
        c = card(master)
        c.pack(side="left", fill="both", expand=True, padx=5)
        title_label(c, title, 14).pack(anchor="w", padx=14, pady=(12, 4))
        canvas = ctk.CTkCanvas(c, bg=T.WHITE, highlightthickness=0, height=height)
        canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        return canvas

    def refresh(self) -> None:
        stats = services.get_stats()
        k = stats["kpis"]
        d = k["reservas_mes_desglose"]
        self.kpi_cards[0][0].configure(text=f"$ {k['ingresos_mes_actual']:,.0f}".replace(",", "."))
        self.kpi_cards[0][1].configure(text=f"Acumulado: $ {k['ingresos_total_acumulado']:,.0f}".replace(",", "."))
        self.kpi_cards[1][0].configure(text=str(k["reservas_mes_actual"]))
        self.kpi_cards[1][1].configure(text=f"{d['confirmadas']} conf. · {d['pendientes']} pend. · {d['canceladas']} canc.")
        self.kpi_cards[2][0].configure(text=f"{k['sedes_activas']} sedes · {k['canchas_activas']} canchas")
        self.kpi_cards[2][1].configure(text=f"Total: {k['sedes_total']} sedes / {k['canchas_total']} canchas")
        self.kpi_cards[3][0].configure(text=f"{k['usuarios_total']} usuarios")
        self.kpi_cards[3][1].configure(text=f"{k['pagos_pendientes']} pago(s) pendiente(s) · {k['reservas_hoy']} hoy")

        self.after(80, lambda: draw_bar_chart(
            self.chart_ingresos, [(i["label"], i["total"]) for i in stats["ingresos_por_mes"]]
        ))
        self.after(80, lambda: draw_bar_chart(
            self.chart_demanda, [(i["label"], i["reservas_count"]) for i in stats["demanda_por_dia"]],
            highlight_from=4,
        ))
        self.after(80, lambda: draw_bar_chart(
            self.chart_canchas,
            [(f"{c['nombre']} ({c['sede']})", c["reservas_count"]) for c in stats["canchas_mas_solicitadas"]],
            horizontal=True,
        ))

        rows = services.get_recent_reservas(8)
        self.table.set_rows([
            (r["codigo_comprobante"] or f"#{r['id']}", r["nombre_cliente"],
             f"{r['sede'] or 'N/A'} - {r['cancha_nombre'] or 'N/A'}",
             f"{r['fecha_reserva']} ({r['duracion']}h)",
             f"$ {float(r['total_precio']):,.0f}".replace(",", "."),
             str(r["estado"]).capitalize(),
             str(r["pago_estado"] or "Pendiente").capitalize())
            for r in rows
        ], badge_indices=(5, 6))


class SedesAdminView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        self.municipios: list[dict[str, Any]] = []
        self.municipio_labels: list[str] = []
        self.edit_id: int | None = None

        form = card(self)
        form.pack(side="left", fill="y", padx=(0, 12))
        ctk.CTkLabel(form, text="Gestionar Sedes", font=T.font(17, True), text_color=T.BRAND,
                     anchor="w").pack(anchor="w", padx=16, pady=(16, 6))
        muted_label(form, "Cambios reflejados en la base de datos oficial", 11).pack(anchor="w", padx=16, pady=(0, 12))
        self._field(form, "Nombre *", "nombre")
        self._field(form, "Dirección * (única)", "direccion")
        self._field(form, "Teléfono *", "telefono")
        self._field(form, "Número de canchas *", "numero_canchas", "1")
        form_label(form, "Municipio *").pack(anchor="w", padx=16, pady=(0, 3))
        self.municipio = ctk.CTkComboBox(form, values=["Cargando..."], width=330, height=36,
                                         font=T.font(13), fg_color=T.WHITE, border_color=T.BORDER,
                                         button_color=T.BRAND, button_hover_color=T.BRAND_HOVER,
                                         dropdown_fg_color=T.WHITE, dropdown_text_color=T.TEXT, text_color=T.TEXT)
        self.municipio.pack(padx=16, pady=(0, 10))
        form_label(form, "Parqueadero").pack(anchor="w", padx=16, pady=(0, 3))
        self.parqueadero = form_optionmenu(form, ["si", "no"], width=330, height=36)
        self.parqueadero.pack(padx=16, pady=(0, 10))
        form_label(form, "Descripción").pack(anchor="w", padx=16, pady=(0, 3))
        self.descripcion = ctk.CTkTextbox(form, width=330, height=70, font=T.font(12),
                                          fg_color=T.WHITE, border_color=T.BORDER, border_width=1, text_color=T.TEXT)
        self.descripcion.pack(padx=16, pady=(0, 10))
        self.activo = ctk.CTkCheckBox(form, text="Sede activa", font=T.font(12),
                                      fg_color=T.BRAND, hover_color=T.BRAND_HOVER, checkmark_color="#ffffff")
        self.activo.select()
        self.activo.pack(anchor="w", padx=16, pady=(0, 12))
        btn_row = ctk.CTkFrame(form, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 16))
        primary_button(btn_row, "Guardar", self._save, 150, 38).pack(side="left", padx=(0, 8))
        outline_button(btn_row, "Limpiar", self._clear, 120, 38).pack(side="left")

        right = card(self)
        right.pack(side="right", fill="both", expand=True)
        title_label(right, "Listado de Sedes", 17).pack(anchor="w", padx=16, pady=(14, 10))
        self.table = DataTable(right, [
            ("Sede", 170), ("Ciudad", 110), ("Dirección", 190),
            ("Canchas", 70), ("Estado", 90), ("Acciones", 240),
        ], row_height=46)
        self.table.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _field(self, master: Any, label: str, key: str, placeholder: str = "") -> None:
        form_label(master, label).pack(anchor="w", padx=16, pady=(0, 3))
        entry = form_entry(master, placeholder, width=330, height=36)
        entry.pack(padx=16, pady=(0, 10))
        setattr(self, key, entry)

    def refresh(self) -> None:
        self.municipios = services.get_municipios()
        self.municipio_labels = [f"{m['nombre']} ({m['departamento'] or 'N/A'})" for m in self.municipios]
        self.municipio.configure(values=self.municipio_labels)
        if self.municipio_labels and self.municipio.get() not in self.municipio_labels:
            self.municipio.set(self.municipio_labels[0])
        self._load_table()

    def _load_table(self) -> None:
        rows = services.get_centros()
        self.table.set_rows([
            (c["nombre"], c["ciudad"] or "N/A", c["direccion"], c["numero_canchas"],
             "Activa" if c["activo"] else "Inactiva", "")
            for c in rows
        ], badge_indices=(4,))
        for idx, c in enumerate(rows):
            actions = self.table.winfo_children()[1 + idx]
            ctk.CTkButton(actions, text="Editar", width=62, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND_SOFT, text_color=T.BRAND,
                          command=lambda item=c: self._edit(item)).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Estado", width=66, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.GOLD_SOFT, text_color=T.WARNING,
                          command=lambda item=c: self._toggle(item["id"])).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Eliminar", width=72, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.DANGER_SOFT, text_color=T.DANGER,
                          command=lambda item=c: self._delete(item)).pack(side="left", padx=2)

    def _clear(self) -> None:
        self.edit_id = None
        for key in ("nombre", "direccion", "telefono", "numero_canchas"):
            getattr(self, key).delete(0, "end")
        self.numero_canchas.insert(0, "1")
        self.descripcion.delete("1.0", "end")
        self.activo.select()

    def _edit(self, centro: dict[str, Any]) -> None:
        self.edit_id = centro["id"]
        for key in ("nombre", "direccion", "telefono", "numero_canchas"):
            getattr(self, key).delete(0, "end")
            getattr(self, key).insert(0, str(centro.get(key) or ""))
        self.descripcion.delete("1.0", "end")
        self.descripcion.insert("1.0", str(centro.get("descripcion") or ""))
        self.parqueadero.set(str(centro.get("parqueadero") or "si"))
        label = next((l for m, l in zip(self.municipios, self.municipio_labels) if m["id"] == centro["municipio_id"]), None)
        if label:
            self.municipio.set(label)
        if centro["activo"]:
            self.activo.select()
        else:
            self.activo.deselect()

    def _save(self) -> None:
        data = {
            "nombre": self.nombre.get(), "direccion": self.direccion.get(),
            "telefono": self.telefono.get(), "numero_canchas": self.numero_canchas.get(),
            "descripcion": self.descripcion.get("1.0", "end").strip(),
            "parqueadero": self.parqueadero.get(), "activo": bool(self.activo.get()),
        }
        if not all([data["nombre"].strip(), data["direccion"].strip(), data["telefono"].strip()]):
            show_error("Sedes", "Completa nombre, dirección y teléfono.")
            return
        try:
            data["numero_canchas"] = int(data["numero_canchas"])
            if data["numero_canchas"] < 1:
                raise ValueError
            match = next((m for m, l in zip(self.municipios, self.municipio_labels) if l == self.municipio.get()), None)
            if not match:
                show_error("Sedes", "Selecciona un municipio válido.")
                return
            data["municipio_id"] = match["id"]
            if self.edit_id:
                services.update_centro(self.edit_id, data)
                msg = "Sede actualizada correctamente."
            else:
                services.create_centro(data)
                msg = "Sede creada correctamente."
        except (services.ServiceError, ValueError) as exc:
            show_error("Sedes", str(exc) or "El número de canchas debe ser un entero positivo.")
            return
        self._clear()
        show_info("Sedes", msg)
        self.refresh()

    def _toggle(self, centro_id: int) -> None:
        try:
            msg = services.toggle_centro(centro_id)
        except services.ServiceError as exc:
            show_error("Sedes", str(exc))
            return
        show_info("Sedes", msg)
        self._load_table()

    def _delete(self, centro: dict[str, Any]) -> None:
        if not ask_confirm("Eliminar sede",
                           f"¿Deseas eliminar la sede '{centro['nombre']}'?\n"
                           "Si tiene canchas o referencias, será desactivada para conservar el historial."):
            return
        try:
            _action, msg = services.remove_centro(centro["id"])
        except services.ServiceError as exc:
            show_error("Sedes", str(exc))
            return
        show_info("Sedes", msg)
        self._clear()
        self._load_table()


class CanchasAdminView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        self.centros: list[dict[str, Any]] = []
        self.edit_id: int | None = None

        form = card(self)
        form.pack(side="left", fill="y", padx=(0, 12))
        ctk.CTkLabel(form, text="Gestionar Canchas", font=T.font(17, True), text_color=T.BRAND,
                     anchor="w").pack(anchor="w", padx=16, pady=(16, 6))
        form_label(form, "Sede *").pack(anchor="w", padx=16, pady=(0, 3))
        self.centro = ctk.CTkComboBox(form, values=["Cargando..."], width=330, height=36,
                                      font=T.font(13), fg_color=T.WHITE, border_color=T.BORDER,
                                      button_color=T.BRAND, button_hover_color=T.BRAND_HOVER,
                                      dropdown_fg_color=T.WHITE, dropdown_text_color=T.TEXT, text_color=T.TEXT)
        self.centro.pack(padx=16, pady=(0, 10))
        self._field(form, "Nombre *", "nombre")
        self._field(form, "Precio por hora * (mín. 1000)", "precio", "10000")
        form_label(form, "Descripción").pack(anchor="w", padx=16, pady=(0, 3))
        self.descripcion = ctk.CTkTextbox(form, width=330, height=70, font=T.font(12),
                                          fg_color=T.WHITE, border_color=T.BORDER, border_width=1, text_color=T.TEXT)
        self.descripcion.pack(padx=16, pady=(0, 10))
        self.activo = ctk.CTkCheckBox(form, text="Cancha activa", font=T.font(12),
                                      fg_color=T.BRAND, hover_color=T.BRAND_HOVER, checkmark_color="#ffffff")
        self.activo.select()
        self.activo.pack(anchor="w", padx=16, pady=(0, 12))
        btn_row = ctk.CTkFrame(form, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 16))
        primary_button(btn_row, "Guardar", self._save, 150, 38).pack(side="left", padx=(0, 8))
        outline_button(btn_row, "Limpiar", self._clear, 120, 38).pack(side="left")

        right = card(self)
        right.pack(side="right", fill="both", expand=True)
        title_label(right, "Listado de Canchas", 17).pack(anchor="w", padx=16, pady=(14, 10))
        self.table = DataTable(right, [
            ("Cancha", 150), ("Sede", 170), ("Ciudad", 100),
            ("Precio", 100), ("Estado", 90), ("Acciones", 230),
        ], row_height=46)
        self.table.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _field(self, master: Any, label: str, key: str, placeholder: str = "") -> None:
        form_label(master, label).pack(anchor="w", padx=16, pady=(0, 3))
        entry = form_entry(master, placeholder, width=330, height=36)
        entry.pack(padx=16, pady=(0, 10))
        setattr(self, key, entry)

    def refresh(self) -> None:
        self.centros = services.get_centros()
        options = [c["nombre"] for c in self.centros]
        current = self.centro.get()
        self.centro.configure(values=options or ["Sin sedes"])
        if current in options:
            self.centro.set(current)
        elif options:
            self.centro.set(options[0])
        self._load_table()

    def _load_table(self) -> None:
        rows = services.get_canchas()
        self.table.set_rows([
            (c["nombre"], c["sede"] or "N/A", c["ciudad"] or "N/A",
             f"$ {int(c['precio']):,}".replace(",", "."), "Activa" if c["activo"] else "Inactiva", "")
            for c in rows
        ], badge_indices=(4,))
        for idx, c in enumerate(rows):
            actions = self.table.winfo_children()[1 + idx]
            ctk.CTkButton(actions, text="Editar", width=62, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND_SOFT, text_color=T.BRAND,
                          command=lambda item=c: self._edit(item)).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Estado", width=66, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.GOLD_SOFT, text_color=T.WARNING,
                          command=lambda item=c: self._toggle(item["id"])).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Eliminar", width=72, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.DANGER_SOFT, text_color=T.DANGER,
                          command=lambda item=c: self._delete(item)).pack(side="left", padx=2)

    def _clear(self) -> None:
        self.edit_id = None
        self.nombre.delete(0, "end")
        self.precio.delete(0, "end")
        self.descripcion.delete("1.0", "end")
        self.activo.select()

    def _edit(self, cancha: dict[str, Any]) -> None:
        self.edit_id = cancha["id"]
        self.nombre.delete(0, "end")
        self.nombre.insert(0, str(cancha["nombre"]))
        self.precio.delete(0, "end")
        self.precio.insert(0, str(cancha["precio"]))
        self.descripcion.delete("1.0", "end")
        self.descripcion.insert("1.0", str(cancha.get("descripcion") or ""))
        label = next((c["nombre"] for c in self.centros if c["id"] == cancha["centro_deportivo_id"]), None)
        if label:
            self.centro.set(label)
        if cancha["activo"]:
            self.activo.select()
        else:
            self.activo.deselect()

    def _save(self) -> None:
        centro = next((c for c in self.centros if c["nombre"] == self.centro.get()), None)
        if not centro:
            show_error("Canchas", "Selecciona una sede válida.")
            return
        try:
            precio = int(self.precio.get())
            if precio < 1000:
                raise ValueError
            data = {
                "centro_deportivo_id": centro["id"],
                "nombre": self.nombre.get().strip(),
                "precio": precio,
                "descripcion": self.descripcion.get("1.0", "end").strip(),
                "activo": bool(self.activo.get()),
            }
            if not data["nombre"]:
                show_error("Canchas", "Ingresa el nombre de la cancha.")
                return
            if self.edit_id:
                services.update_cancha(self.edit_id, data)
                msg = "Cancha actualizada correctamente."
            else:
                services.create_cancha(data)
                msg = "Cancha creada correctamente."
        except (services.ServiceError, ValueError) as exc:
            show_error("Canchas", str(exc) or "El precio debe ser un entero mínimo de 1000.")
            return
        self._clear()
        show_info("Canchas", msg)
        self.refresh()

    def _toggle(self, cancha_id: int) -> None:
        try:
            msg = services.toggle_cancha(cancha_id)
        except services.ServiceError as exc:
            show_error("Canchas", str(exc))
            return
        show_info("Canchas", msg)
        self._load_table()

    def _delete(self, cancha: dict[str, Any]) -> None:
        if not ask_confirm("Eliminar cancha",
                           f"¿Deseas eliminar la cancha '{cancha['nombre']}'?\n"
                           "Si tiene reservas asociadas, será desactivada para conservar el historial."):
            return
        try:
            _action, msg = services.remove_cancha(cancha["id"])
        except services.ServiceError as exc:
            show_error("Canchas", str(exc))
            return
        show_info("Canchas", msg)
        self._clear()
        self._load_table()


class ReservasAdminView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        self.canchas: list[dict[str, Any]] = []

        left = card(self)
        left.pack(side="left", fill="y", padx=(0, 12))
        ctk.CTkLabel(left, text="Agendar Reserva Manual", font=T.font(17, True), text_color=T.BRAND,
                     anchor="w").pack(anchor="w", padx=16, pady=(16, 8))
        form_label(left, "Cancha *").pack(anchor="w", padx=16, pady=(0, 3))
        self.cancha = ctk.CTkComboBox(left, values=["Cargando..."], width=330, height=36,
                                      font=T.font(13), fg_color=T.WHITE, border_color=T.BORDER,
                                      button_color=T.BRAND, button_hover_color=T.BRAND_HOVER,
                                      dropdown_fg_color=T.WHITE, dropdown_text_color=T.TEXT, text_color=T.TEXT)
        self.cancha.pack(padx=16, pady=(0, 8))
        self._field(left, "Nombre del cliente *", "nombre_cliente")
        self._field(left, "Teléfono *", "telefono_cliente")
        self._field(left, "Correo electrónico *", "email_cliente")
        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", padx=16)
        cell = ctk.CTkFrame(row, fg_color="transparent")
        cell.pack(side="left", padx=(0, 8))
        form_label(cell, "Fecha *").pack(anchor="w", pady=(0, 3))
        self.fecha = form_entry(cell, now_bogota().strftime("%Y-%m-%d"), width=155, height=36)
        self.fecha.insert(0, now_bogota().strftime("%Y-%m-%d"))
        self.fecha.pack()
        cell2 = ctk.CTkFrame(row, fg_color="transparent")
        cell2.pack(side="left")
        form_label(cell2, "Hora exacta *").pack(anchor="w", pady=(0, 3))
        horas = [f"{h:02d}:00" for h in range(6, 22)]
        self.hora = form_optionmenu(cell2, horas, width=110, height=36)
        self.hora.pack()
        form_label(left, "Duración (horas)").pack(anchor="w", padx=16, pady=(8, 3))
        self.duracion = form_optionmenu(left, ["1", "2", "3", "4", "5", "6"], width=330, height=36)
        self.duracion.pack(padx=16, pady=(0, 8))
        form_label(left, "Método de pago").pack(anchor="w", padx=16, pady=(0, 3))
        self.metodo = form_optionmenu(left, ["Efectivo", "Nequi", "Daviplata", "PSE", "Tarjeta"], width=330, height=36)
        self.metodo.pack(padx=16, pady=(0, 8))
        self._field(left, "Referencia de pago", "referencia_pago")
        primary_button(left, "Registrar Reserva", self._submit, 330, 40).pack(padx=16, pady=(6, 18))

        right = card(self)
        right.pack(side="right", fill="both", expand=True)
        title_label(right, "Listado Global de Reservas", 17).pack(anchor="w", padx=16, pady=(12, 6))
        filters = ctk.CTkFrame(right, fg_color="transparent")
        filters.pack(fill="x", padx=16)
        self.f_fecha = form_entry(filters, "YYYY-MM-DD", width=130, height=32)
        self.f_fecha.pack(side="left", padx=(0, 6))
        self.f_cancha = form_optionmenu(filters, ["Todas"], width=160, height=32)
        self.f_cancha.pack(side="left", padx=6)
        self.f_estado = form_optionmenu(filters, ["Todos", "confirmada", "pendiente", "cancelada", "finalizada"], width=130, height=32)
        self.f_estado.pack(side="left", padx=6)
        outline_button(filters, "Filtrar", self._load_table, 90, 32).pack(side="left", padx=6)
        outline_button(filters, "Limpiar", self._clear_filters, 90, 32).pack(side="left", padx=6)
        self.table = DataTable(right, [
            ("Código", 135), ("Cliente", 130), ("Sede / Cancha", 190), ("Fecha", 135),
            ("Total", 85), ("Estado", 95), ("Pago", 90), ("Acciones", 155),
        ], row_height=44)
        self.table.pack(fill="both", expand=True, padx=12, pady=10)

    def _field(self, master: Any, label: str, key: str) -> None:
        form_label(master, label).pack(anchor="w", padx=16, pady=(0, 3))
        entry = form_entry(master, "", width=330, height=36)
        entry.pack(padx=16, pady=(0, 8))
        setattr(self, key, entry)

    def refresh(self) -> None:
        self.canchas = services.get_canchas(activas_only=True)
        options = [f"{c['nombre']} — {c['sede']}" for c in self.canchas]
        current = self.cancha.get()
        self.cancha.configure(values=options or ["Sin canchas activas"])
        if current in options:
            self.cancha.set(current)
        elif options:
            self.cancha.set(options[0])
        self.f_cancha.configure(values=["Todas"] + [c["nombre"] for c in self.canchas])
        self._load_table()

    def _clear_filters(self) -> None:
        self.f_fecha.delete(0, "end")
        self.f_cancha.set("Todas")
        self.f_estado.set("Todos")
        self._load_table()

    def _load_table(self) -> None:
        cancha_id = next((c["id"] for c in self.canchas if c["nombre"] == self.f_cancha.get()), None)
        rows = services.get_reservas(
            self.app.user,
            fecha=self.f_fecha.get().strip() or None,
            cancha_id=cancha_id,
            estado=None if self.f_estado.get() == "Todos" else self.f_estado.get(),
        )
        self.table.set_rows([
            (r["codigo_comprobante"] or f"#{r['id']}", r["nombre_cliente"],
             f"{r['sede'] or 'N/A'} - {r['cancha_nombre'] or 'N/A'}",
             str(r["fecha_reserva"])[:16],
             f"$ {float(r['total_precio']):,.0f}".replace(",", "."),
             str(r["estado"]).capitalize(),
             str(r["pago_estado"] or "Pendiente").capitalize(), "")
            for r in rows
        ], badge_indices=(5, 6))
        for idx, r in enumerate(rows):
            actions = self.table.winfo_children()[1 + idx]
            if r["estado"] != "cancelada":
                ctk.CTkButton(actions, text="Cancelar", width=72, height=26, corner_radius=999,
                              font=T.font(11, True), fg_color=T.DANGER_SOFT, text_color=T.DANGER,
                              command=lambda item=r: self._cancelar(item)).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Detalle", width=68, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND_SOFT, text_color=T.BRAND,
                          command=lambda item=r: ComprobanteModal(self, item)).pack(side="left", padx=2)

    def _cancelar(self, reserva: dict[str, Any]) -> None:
        from .views_client import CancelarModal
        CancelarModal(self, reserva, self).focus()

    def _submit(self) -> None:
        cancha = next((c for c, label in zip(self.canchas, [f"{c['nombre']} — {c['sede']}" for c in self.canchas])
                       if label == self.cancha.get()), None)
        if not cancha:
            show_error("Reservas", "Selecciona una cancha válida.")
            return
        data = {
            "cancha_id": cancha["id"],
            "nombre_cliente": self.nombre_cliente.get(),
            "telefono_cliente": self.telefono_cliente.get(),
            "email_cliente": self.email_cliente.get(),
            "fecha": self.fecha.get().strip(),
            "hora_inicio": self.hora.get(),
            "duracion": int(self.duracion.get()),
            "metodo_pago": self.metodo.get(),
            "referencia_pago": self.referencia_pago.get(),
        }
        if not all([data["nombre_cliente"].strip(), data["telefono_cliente"].strip(), data["email_cliente"].strip()]):
            show_error("Reservas", "Completa los datos del cliente.")
            return
        try:
            result = services.create_reserva(data, self.app.user)
        except (services.ServiceError, ValueError) as exc:
            show_error("Reservas", str(exc))
            return
        show_info("Reserva registrada", result["message"])
        self._load_table()


class PagosAdminView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        top = card(self)
        top.pack(fill="x", pady=(0, 12))
        title_label(top, "Gestión de Pagos", 18).pack(side="left", padx=18, pady=14)
        self.total_label = ctk.CTkLabel(top, text="Total recaudado: $ 0", font=T.font(15, True),
                                        text_color=T.SUCCESS)
        self.total_label.pack(side="right", padx=18)
        self.f_estado = form_optionmenu(top, ["Todos", "Pendiente", "Pagado", "Reembolsado"], width=160)
        self.f_estado.pack(side="right", padx=8, pady=14)
        self.f_estado.configure(command=lambda _v: self.refresh())
        self.table = DataTable(self, [
            ("ID", 55), ("Comprobante", 150), ("Cliente", 150), ("Monto", 95),
            ("Método", 100), ("Estado", 105), ("Transacción", 150), ("Acción", 170),
        ], row_height=44)
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        estado = None if self.f_estado.get() == "Todos" else self.f_estado.get()
        rows = services.get_pagos(estado)
        total = sum(float(p["monto"] or 0) for p in services.get_pagos("Pagado"))
        self.total_label.configure(text=f"Total recaudado: $ {total:,.0f}".replace(",", "."))
        self.table.set_rows([
            (p["id"], p.get("codigo_comprobante") or f"#{p['reserva_id']}",
             p.get("nombre_cliente") or "N/A", f"$ {float(p['monto']):,.0f}".replace(",", "."),
             p["metodo_pago"], p["estado"], p.get("codigo_transaccion") or "N/A", "")
            for p in rows
        ], badge_indices=(5,))
        for idx, p in enumerate(rows):
            actions = self.table.winfo_children()[1 + idx]
            selector = ctk.CTkOptionMenu(
                actions, values=["Pendiente", "Pagado", "Reembolsado"], width=105, height=26,
                font=T.font(11), fg_color=T.WHITE, button_color=T.BRAND,
                button_hover_color=T.BRAND_HOVER, dropdown_fg_color=T.WHITE,
                dropdown_text_color=T.TEXT, text_color=T.TEXT,
                command=lambda value, item=p: self._update(item, value),
            )
            selector.set(p["estado"])
            selector.pack(side="left", padx=4)

    def _update(self, pago: dict[str, Any], estado: str) -> None:
        if pago["estado"] == estado:
            return
        if not ask_confirm("Actualizar pago",
                           f"¿Cambiar el estado del pago #{pago['id']} de '{pago['estado']}' a '{estado}'?\n"
                           "También se sincronizará la factura asociada."):
            self.refresh()
            return
        try:
            services.update_pago(pago["id"], estado)
        except services.ServiceError as exc:
            show_error("Pagos", str(exc))
            self.refresh()
            return
        show_info("Pagos", "Estado de pago actualizado correctamente.")
        self.refresh()


class UsuariosAdminView(ctk.CTkFrame):
    def __init__(self, app: Any) -> None:
        super().__init__(app.content, fg_color=T.BG)
        self.app = app
        title_label(self, "Usuarios / Roles", 20).pack(anchor="w", pady=(0, 12))
        self.table = DataTable(self, [
            ("ID", 55), ("Nombre", 180), ("Correo", 220), ("Teléfono", 120),
            ("Municipio", 140), ("Rol", 125), ("Estado", 95), ("Acciones", 215),
        ], row_height=44)
        self.table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        rows = services.get_usuarios()
        self.table.set_rows([
            (u["id"], f"{u['name']} {u['apellido']}", u["email"], u["telefono"],
             u.get("municipio") or "N/A", u["role"], "Activo" if u["activo"] else "Inactivo", "")
            for u in rows
        ], badge_indices=(5, 6))
        for idx, u in enumerate(rows):
            actions = self.table.winfo_children()[1 + idx]
            ctk.CTkButton(actions, text="Cambiar rol", width=95, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.BRAND_SOFT, text_color=T.BRAND,
                          command=lambda item=u: self._rol(item)).pack(side="left", padx=2)
            ctk.CTkButton(actions, text="Estado", width=70, height=26, corner_radius=999,
                          font=T.font(11, True), fg_color=T.GOLD_SOFT, text_color=T.WARNING,
                          command=lambda item=u: self._estado(item)).pack(side="left", padx=2)

    def _rol(self, usuario: dict[str, Any]) -> None:
        nuevo = "Usuario" if usuario["role"] == "Administrador" else "Administrador"
        if not ask_confirm("Cambiar rol",
                           f"¿Asignar el rol '{nuevo}' a {usuario['name']} {usuario['apellido']}?"):
            return
        try:
            services.update_usuario_rol(usuario["id"], nuevo, self.app.user)
        except services.ServiceError as exc:
            show_error("Usuarios", str(exc))
            return
        show_info("Usuarios", f"Rol de {usuario['name']} actualizado a {nuevo}.")
        self.refresh()

    def _estado(self, usuario: dict[str, Any]) -> None:
        accion = "desactivar" if usuario["activo"] else "activar"
        if not ask_confirm("Estado de cuenta", f"¿Deseas {accion} la cuenta de {usuario['name']} {usuario['apellido']}?"):
            return
        try:
            services.toggle_usuario_estado(usuario["id"], self.app.user)
        except services.ServiceError as exc:
            show_error("Usuarios", str(exc))
            return
        show_info("Usuarios", "Estado de la cuenta actualizado.")
        self.refresh()


def build_admin_views(app: Any) -> dict[str, ctk.CTkFrame]:
    return {
        "dashboard": DashboardView(app),
        "sedes": SedesAdminView(app),
        "canchas": CanchasAdminView(app),
        "reservas": ReservasAdminView(app),
        "pagos": PagosAdminView(app),
        "usuarios": UsuariosAdminView(app),
        "perfil": PerfilView(app),
    }
