from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import customtkinter as ctk
from PIL import Image

from . import auth, services, theme as T
from .config import logo_path
from .db import DatabaseError, test_connection
from .ui_utils import (Modal, form_entry, form_label, muted_label,
                       outline_button, primary_button, show_error, show_info)

LOGO_PATH = logo_path()


class RegisterModal(Modal):
    def __init__(self, master: Any, on_registered: Callable[[dict[str, Any]], None]) -> None:
        super().__init__(master, "Crear cuenta Onclick", 540, 720)
        self.on_registered = on_registered
        self.municipios: list[dict[str, Any]] = []
        self.municipio_options: list[str] = []

        form_label(self.body, "Nombre *").pack(anchor="w", pady=(4, 2))
        self.name = form_entry(self.body, "Nombre")
        self.name.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Segundo nombre").pack(anchor="w", pady=(0, 2))
        self.senombre = form_entry(self.body, "Opcional")
        self.senombre.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Apellido *").pack(anchor="w", pady=(0, 2))
        self.apellido = form_entry(self.body, "Apellido")
        self.apellido.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Segundo apellido").pack(anchor="w", pady=(0, 2))
        self.seapellido = form_entry(self.body, "Opcional")
        self.seapellido.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Teléfono *").pack(anchor="w", pady=(0, 2))
        self.telefono = form_entry(self.body, "3000000000")
        self.telefono.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Dirección *").pack(anchor="w", pady=(0, 2))
        self.direccion = form_entry(self.body, "Dirección de residencia")
        self.direccion.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Municipio *").pack(anchor="w", pady=(0, 2))
        self.municipio = ctk.CTkComboBox(
            self.body, values=["Cargando municipios..."], width=480, height=38,
            font=T.font(13), fg_color=T.WHITE, border_color=T.BORDER,
            button_color=T.BRAND, button_hover_color=T.BRAND_HOVER,
            dropdown_fg_color=T.WHITE, dropdown_text_color=T.TEXT, text_color=T.TEXT,
        )
        self.municipio.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Correo electrónico *").pack(anchor="w", pady=(0, 2))
        self.email = form_entry(self.body, "correo@ejemplo.com")
        self.email.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Contraseña * (mín. 8, mayúscula, minúscula y número)").pack(anchor="w", pady=(0, 2))
        self.password = form_entry(self.body, "Contraseña", show="•")
        self.password.pack(fill="x", pady=(0, 8))
        form_label(self.body, "Confirmar contraseña *").pack(anchor="w", pady=(0, 2))
        self.password2 = form_entry(self.body, "Repite la contraseña", show="•")
        self.password2.pack(fill="x", pady=(0, 14))

        primary_button(self.body, "Registrarme", self._submit, 480, 42).pack(pady=(0, 10))
        self.load_municipios()

    def load_municipios(self) -> None:
        try:
            self.municipios = services.get_municipios()
        except services.ServiceError as exc:
            show_error("Error de conexión", str(exc))
            return
        self.municipio_options = [
            f"{m['nombre']} ({m['departamento'] or 'N/A'})" for m in self.municipios
        ]
        self.municipio.configure(values=self.municipio_options)
        if self.municipio_options:
            self.municipio.set(self.municipio_options[0])

    def _submit(self) -> None:
        if not all([self.name.get().strip(), self.apellido.get().strip(), self.telefono.get().strip(),
                    self.direccion.get().strip(), self.email.get().strip(), self.password.get()]):
            show_error("Registro", "Completa todos los campos obligatorios (*).")
            return
        selected = self.municipio.get()
        match = next((m for m, label in zip(self.municipios, self.municipio_options) if label == selected), None)
        if not match:
            show_error("Registro", "Selecciona un municipio válido de la lista.")
            return
        try:
            user = auth.register_user({
                "name": self.name.get(),
                "senombre": self.senombre.get(),
                "apellido": self.apellido.get(),
                "seapellido": self.seapellido.get(),
                "telefono": self.telefono.get(),
                "direccion": self.direccion.get(),
                "municipio_id": match["id"],
                "email": self.email.get(),
                "password": self.password.get(),
                "password_confirmation": self.password2.get(),
            })
        except auth.AuthError as exc:
            show_error("Registro", str(exc))
            return
        show_info("Registro exitoso", "Tu cuenta fue creada en la misma base de datos de Onclick. Ya puedes iniciar sesión.")
        self.destroy()
        self.on_registered(user)


class LoginView(ctk.CTk):
    def __init__(self, on_success: Callable[[dict[str, Any]], None]) -> None:
        super().__init__()
        self.on_success = on_success
        self.title("Onclick | Iniciar Sesión")
        self.geometry("940x600")
        self.minsize(860, 560)
        self.configure(fg_color=T.WHITE)
        self.resizable(False, False)

        left = ctk.CTkFrame(self, fg_color=T.BRAND, corner_radius=0, width=400)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        if LOGO_PATH.exists():
            with Image.open(LOGO_PATH) as img:
                logo_img = img.convert("RGBA").copy()
            logo = ctk.CTkImage(light_image=logo_img, dark_image=logo_img, size=(150, 150))
            ctk.CTkLabel(left, image=logo, text="").pack(pady=(70, 10))
        else:
            ctk.CTkLabel(left, text="ONCLICK", font=T.font(40, True), text_color="#ffffff").pack(pady=(80, 10))
        ctk.CTkLabel(left, text="ONCLICK", font=T.font(32, True), text_color="#ffffff").pack()
        ctk.CTkLabel(left, text='"Sintéticas a un click"', font=T.font(16), text_color=T.GOLD).pack(pady=(6, 30))
        ctk.CTkLabel(left, text="Fácil y seguro\nSincronizado en Web, Escritorio y Móvil",
                     font=T.font(14), text_color="#e4eee9", justify="left").pack(padx=40)
        ctk.CTkLabel(left, text="Reservas de canchas en tiempo real",
                     font=T.font(12), text_color="#c7d8d1").pack(side="bottom", pady=30)

        right = ctk.CTkFrame(self, fg_color=T.WHITE, corner_radius=0)
        right.pack(side="right", fill="both", expand=True)
        inner = ctk.CTkFrame(right, fg_color=T.WHITE)
        inner.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(inner, text="Bienvenido", font=T.font(28, True), text_color=T.TEXT, anchor="w").pack(anchor="w")
        muted_label(inner, "Inicia sesión con tu cuenta de Onclick", 13).pack(anchor="w", pady=(4, 24))

        form_label(inner, "Correo electrónico").pack(anchor="w", pady=(0, 4))
        self.email = form_entry(inner, "correo@ejemplo.com", width=360)
        self.email.pack(pady=(0, 14))

        form_label(inner, "Contraseña").pack(anchor="w", pady=(0, 4))
        self.password = form_entry(inner, "Contraseña", show="•", width=360)
        self.password.pack(pady=(0, 8))
        self.password.bind("<Return>", lambda _e: self._login())

        primary_button(inner, "Iniciar Sesión", self._login, 360, 42).pack(pady=(16, 14))
        outline_button(inner, "Crear cuenta", self._open_register, 360, 40).pack()

        self.status = muted_label(inner, "Verificando conexión con la base de datos...", 11)
        self.status.pack(pady=(26, 0))
        self.after(50, self._check_connection)

    def _check_connection(self) -> None:
        try:
            info = test_connection()
            self.status.configure(
                text=f"Conectado a {info['database_name']} · MySQL {info['version']} (SSL REQUIRED)",
                text_color=T.SUCCESS,
            )
        except DatabaseError as exc:
            self.status.configure(text=f"Sin conexión: {exc}", text_color=T.DANGER)

    def _open_register(self) -> None:
        RegisterModal(self, self._on_registered)

    def _on_registered(self, user: dict[str, Any]) -> None:
        self.email.delete(0, "end")
        self.email.insert(0, user["email"])
        self.password.delete(0, "end")

    def _login(self) -> None:
        email, password = self.email.get().strip(), self.password.get()
        if not email or not password:
            show_error("Iniciar sesión", "Ingresa tu correo electrónico y contraseña.")
            return
        try:
            user = auth.authenticate(email, password)
        except (auth.AuthError, DatabaseError) as exc:
            show_error("Iniciar sesión", str(exc))
            return
        self.password.delete(0, "end")
        self.destroy()
        self.on_success(user)
