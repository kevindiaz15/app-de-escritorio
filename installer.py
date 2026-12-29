from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import customtkinter as ctk
from tkinter import messagebox


def resource_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def desktop_path() -> Path:
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
        capture_output=True, text=True, check=True,
    )
    return Path(result.stdout.strip())


def create_shortcut(target: Path, workdir: Path) -> None:
    link = desktop_path() / "Onclick.lnk"
    ps = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('" + str(link) + "');"
        "$s.TargetPath='" + str(target) + "';"
        "$s.WorkingDirectory='" + str(workdir) + "';"
        "$s.Description='Onclick - Reservas de Canchas Sinteticas';"
        "$s.Save()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)


def install() -> tuple[Path, str]:
    src = resource_dir()
    app_src = src / "Onclick.exe"
    env_src = src / ".env"
    if not app_src.exists():
        fallback = Path(__file__).resolve().parent / "dist" / "Onclick.exe"
        if fallback.exists():
            app_src = fallback
            env_src = Path(__file__).resolve().parent / ".env"
    if not app_src.exists():
        raise FileNotFoundError("No se encontró Onclick.exe para instalar.")
    if not env_src.exists():
        raise FileNotFoundError("No se encontró el archivo .env con la configuración de la base de datos.")

    target_dir = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Onclick"
    target_dir.mkdir(parents=True, exist_ok=True)
    app_dst = target_dir / "Onclick.exe"
    shutil.copy2(app_src, app_dst)
    shutil.copy2(env_src, target_dir / ".env")
    shortcut = desktop_path() / "Onclick.lnk"
    if not shortcut.exists():
        create_shortcut(app_dst, target_dir)
    return app_dst, str(target_dir)


class InstallerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Instalador Onclick")
        self.geometry("440x260")
        self.resizable(False, False)
        self.configure(fg_color="#f3f5f4")
        ctk.CTkLabel(self, text="ONCLICK", font=("Segoe UI", 28, "bold"),
                     text_color="#3b5d50").pack(pady=(28, 4))
        ctk.CTkLabel(self, text="Sintéticas a un click", font=("Segoe UI", 14),
                     text_color="#f9bf29").pack()
        ctk.CTkLabel(self, text="Instalar aplicación de escritorio y acceso directo",
                     font=("Segoe UI", 12), text_color="#667a72").pack(pady=(16, 20))
        self.status = ctk.CTkLabel(self, text="", font=("Segoe UI", 12), text_color="#667a72")
        self.status.pack(pady=(0, 10))
        ctk.CTkButton(self, text="Instalar", command=self._run, width=220, height=40,
                      font=("Segoe UI", 14, "bold"), fg_color="#3b5d50",
                      hover_color="#314d43", text_color="#ffffff", corner_radius=999).pack()

    def _run(self) -> None:
        try:
            app_dst, folder = install()
        except (FileNotFoundError, FileExistsError, OSError) as exc:
            messagebox.showerror("Instalación", str(exc))
            return
        if messagebox.askyesno(
            "Instalación completada",
            f"Onclick se instaló en:\n{folder}\nSe creó un acceso directo en el Escritorio.\n\n¿Deseas abrir la aplicación ahora?",
        ):
            subprocess.Popen([str(app_dst)], cwd=str(app_dst.parent))
        self.destroy()


if __name__ == "__main__":
    ctk.set_appearance_mode("light")
    InstallerApp().mainloop()
