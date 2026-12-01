# COM_Port_Cleaner

Windows-Werkzeug mit grafischer Oberfläche, das **verwaiste COM-Ports („Geister-Ports“)** findet,
entfernt und ihre **COM-Nummern wieder freigibt**.

Jeder USB-Seriell-Adapter (Arduino, FTDI, Prolific …) bekommt beim ersten Anstecken eine eigene
COM-Nummer. Windows behält diese Nummer, auch wenn das Gerät längst weg ist. Mit der Zeit landen neue
Geräte deshalb bei COM14, COM23 … – und alte Programme, die nur COM1–COM9 kennen, finden sie nicht mehr.

## Funktionen

- **Übersicht** aller COM-Ports: angeschlossen (grün) oder Geist (grau), mit Gerätename, Hersteller
  und Geräteinstanz-ID.
- **Geister-Ports entfernen** – einzeln, mehrere oder alle auf einmal (`pnputil /remove-device`).
  Angeschlossene Ports werden aus Sicherheitsgründen nie entfernt.
- **COM-Nummern freigeben** – die COM-Nummern-Datenbank (`ComDB`) wird **gezielt** neu aufgebaut:
  - Nummern von Ports, die es noch gibt (angeschlossen *oder* noch nicht entfernt), bleiben reserviert.
  - Auch belegte Nummern anderer Geräte (z. B. Modems, Bluetooth) bleiben reserviert.
  - Vorher wird automatisch eine **.reg-Sicherung** angelegt – Doppelklick darauf stellt den alten Zustand wieder her.
- **Ohne Adminrechte** startet das Programm im Nur-Ansicht-Modus; ein Knopf startet es per UAC-Abfrage als Administrator neu.
- Arbeitet im Hintergrund, das Fenster friert nicht ein. Protokoll im Fenster und in einer Logdatei.
- Kein Konsolenfenster, keine pip-Pakete – nur die Python-Standardbibliothek.

> **Warum nicht einfach `ComDB` auf 0 setzen?** Dann gelten *alle* Nummern als frei – auch die von
> Geräten, die gerade angeschlossen sind. Ein neu angestecktes Gerät kann dann dieselbe Nummer bekommen
> wie ein vorhandenes, und beide funktionieren nicht mehr richtig. Dieses Werkzeug gibt nur Nummern frei,
> die wirklich niemand mehr benutzt.

## Voraussetzungen

- Windows 10 (Version 2004 oder neuer) oder Windows 11
- Python 3.10+ von [python.org](https://www.python.org/downloads/) (nicht das MSYS2/MinGW-Python aus Git Bash)
- Für Entfernen und Freigeben: Administratorrechte

Es müssen **keine Pakete installiert** werden.

## Starten

**Doppelklick auf `com_port_cleaner.pyw`** – es öffnet sich ein Fenster ohne Konsole.

Aus dem Terminal:

```powershell
py com_port_cleaner.pyw
```

### Starter auf dem Desktop

Am saubersten ist eine **Verknüpfung**: Rechtsklick auf `com_port_cleaner.pyw` →
*Senden an* → *Desktop (Verknüpfung erstellen)*.

Eine **Kopie** von `com_port_cleaner.pyw` funktioniert ebenfalls. Der Starter sucht den
Ordner `com_cleaner` in dieser Reihenfolge:

1. Ordner aus der Umgebungsvariable `COM_PORT_CLEANER_HOME`
2. Ordner, in dem der Starter liegt
3. `PROJEKT_ORDNER` – oben in `com_port_cleaner.pyw` fest eingetragen; nach einem Umzug des
   Projekts dort anpassen

Wird der Ordner nicht gefunden, zeigt der Starter an, wo er gesucht hat.

## Bedienung

1. Nach dem Start werden alle COM-Ports aufgelistet. Für Änderungen oben auf
   **Als Administrator neu starten** klicken.
2. **Alle Geister auswählen** (oder einzelne Zeilen mit Strg/Umschalt anklicken).
3. **Ausgewählte entfernen** – Sicherheitsabfrage bestätigen.
4. Das Programm bietet danach an, die **COM-Nummern freizugeben**. Das geht auch jederzeit
   über **COM-Nummern freigeben…**.
5. Neu angesteckte Geräte bekommen jetzt wieder die kleinste freie Nummer.

| Taste | Aktion |
|---|---|
| `F5` | Liste aktualisieren |
| `Entf` | Ausgewählte Geister-Ports entfernen |
| `Strg+A` | Alle Zeilen auswählen |
| Rechtsklick | Geräteinstanz-ID kopieren / entfernen |

Ein entferntes Gerät wird beim nächsten Anstecken von Windows automatisch neu installiert.

## Dateien des Programms

Protokoll und Sicherungen liegen in `%LOCALAPPDATA%\COM-Port-Cleaner\`:

- `com_port_cleaner.log` – Protokoll aller Aktionen **und aller Startfehler** (eine `.pyw` hat
  keine Konsole – wenn das Fenster nicht erscheint, steht der Grund hier)
- `Sicherungen\ComDB_Sicherung_<Datum>.reg` – Stand der `ComDB` vor jeder Änderung

## Was intern passiert

Das Programm macht dasselbe wie diese PowerShell-Befehle, nur sicherer:

```powershell
# Geister-Ports anzeigen
Get-PnpDevice -Class Ports | Where-Object { -not $_.Present }

# Einen Geister-Port entfernen (als Administrator)
pnputil /remove-device "<Geräteinstanz-ID>"
```

Die `ComDB` (`HKLM\SYSTEM\CurrentControlSet\Control\COM Name Arbiter`) ist eine Bitmaske:
Bit 0 von Byte 0 = COM1, Bit 1 = COM2 … Bit 7 von Byte 31 = COM256.

## Tests

```powershell
py -m unittest discover -s tests -t .
```

## Projektstruktur

```
COM_Port_Cleaner/
├── com_port_cleaner.pyw   # Startpunkt (Doppelklick, ohne Konsole)
├── com_cleaner/
│   ├── __init__.py
│   ├── gui.py             # Oberfläche (Tkinter/ttk)
│   ├── ports.py           # COM-Ports auflisten, Geister-Ports entfernen
│   ├── comdb.py           # COM-Nummern-Datenbank lesen, neu aufbauen, sichern
│   └── system.py          # Adminrechte, UAC-Neustart, Pfade, DPI
└── tests/
    ├── test_comdb.py
    └── test_ports.py
```
