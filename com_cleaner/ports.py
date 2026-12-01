"""COM-Ports auflisten und Geister-Ports entfernen.

Ein *Geister-Port* ist ein serielles Gerät, das Windows noch kennt, das aber
nicht mehr angeschlossen ist (``Present = False``). Seine COM-Nummer bleibt
reserviert, deshalb bekommen neue Adapter immer höhere Nummern.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import winreg
from dataclasses import dataclass

_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_COM_RE = re.compile(r"\b(COM\d+)\b", re.IGNORECASE)

_PS_LIST_PORTS = (
    "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
    "@(Get-PnpDevice -Class Ports -ErrorAction SilentlyContinue | "
    "Select-Object InstanceId, FriendlyName, Present, Status, Manufacturer) "
    "| ConvertTo-Json -Compress"
)


class PortError(RuntimeError):
    """Fehler beim Abfragen oder Entfernen von Geräten."""


@dataclass(frozen=True)
class ComPort:
    instance_id: str
    name: str
    port_name: str | None
    present: bool
    status: str
    manufacturer: str

    @property
    def is_ghost(self) -> bool:
        return not self.present

    @property
    def number(self) -> int | None:
        """COM-Nummer als Zahl (``COM12`` -> 12), sonst ``None``."""
        if self.port_name and self.port_name.upper().startswith("COM"):
            digits = self.port_name[3:]
            return int(digits) if digits.isdigit() else None
        return None


def _run(args: list[str], encoding: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding=encoding,
        errors="replace",
        timeout=timeout,
        creationflags=_CREATE_NO_WINDOW,
    )


def _port_name_from_registry(instance_id: str) -> str | None:
    path = rf"SYSTEM\CurrentControlSet\Enum\{instance_id}\Device Parameters"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            value, _ = winreg.QueryValueEx(key, "PortName")
            return str(value)
    except OSError:
        return None


def parse_pnp_json(text: str, port_name_lookup=_port_name_from_registry) -> list[ComPort]:
    """Wandelt die JSON-Ausgabe von ``Get-PnpDevice`` in ``ComPort``-Objekte um."""
    text = text.strip()
    if not text:
        return []
    data = json.loads(text)
    if isinstance(data, dict):  # PowerShell liefert bei genau einem Gerät kein Array
        data = [data]

    ports = []
    for item in data:
        instance_id = item.get("InstanceId") or ""
        name = item.get("FriendlyName") or instance_id
        port_name = port_name_lookup(instance_id)
        if not port_name:
            match = _COM_RE.search(name)
            port_name = match.group(1).upper() if match else None
        ports.append(ComPort(
            instance_id=instance_id,
            name=name,
            port_name=port_name,
            present=bool(item.get("Present")),
            status=item.get("Status") or "",
            manufacturer=item.get("Manufacturer") or "",
        ))
    ports.sort(key=lambda p: (p.number is None, p.number or 0, p.name.lower()))
    return ports


def list_ports() -> list[ComPort]:
    """Alle COM-Ports (angeschlossen und Geister) – benötigt keine Adminrechte."""
    try:
        result = _run(
            ["powershell.exe", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", _PS_LIST_PORTS],
            encoding="utf-8",
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PortError(f"PowerShell konnte nicht ausgeführt werden: {exc}") from exc
    if result.returncode != 0:
        raise PortError(result.stderr.strip() or f"PowerShell-Fehlercode {result.returncode}")
    try:
        return parse_pnp_json(result.stdout)
    except json.JSONDecodeError as exc:
        raise PortError(f"Unerwartete Ausgabe von Get-PnpDevice: {exc}") from exc


def active_port_names() -> set[str]:
    """COM-Namen, die gerade von einem Treiber belegt sind (auch außerhalb der Klasse *Ports*,
    z. B. Modems oder Bluetooth)."""
    names: set[str] = set()
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            index = 0
            while True:
                try:
                    _, value, _ = winreg.EnumValue(key, index)
                except OSError:
                    break
                names.add(str(value).upper())
                index += 1
    except OSError:
        pass
    return names


def remove_device(instance_id: str) -> tuple[bool, str]:
    """Entfernt ein Gerät mit ``pnputil /remove-device``. Benötigt Adminrechte.

    Gibt ``(erfolgreich, Ausgabe)`` zurück.
    """
    try:
        result = _run(["pnputil.exe", "/remove-device", instance_id], encoding="oem")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    output = (result.stdout + result.stderr).strip()
    return result.returncode == 0, output
