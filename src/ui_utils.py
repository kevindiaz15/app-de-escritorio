from __future__ import annotations

from typing import Any, Callable, Sequence

import customtkinter as ctk
from tkinter import messagebox

from . import theme as T


def show_info(title: str, message: str) -> None:
    messagebox.showinfo(title, message)


def show_error(title: str, message: str) -> None:
    messagebox.showerror(title, message)


def ask_confirm(title: str, message: str) -> bool:
    return messagebox.askyesno(title, message, icon="warning")


def primary_button(master: Any, text: str, command: Callable[[], Any], width: int = 150, height: int = 38,
                   fg_color: str = T.BRAND, hover_color: str = T.BRAND_HOVER) -> ctk.CTkButton:
    return ctk.CTkButton(
        master, text=text, command=command, width=width, height=height,
        font=T.font(13, True), fg_color=fg_color, hover_color=hover_color,
        text_color="#ffffff", corner_radius=999, border_width=0,
    )


def outline_button(master: Any, text: str, command: Callable[[], Any], width: int = 150, height: int = 38,
                   fg_color: str = T.WHITE, text_color: str = T.BRAND, border_color: str = T.BRAND) -> ctk.CTkButton:
    return ctk.CTkButton(
        master, text=text, command=command, width=width, height=height,
        font=T.font(13, True), fg_color=fg_color, text_color=text_color,
        border_color=border_color, border_width=2, corner_radius=999,
        hover_color=T.BRAND_SOFT,
    )


def danger_button(master: Any, text: str, command: Callable[[], Any], width: int = 130, height: int = 34) -> ctk.CTkButton:
    return ctk.CTkButton(
        master, text=text, command=command, width=width, height=height,
        font=T.font(12, True), fg_color=T.DANGER, hover_color="#a41f1f",
        text_color="#ffffff", corner_radius=999,
    )


def card(master: Any, **kwargs: Any) -> ctk.CTkFrame:
    return ctk.CTkFrame(
        master, fg_color=T.WHITE, corner_radius=14,
        border_width=1, border_color=T.BORDER, **kwargs,
    )


def title_label(master: Any, text: str, size: int = 22) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=text, font=T.font(size, True), text_color=T.TEXT, anchor="w")


def muted_label(master: Any, text: str, size: int = 12) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=text, font=T.font(size), text_color=T.MUTED, anchor="w")


def form_entry(master: Any, placeholder: str = "", show: str | None = None, width: int = 280,
               height: int = 38) -> ctk.CTkEntry:
    return ctk.CTkEntry(
        master, placeholder_text=placeholder, show=show, width=width, height=height,
        font=T.font(13), fg_color=T.WHITE, border_color=T.BORDER,
        border_width=1, corner_radius=10, text_color=T.TEXT,
    )


def form_label(master: Any, text: str) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=text, font=T.font(12, True), text_color=T.TEXT, anchor="w")


def form_optionmenu(master: Any, values: Sequence[str], width: int = 280,
                    height: int = 38) -> ctk.CTkOptionMenu:
    return ctk.CTkOptionMenu(
        master, values=list(values) or ["Ninguno"], width=width, height=height,
        font=T.font(13), fg_color=T.WHITE, button_color=T.BRAND,
        button_hover_color=T.BRAND_HOVER, text_color=T.TEXT,
        dropdown_fg_color=T.WHITE, dropdown_text_color=T.TEXT,
        corner_radius=10,
    )


def badge(master: Any, text: str) -> ctk.CTkLabel:
    bg, fg = T.status_style(text)
    return ctk.CTkLabel(
        master, text=text, font=T.font(11, True), text_color=fg,
        fg_color=bg, corner_radius=999, height=24, padx=10,
    )


class DataTable(ctk.CTkScrollableFrame):
    def __init__(self, master: Any, columns: Sequence[tuple[str, int]], row_height: int = 42, **kwargs: Any) -> None:
        super().__init__(master, fg_color=T.WHITE, corner_radius=12, border_width=1,
                         border_color=T.BORDER, **kwargs)
        self.columns = list(columns)
        self.row_height = row_height
        header = ctk.CTkFrame(self, fg_color=T.BRAND, corner_radius=8, height=36)
        header.pack(fill="x", padx=8, pady=(8, 4))
        header.pack_propagate(False)
        for label, width in self.columns:
            ctk.CTkLabel(header, text=label, font=T.font(12, True), text_color="#ffffff",
                         width=width, anchor="w").pack(side="left", padx=(10, 4))

    def set_rows(self, rows: Sequence[Sequence[Any]], actions: Sequence[tuple[str, Callable[[], Any]]] | None = None,
                 badge_indices: Sequence[int] = ()) -> None:
        header = self.winfo_children()[0] if self.winfo_children() else None
        for child in list(self.winfo_children()):
            if child is not header:
                child.destroy()
        if not rows:
            ctk.CTkLabel(self, text="No hay registros para mostrar.", font=T.font(13),
                         text_color=T.MUTED).pack(pady=30)
            return
        for index, row in enumerate(rows):
            bg = "#ffffff" if index % 2 == 0 else "#f8fbfa"
            line = ctk.CTkFrame(self, fg_color=bg, corner_radius=8, height=self.row_height)
            line.pack(fill="x", padx=8, pady=2)
            line.pack_propagate(False)
            for col_idx, ((_, width), value) in enumerate(zip(self.columns, row)):
                text = "" if value is None else str(value)
                if col_idx in badge_indices:
                    badge(line, text).pack(side="left", padx=(10, 4))
                else:
                    ctk.CTkLabel(line, text=text[:60], font=T.font(12),
                                 text_color=T.TEXT, width=width, anchor="w").pack(side="left", padx=(10, 4))
            if actions:
                action_box = ctk.CTkFrame(line, fg_color="transparent")
                action_box.pack(side="right", padx=8)
                for label, command in actions:
                    ctk.CTkButton(
                        action_box, text=label, command=command, width=76, height=26,
                        font=T.font(11, True), fg_color=T.BRAND_SOFT, hover_color=T.GOLD_SOFT,
                        text_color=T.BRAND, corner_radius=999,
                    ).pack(side="left", padx=3)


class Modal(ctk.CTkToplevel):
    def __init__(self, master: Any, title: str, width: int = 480, height: int = 520) -> None:
        super().__init__(master)
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.resizable(False, False)
        self.configure(fg_color=T.BG)
        self.transient(master)
        self.lift()
        self.after(100, self.grab_set)
        header = ctk.CTkFrame(self, fg_color=T.BRAND, height=56, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)
        ctk.CTkLabel(header, text=title, font=T.font(17, True), text_color="#ffffff",
                     anchor="w").pack(side="left", padx=20)
        self.body = ctk.CTkScrollableFrame(self, fg_color=T.BG)
        self.body.pack(fill="both", expand=True, padx=18, pady=16)
