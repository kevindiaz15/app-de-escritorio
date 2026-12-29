from __future__ import annotations

from typing import Any

import customtkinter as ctk
from PIL import Image

from . import theme as T
from .config import logo_path
from .db import DatabaseError, test_connection
from .ui_utils import show_error

LOGO_PATH = logo_path()

CLIENT_NAV = [
    ("inicio", "Inicio"),
    ("sedes", "Sedes Deportivas"),
    ("canchas", "Canchas"),
    ("reservar", "Reservar Cancha"),
    ("mis_reservas", "Mis Reservas"),
    ("perfil", "Mi Perfil"),
]

ADMIN_NAV = [
    ("dashboard", "Dashboard"),
    ("sedes", "Centros Deportivos"),
    ("canchas", "Canchas"),
    ("reservas", "Reservas"),
    ("pagos", "Pagos"),
    ("usuarios", "Usuarios / Roles"),
    ("perfil", "Mi Perfil"),
]


class MainApp(ctk.CTk):
    def __init__(self, user: dict[str, Any], login_factory: Any) -> None:
        super().__init__()
        self.user = user
        self.login_factory = login_factory
        self.is_admin = user["role"] == "Administrador"
        self.title(f"Onclick | Panel {'Administrador' if self.is_admin else 'Cliente'}")
        self.geometry("1280x800")
        self.minsize(1080, 700)
        self.configure(fg_color=T.BG)

        self.nav_items = ADMIN_NAV if self.is_admin else CLIENT_NAV
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        self.views: dict[str, ctk.CTkFrame] = {}
        self.current_key = ""

        self._build_shell()
        from . import views_admin, views_client
        views = views_admin.build_admin_views(self) if self.is_admin else views_client.build_client_views(self)
        self.views.update(views)
        self.navigate(self.nav_items[0][0])

    def _build_shell(self) -> None:
        sidebar = ctk.CTkFrame(self, fg_color=T.BRAND, corner_radius=0, width=250)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        if LOGO_PATH.exists():
            with Image.open(LOGO_PATH) as img:
                logo_img = img.convert("RGBA").copy()
            logo = ctk.CTkImage(light_image=logo_img, dark_image=logo_img, size=(62, 62))
            ctk.CTkLabel(sidebar, image=logo, text="").pack(pady=(20, 4))
        ctk.CTkLabel(sidebar, text="ONCLICK", font=T.font(22, True), text_color="#ffffff").pack()
        ctk.CTkLabel(sidebar, text="Sintéticas a un click", font=T.font(11), text_color=T.GOLD).pack(pady=(2, 18))

        info = ctk.CTkFrame(sidebar, fg_color="#314d43", corner_radius=12)
        info.pack(fill="x", padx=14, pady=(0, 20))
        ctk.CTkLabel(info, text=f"{self.user['name']} {self.user['apellido']}",
                     font=T.font(13, True), text_color="#ffffff", anchor="w").pack(fill="x", padx=12, pady=(10, 0))
        ctk.CTkLabel(info, text=self.user["role"], font=T.font(11),
                     text_color=T.GOLD, anchor="w").pack(fill="x", padx=12, pady=(2, 10))

        for key, label in self.nav_items:
            btn = ctk.CTkButton(
                sidebar, text=label, anchor="w", height=40, corner_radius=10,
                font=T.font(13, True), fg_color="transparent", hover_color="#314d43",
                text_color="#e6eeea", command=lambda k=key: self.navigate(k),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = btn

        ctk.CTkButton(
            sidebar, text="Cerrar Sesión", height=38, corner_radius=999,
            font=T.font(12, True), fg_color=T.BRAND, border_color="#ffffff",
            border_width=2, hover_color="#314d43", text_color="#ffffff",
            command=self._logout,
        ).pack(side="bottom", fill="x", padx=18, pady=18)

        main = ctk.CTkFrame(self, fg_color=T.BG, corner_radius=0)
        main.pack(side="right", fill="both", expand=True)

        topbar = ctk.CTkFrame(main, fg_color=T.WHITE, height=66, corner_radius=0, border_width=1, border_color=T.BORDER)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)
        self.page_title = ctk.CTkLabel(topbar, text="", font=T.font(20, True), text_color=T.BRAND, anchor="w")
        self.page_title.pack(side="left", padx=28)
        self.conn_label = ctk.CTkLabel(topbar, text="Aiven MySQL · SSL", font=T.font(11), text_color=T.MUTED)
        self.conn_label.pack(side="right", padx=24)
        ctk.CTkButton(
            topbar, text="Actualizar", width=100, height=30, corner_radius=999,
            font=T.font(12, True), fg_color=T.BRAND_SOFT, hover_color=T.GOLD_SOFT,
            text_color=T.BRAND, command=self.refresh_current,
        ).pack(side="right", padx=6)

        self.content = ctk.CTkFrame(main, fg_color=T.BG, corner_radius=0)
        self.content.pack(fill="both", expand=True, padx=22, pady=18)
        self.after(200, self._check_connection)

    def _check_connection(self) -> None:
        try:
            info = test_connection()
            self.conn_label.configure(text=f"Conectado · {info['database_name']} · SSL REQUIRED", text_color=T.SUCCESS)
        except DatabaseError:
            self.conn_label.configure(text="Sin conexión a la base de datos", text_color=T.DANGER)

    def navigate(self, key: str) -> None:
        if key not in self.views:
            return
        if self.current_key:
            self.views[self.current_key].pack_forget()
        self.current_key = key
        for nav_key, btn in self.nav_buttons.items():
            btn.configure(fg_color=T.BRAND_HOVER if nav_key == key else "transparent",
                          text_color="#ffffff" if nav_key == key else "#e6eeea")
        label = dict(self.nav_items)[key]
        self.page_title.configure(text=("Panel Administrativo · " if self.is_admin else "Portal Cliente · ") + label)
        view = self.views[key]
        view.pack(fill="both", expand=True)
        try:
            view.refresh()
        except Exception as exc:
            show_error("Error", f"No se pudo cargar la vista: {exc}")

    def select_centro(self, centro_id: int) -> None:
        if not self.is_admin:
            self.views["canchas"].pending_centro_id = centro_id
        self.navigate("canchas")

    def select_cancha(self, cancha_id: int) -> None:
        if not self.is_admin:
            self.views["reservar"].preselect(cancha_id)
        else:
            self.navigate("reservas")

    def refresh_current(self) -> None:
        if self.current_key:
            self.views[self.current_key].refresh()
        self._check_connection()

    def _logout(self) -> None:
        self.destroy()
        login = self.login_factory()
        login.mainloop()
