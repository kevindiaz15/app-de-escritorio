from __future__ import annotations

import sys

from src import theme
from src.db import DatabaseError
from src.login_view import LoginView
from src.shell import MainApp
from src.ui_utils import show_error


def main() -> None:
    theme.configure_appearance()
    try:
        LoginView(open_main).mainloop()
    except DatabaseError as exc:
        show_error("Onclick · Error de base de datos", str(exc))
        sys.exit(1)


def open_main(user: dict | None = None) -> None:
    if user is None:
        LoginView(open_main).mainloop()
        return
    MainApp(user, open_main).mainloop()


if __name__ == "__main__":
    main()
