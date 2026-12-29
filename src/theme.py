from __future__ import annotations

import customtkinter as ctk

BRAND = "#3b5d50"
BRAND_HOVER = "#314d43"
BRAND_ACTIVE = "#284037"
BRAND_SOFT = "#e7efec"
GOLD = "#f9bf29"
GOLD_SOFT = "#fff6dc"
BG = "#f3f5f4"
WHITE = "#ffffff"
TEXT = "#1f2d28"
MUTED = "#667a72"
BORDER = "#dce5e1"
DANGER = "#c62828"
DANGER_SOFT = "#fdeaea"
SUCCESS = "#2e7d32"
SUCCESS_SOFT = "#e7f4e8"
WARNING = "#b26a00"
WARNING_SOFT = "#fff3dc"
INFO = "#1e6fa8"
INFO_SOFT = "#e6f2fa"

FONT_FAMILY = "Segoe UI"


def font(size: int = 14, bold: bool = False) -> tuple[str, int, str]:
    return (FONT_FAMILY, size, "bold" if bold else "normal")


def configure_appearance() -> None:
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("green")


def status_style(value: str | None) -> tuple[str, str]:
    raw = str(value or "").lower()
    if raw in ("confirmada", "pagado", "activo", "activa", "disponible", "administrador"):
        return SUCCESS_SOFT, SUCCESS
    if raw in ("cancelada", "reembolsado", "inactivo", "inactiva", "mantenimiento", "reservado", "ocupado"):
        return DANGER_SOFT, DANGER
    if raw in ("pendiente", "pasado", "usuario"):
        return WARNING_SOFT, WARNING
    return BRAND_SOFT, BRAND
