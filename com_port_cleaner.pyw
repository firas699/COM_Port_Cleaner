"""Startpunkt des COM-Port-Cleaners.

Starten:  Doppelklick auf com_port_cleaner.pyw (ohne Konsolenfenster)
     oder:  python com_port_cleaner.pyw

Benötigt nur die Python-Standardbibliothek (keine pip-Pakete).

Diese Datei darf auch allein liegen (z. B. als Kopie auf dem Desktop). Das
Paket ``com_cleaner`` wird dann in dieser Reihenfolge gesucht:

1. Ordner aus der Umgebungsvariable ``COM_PORT_CLEANER_HOME``
2. Ordner, in dem diese Datei liegt
3. ``PROJEKT_ORDNER`` (unten fest eingetragen – bei Umzug des Projekts anpassen)

Jeder Startfehler landet in ``%LOCALAPPDATA%\\COM-Port-Cleaner\\com_port_cleaner.log``,
weil eine .pyw-Datei keine Konsole hat.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP_NAME = "COM-Port-Cleaner"
PAKET = "com_cleaner"

# Fest eingetragener Projektordner (für Kopien des Starters außerhalb des Projekts).
PROJEKT_ORDNER = Path(r"C:\Users\Benfraj\Downloads\COM_Port_Cleaner")

log = logging.getLogger("starter")


# ---------------------------------------------------------------- Protokoll
def _log_ordner() -> Path:
    """Gleicher Ordner wie ``com_cleaner.system.data_dir()`` – ohne das Paket zu brauchen."""
    for basis in (os.environ.get("LOCALAPPDATA"), str(Path.home()), tempfile.gettempdir()):
        if not basis:
            continue
        ordner = Path(basis) / APP_NAME
        try:
            ordner.mkdir(parents=True, exist_ok=True)
            return ordner
        except OSError:
            continue
    return Path(tempfile.gettempdir())


def _protokoll_einrichten() -> Path:
    """Richtet die Logdatei als Allererstes ein, damit auch Importfehler protokolliert werden."""
    datei = _log_ordner() / "com_port_cleaner.log"
    try:
        handler: logging.Handler = RotatingFileHandler(
            datei, maxBytes=500_000, backupCount=2, encoding="utf-8")
    except OSError:
        handler = logging.NullHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    return datei


def _ausnahmen_protokollieren() -> None:
    """Unbehandelte Fehler (auch in Threads und Tk-Callbacks) ins Log schreiben –
    unter pythonw.exe gäbe es sonst keine Spur davon."""
    def haupt(typ, wert, tb):
        log.critical("Unbehandelter Fehler:\n%s", "".join(traceback.format_exception(typ, wert, tb)))

    def thread(args):
        log.critical("Unbehandelter Fehler im Thread %s:\n%s", args.thread and args.thread.name,
                     "".join(traceback.format_exception(args.exc_type, args.exc_value,
                                                        args.exc_traceback)))

    def tk_callback(_self, typ, wert, tb):
        log.error("Fehler in der Oberfläche:\n%s", "".join(traceback.format_exception(typ, wert, tb)))

    import threading
    import tkinter

    sys.excepthook = haupt
    threading.excepthook = thread
    tkinter.Tk.report_callback_exception = tk_callback


def _fehler_anzeigen(text: str) -> None:
    """Ohne Konsole wären Fehler sonst unsichtbar."""
    try:
        import tkinter
        from tkinter import messagebox

        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, text)
        root.destroy()
    except Exception:  # noqa: BLE001 – Anzeige ist nur Zugabe, das Log hat den Fehler
        log.exception("Fehlermeldung konnte nicht angezeigt werden")


# ---------------------------------------------------------------- Paket finden
def _kandidaten() -> list[Path]:
    liste = []
    umgebung = os.environ.get("COM_PORT_CLEANER_HOME")
    if umgebung:
        liste.append(Path(umgebung))
    liste.append(Path(__file__).resolve().parent)
    liste.append(PROJEKT_ORDNER)
    # Doppelte Einträge entfernen, Reihenfolge behalten
    return list(dict.fromkeys(liste))


def _projekt_finden() -> Path | None:
    for ordner in _kandidaten():
        if (ordner / PAKET / "__init__.py").is_file():
            return ordner
    return None


# ---------------------------------------------------------------- Start
def main() -> None:
    logdatei = _protokoll_einrichten()
    _ausnahmen_protokollieren()
    log.info("Starter: %s (Python %s, %s)", Path(__file__).resolve(),
             sys.version.split()[0], sys.executable)

    if sys.platform != "win32":
        log.error("Kein Windows: %s", sys.platform)
        _fehler_anzeigen("Dieses Programm läuft nur unter Windows.")
        return
    if sys.version_info < (3, 10):
        log.error("Python zu alt: %s", sys.version)
        _fehler_anzeigen("Python 3.10 oder neuer wird benötigt.")
        return

    projekt = _projekt_finden()
    if projekt is None:
        gesucht = "\n".join(f"  • {p}" for p in _kandidaten())
        log.error("Paket '%s' nicht gefunden. Gesucht in:\n%s", PAKET, gesucht)
        _fehler_anzeigen(
            f"Der Programmordner „{PAKET}“ wurde nicht gefunden.\n\nGesucht in:\n{gesucht}\n\n"
            "Abhilfe: In dieser Datei PROJEKT_ORDNER anpassen, die Umgebungsvariable "
            "COM_PORT_CLEANER_HOME setzen oder statt einer Kopie eine Verknüpfung "
            f"auf den Desktop legen.\n\nProtokoll:\n{logdatei}"
        )
        return
    sys.path.insert(0, str(projekt))
    log.info("Projektordner: %s", projekt)

    try:
        from com_cleaner import system
        from com_cleaner.gui import App
    except Exception as exc:  # noqa: BLE001 – Importfehler sichtbar machen
        log.exception("Programm konnte nicht geladen werden")
        _fehler_anzeigen(f"Programm konnte nicht geladen werden:\n{exc}\n\nProtokoll:\n{logdatei}")
        return

    system.enable_dpi_awareness()
    log.info("Start (Admin: %s)", system.is_admin())

    try:
        App(Path(__file__).resolve()).mainloop()
    except Exception as exc:  # noqa: BLE001 – letzte Rettung, sonst stirbt die App stumm
        log.exception("Unerwarteter Fehler")
        _fehler_anzeigen(f"Unerwarteter Fehler:\n{exc}\n\nDetails im Protokoll:\n{logdatei}")


if __name__ == "__main__":
    main()
