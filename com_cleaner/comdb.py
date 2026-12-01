"""Lesen und Neuaufbauen der COM-Nummern-Datenbank (``ComDB``).

Windows merkt sich vergebene COM-Nummern in einer Bitmaske:
``HKLM\\SYSTEM\\CurrentControlSet\\Control\\COM Name Arbiter\\ComDB``.
Bit 0 von Byte 0 steht für COM1, Bit 1 für COM2 … Bit 7 von Byte 31 für COM256.

Statt die Maske komplett zu löschen (dann könnten zwei Geräte dieselbe Nummer
bekommen), baut dieses Modul sie aus den *noch vorhandenen* Ports neu auf und
legt vorher eine .reg-Sicherung an, mit der sich der alte Zustand per
Doppelklick wiederherstellen lässt.
"""

from __future__ import annotations

import winreg
from datetime import datetime
from pathlib import Path
from typing import Iterable

COMDB_KEY = r"SYSTEM\CurrentControlSet\Control\COM Name Arbiter"
COMDB_VALUE = "ComDB"
MIN_LENGTH = 32  # 32 Bytes = COM1 … COM256


def reserved_numbers(db: bytes) -> set[int]:
    """Alle in der Bitmaske reservierten COM-Nummern."""
    return {
        byte_index * 8 + bit + 1
        for byte_index, byte in enumerate(db)
        for bit in range(8)
        if byte & (1 << bit)
    }


def build_comdb(numbers: Iterable[int], length: int = MIN_LENGTH) -> bytes:
    """Bitmaske, in der genau die angegebenen COM-Nummern reserviert sind."""
    numbers = sorted({n for n in numbers if n >= 1})
    needed = (numbers[-1] - 1) // 8 + 1 if numbers else 0
    data = bytearray(max(length, MIN_LENGTH, needed))
    for n in numbers:
        data[(n - 1) // 8] |= 1 << ((n - 1) % 8)
    return bytes(data)


def read_comdb() -> bytes:
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, COMDB_KEY) as key:
        value, value_type = winreg.QueryValueEx(key, COMDB_VALUE)
    if value_type != winreg.REG_BINARY:
        raise ValueError(f"ComDB hat einen unerwarteten Typ ({value_type}).")
    return bytes(value)


def write_comdb(data: bytes) -> None:
    """Schreibt die Bitmaske. Benötigt Adminrechte."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, COMDB_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, COMDB_VALUE, 0, winreg.REG_BINARY, data)


def to_reg_file(data: bytes) -> str:
    """Inhalt einer .reg-Datei, die ``data`` als ComDB wiederherstellt."""
    hex_bytes = ",".join(f"{b:02x}" for b in data)
    return (
        "Windows Registry Editor Version 5.00\r\n\r\n"
        f"[HKEY_LOCAL_MACHINE\\{COMDB_KEY}]\r\n"
        f'"{COMDB_VALUE}"=hex:{hex_bytes}\r\n'
    )


def backup_comdb(data: bytes, folder: Path) -> Path:
    """Speichert ``data`` als .reg-Datei (UTF-16 mit BOM, wie regedit sie erwartet)."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"ComDB_Sicherung_{datetime.now():%Y-%m-%d_%H-%M-%S}.reg"
    # newline="" verhindert, dass aus "\r\n" ein "\r\r\n" wird.
    path.write_text(to_reg_file(data), encoding="utf-16", newline="")
    return path


def format_numbers(numbers: Iterable[int]) -> str:
    """``[1, 3, 12]`` -> ``"COM1, COM3, COM12"``."""
    numbers = sorted(numbers)
    return ", ".join(f"COM{n}" for n in numbers) if numbers else "–"
