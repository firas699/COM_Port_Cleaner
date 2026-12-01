"""Windows-spezifische Hilfen: Adminrechte, Neustart als Admin, Pfade, DPI."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

from . import APP_NAME


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _gui_python() -> str:
    """``pythonw.exe`` neben dem laufenden Interpreter, damit keine Konsole aufgeht."""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return str(pythonw if pythonw.exists() else exe)


def relaunch_as_admin(script: Path) -> bool:
    """Startet ``script`` über die UAC-Abfrage mit Adminrechten neu.

    Gibt ``False`` zurück, wenn der Benutzer die Abfrage abgelehnt hat.
    """
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", _gui_python(), f'"{script}"', str(script.parent), 1
    )
    return result > 32  # laut WinAPI-Doku: Werte > 32 bedeuten Erfolg


def data_dir() -> Path:
    """Ordner für Protokoll und Sicherungen (``%LOCALAPPDATA%\\COM-Port-Cleaner``)."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def enable_dpi_awareness() -> None:
    """Scharfe Schrift auf skalierten Bildschirmen (125 %, 150 % …)."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
