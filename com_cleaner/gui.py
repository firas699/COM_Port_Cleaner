"""Benutzeroberfläche (Tkinter/ttk) des COM-Port-Cleaners."""

from __future__ import annotations

import logging
import queue
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable

from . import APP_NAME, __version__, comdb, ports, system

log = logging.getLogger(__name__)

FARBE_GEIST = "#8a8a8a"
FARBE_AKTIV = "#1b7f3b"
FARBE_HINWEIS = "#fff4ce"


class App(tk.Tk):
    def __init__(self, script_path: Path) -> None:
        super().__init__()
        self.script_path = script_path
        self.admin = system.is_admin()
        self.ports: list[ports.ComPort] = []
        self._aufgaben: queue.Queue = queue.Queue()
        self._beschaeftigt = False

        self.title(f"{APP_NAME} {__version__}" + ("  [Administrator]" if self.admin else ""))
        self.geometry("1000x620")
        self.minsize(780, 480)
        self._stil_einrichten()

        self.nur_geister = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Bereit.")
        self.zusammenfassung = tk.StringVar(value="")

        self._baue_oberflaeche()
        self._tastenkuerzel()
        self.after(50, self._ergebnisse_abholen)
        self.after(100, self.aktualisieren)

    # ================================================================ Aufbau
    def _stil_einrichten(self) -> None:
        stil = ttk.Style(self)
        if "vista" in stil.theme_names():
            stil.theme_use("vista")
        stil.configure("Titel.TLabel", font=("Segoe UI Semibold", 16))
        stil.configure("Untertitel.TLabel", foreground="#555")
        stil.configure("Hinweis.TFrame", background=FARBE_HINWEIS)
        stil.configure("Hinweis.TLabel", background=FARBE_HINWEIS)
        stil.configure("Treeview", rowheight=26)
        stil.configure("Treeview.Heading", font=("Segoe UI Semibold", 9))

    def _baue_oberflaeche(self) -> None:
        aussen = ttk.Frame(self, padding=(16, 12))
        aussen.pack(fill="both", expand=True)

        # --- Kopf
        ttk.Label(aussen, text="COM-Port-Cleaner", style="Titel.TLabel").pack(anchor="w")
        ttk.Label(
            aussen, style="Untertitel.TLabel",
            text="Findet verwaiste (Geister-)COM-Ports, entfernt sie und gibt ihre Nummern wieder frei.",
        ).pack(anchor="w", pady=(0, 10))

        # --- Hinweis ohne Adminrechte
        if not self.admin:
            hinweis = ttk.Frame(aussen, style="Hinweis.TFrame", padding=(10, 6))
            hinweis.pack(fill="x", pady=(0, 10))
            ttk.Label(
                hinweis, style="Hinweis.TLabel",
                text="⚠  Nur-Ansicht: Zum Entfernen von Ports und Freigeben von Nummern "
                     "sind Administratorrechte nötig.",
            ).pack(side="left")
            ttk.Button(hinweis, text="Als Administrator neu starten",
                       command=self._als_admin_neu_starten).pack(side="right")

        # --- Werkzeugleiste
        leiste = ttk.Frame(aussen)
        leiste.pack(fill="x", pady=(0, 8))
        self.knopf_aktualisieren = ttk.Button(leiste, text="⟳  Aktualisieren (F5)",
                                              command=self.aktualisieren)
        self.knopf_aktualisieren.pack(side="left")
        ttk.Button(leiste, text="Alle Geister auswählen",
                   command=self._geister_auswaehlen).pack(side="left", padx=(6, 0))
        ttk.Checkbutton(leiste, text="Nur Geister-Ports anzeigen", variable=self.nur_geister,
                        command=self._tabelle_fuellen).pack(side="left", padx=(12, 0))
        self.knopf_comdb = ttk.Button(leiste, text="COM-Nummern freigeben…",
                                      command=self.comdb_bereinigen)
        self.knopf_comdb.pack(side="right")
        self.knopf_entfernen = ttk.Button(leiste, text="🗑  Ausgewählte entfernen (Entf)",
                                          command=self.ausgewaehlte_entfernen)
        self.knopf_entfernen.pack(side="right", padx=(0, 6))

        # --- Tabelle (oben) und Protokoll (unten), Trenner verschiebbar
        teiler = ttk.PanedWindow(aussen, orient="vertical")
        teiler.pack(fill="both", expand=True)

        tabelle_rahmen = ttk.Frame(teiler)
        spalten = ("port", "name", "zustand", "hersteller", "instanz")
        self.tabelle = ttk.Treeview(tabelle_rahmen, columns=spalten, show="headings",
                                    selectmode="extended")
        for spalte, titel, breite, dehnen in (
            ("port", "Port", 70, False),
            ("name", "Gerät", 290, True),
            ("zustand", "Zustand", 150, False),
            ("hersteller", "Hersteller", 140, False),
            ("instanz", "Geräteinstanz-ID", 320, True),
        ):
            self.tabelle.heading(spalte, text=titel, anchor="w")
            self.tabelle.column(spalte, width=breite, stretch=dehnen, anchor="w")
        self.tabelle.tag_configure("geist", foreground=FARBE_GEIST)
        self.tabelle.tag_configure("aktiv", foreground=FARBE_AKTIV)
        scroll = ttk.Scrollbar(tabelle_rahmen, orient="vertical", command=self.tabelle.yview)
        self.tabelle.configure(yscrollcommand=scroll.set)
        self.tabelle.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        teiler.add(tabelle_rahmen, weight=3)

        self.kontextmenue = tk.Menu(self, tearoff=False)
        self.kontextmenue.add_command(label="Geräteinstanz-ID kopieren", command=self._id_kopieren)
        self.kontextmenue.add_command(label="Entfernen", command=self.ausgewaehlte_entfernen)
        self.tabelle.bind("<Button-3>", self._kontextmenue_zeigen)

        protokoll_rahmen = ttk.LabelFrame(teiler, text="Protokoll", padding=(6, 4))
        self.protokoll = tk.Text(protokoll_rahmen, height=7, state="disabled", wrap="word",
                                 font=("Consolas", 9), relief="flat", background="#fafafa")
        p_scroll = ttk.Scrollbar(protokoll_rahmen, command=self.protokoll.yview)
        self.protokoll.configure(yscrollcommand=p_scroll.set)
        self.protokoll.tag_configure("fehler", foreground="#b3261e")
        self.protokoll.tag_configure("ok", foreground=FARBE_AKTIV)
        self.protokoll.pack(side="left", fill="both", expand=True)
        p_scroll.pack(side="right", fill="y")
        teiler.add(protokoll_rahmen, weight=1)

        # --- Statusleiste
        fuss = ttk.Frame(aussen)
        fuss.pack(fill="x", pady=(8, 0))
        ttk.Label(fuss, textvariable=self.zusammenfassung).pack(side="left")
        self.fortschritt = ttk.Progressbar(fuss, mode="indeterminate", length=140)
        self.fortschritt.pack(side="right")
        ttk.Label(fuss, textvariable=self.status).pack(side="right", padx=(0, 10))

    def _tastenkuerzel(self) -> None:
        self.bind("<F5>", lambda _e: self.aktualisieren())
        self.tabelle.bind("<Delete>", lambda _e: self.ausgewaehlte_entfernen())
        self.tabelle.bind("<Control-a>", lambda _e: self.tabelle.selection_set(self.tabelle.get_children()))

    # ================================================================ Hilfen
    def _schreibe(self, text: str, tag: str | None = None) -> None:
        zeit = datetime.now().strftime("%H:%M:%S")
        self.protokoll.configure(state="normal")
        self.protokoll.insert("end", f"[{zeit}] {text}\n", tag or ())
        self.protokoll.see("end")
        self.protokoll.configure(state="disabled")
        (log.error if tag == "fehler" else log.info)(text)

    def _beschaeftigt_setzen(self, aktiv: bool, text: str = "Bereit.") -> None:
        self._beschaeftigt = aktiv
        zustand = ["disabled"] if aktiv else ["!disabled"]
        for knopf in (self.knopf_aktualisieren, self.knopf_entfernen, self.knopf_comdb):
            knopf.state(zustand)
        self.status.set(text)
        if aktiv:
            self.fortschritt.start(12)
        else:
            self.fortschritt.stop()

    def _im_hintergrund(self, arbeit: Callable, fertig: Callable, text: str) -> None:
        """Führt ``arbeit`` in einem Thread aus und ruft danach ``fertig(ergebnis, fehler)``
        im GUI-Thread auf – so friert das Fenster nie ein."""
        self._beschaeftigt_setzen(True, text)

        def laeufer() -> None:
            try:
                self._aufgaben.put((fertig, arbeit(), None))
            except Exception as exc:  # noqa: BLE001 – wird im GUI-Thread angezeigt
                log.exception("Hintergrundaufgabe fehlgeschlagen")
                self._aufgaben.put((fertig, None, exc))

        threading.Thread(target=laeufer, daemon=True).start()

    def _ergebnisse_abholen(self) -> None:
        try:
            while True:
                fertig, ergebnis, fehler = self._aufgaben.get_nowait()
                self._beschaeftigt_setzen(False)
                fertig(ergebnis, fehler)
        except queue.Empty:
            pass
        self.after(80, self._ergebnisse_abholen)

    def _adminrechte_pruefen(self) -> bool:
        if self.admin:
            return True
        if messagebox.askyesno(
            APP_NAME,
            "Für diese Aktion sind Administratorrechte nötig.\n\n"
            "Jetzt als Administrator neu starten?",
        ):
            self._als_admin_neu_starten()
        return False

    def _als_admin_neu_starten(self) -> None:
        if system.relaunch_as_admin(self.script_path):
            self.destroy()
        else:
            self._schreibe("Neustart als Administrator abgebrochen.", "fehler")

    def _ausgewaehlte_ports(self) -> list[ports.ComPort]:
        nach_id = {p.instance_id: p for p in self.ports}
        return [nach_id[i] for i in self.tabelle.selection() if i in nach_id]

    # ================================================================ Tabelle
    def aktualisieren(self) -> None:
        if not self._beschaeftigt:
            self._im_hintergrund(ports.list_ports, self._nach_aktualisieren, "Lese COM-Ports …")

    def _nach_aktualisieren(self, ergebnis, fehler) -> None:
        if fehler:
            self._schreibe(f"Ports konnten nicht gelesen werden: {fehler}", "fehler")
            return
        self.ports = ergebnis
        self._tabelle_fuellen()
        geister = sum(p.is_ghost for p in self.ports)
        self._schreibe(f"{len(self.ports)} COM-Port(s) gefunden, davon {geister} Geister-Port(s).")

    def _tabelle_fuellen(self) -> None:
        auswahl = set(self.tabelle.selection())
        self.tabelle.delete(*self.tabelle.get_children())
        for p in self.ports:
            if self.nur_geister.get() and not p.is_ghost:
                continue
            zustand = "○  Geist (getrennt)" if p.is_ghost else "●  Angeschlossen"
            self.tabelle.insert(
                "", "end", iid=p.instance_id,
                values=(p.port_name or "–", p.name, zustand, p.manufacturer, p.instance_id),
                tags=("geist" if p.is_ghost else "aktiv",),
            )
        self.tabelle.selection_set([i for i in auswahl if self.tabelle.exists(i)])
        geister = sum(p.is_ghost for p in self.ports)
        self.zusammenfassung.set(
            f"{len(self.ports)} Ports  ·  {len(self.ports) - geister} angeschlossen  ·  {geister} Geister"
        )

    def _geister_auswaehlen(self) -> None:
        self.tabelle.selection_set([p.instance_id for p in self.ports
                                    if p.is_ghost and self.tabelle.exists(p.instance_id)])

    def _kontextmenue_zeigen(self, event) -> None:
        zeile = self.tabelle.identify_row(event.y)
        if zeile:
            if zeile not in self.tabelle.selection():
                self.tabelle.selection_set(zeile)
            self.kontextmenue.tk_popup(event.x_root, event.y_root)

    def _id_kopieren(self) -> None:
        ids = self.tabelle.selection()
        if ids:
            self.clipboard_clear()
            self.clipboard_append("\n".join(ids))
            self.status.set("Geräteinstanz-ID kopiert.")

    # ================================================================ Entfernen
    def ausgewaehlte_entfernen(self) -> None:
        if self._beschaeftigt:
            return
        auswahl = self._ausgewaehlte_ports()
        geister = [p for p in auswahl if p.is_ghost]
        if not auswahl:
            messagebox.showinfo(APP_NAME, "Bitte zuerst Ports in der Tabelle auswählen\n"
                                          "(z. B. mit „Alle Geister auswählen“).")
            return
        if not geister:
            messagebox.showinfo(APP_NAME, "Angeschlossene Ports werden aus Sicherheitsgründen "
                                          "nicht entfernt.\nBitte Geister-Ports auswählen.")
            return
        if not self._adminrechte_pruefen():
            return

        liste = "\n".join(f"  •  {p.port_name or '–'}   {p.name}" for p in geister[:15])
        if len(geister) > 15:
            liste += f"\n  … und {len(geister) - 15} weitere"
        uebersprungen = len(auswahl) - len(geister)
        zusatz = (f"\n\n{uebersprungen} angeschlossene(r) Port(s) wird/werden übersprungen."
                  if uebersprungen else "")
        if not messagebox.askyesno(
            APP_NAME,
            f"{len(geister)} Geister-Port(s) entfernen?\n\n{liste}{zusatz}\n\n"
            "Wird das Gerät später wieder angesteckt, installiert Windows es automatisch neu.",
            icon="warning",
        ):
            return

        def arbeit():
            return [(p, *ports.remove_device(p.instance_id)) for p in geister]

        self._im_hintergrund(arbeit, self._nach_entfernen, "Entferne Geister-Ports …")

    def _nach_entfernen(self, ergebnis, fehler) -> None:
        if fehler:
            self._schreibe(f"Entfernen fehlgeschlagen: {fehler}", "fehler")
            return
        ok = 0
        for port, erfolgreich, ausgabe in ergebnis:
            if erfolgreich:
                ok += 1
                self._schreibe(f"Entfernt: {port.port_name or '–'}  {port.name}", "ok")
            else:
                self._schreibe(f"Fehler bei {port.port_name or port.instance_id}: {ausgabe}", "fehler")
        self._schreibe(f"{ok} von {len(ergebnis)} Geister-Port(s) entfernt.")
        self.aktualisieren()
        if ok and messagebox.askyesno(
            APP_NAME, f"{ok} Port(s) entfernt.\n\nSollen jetzt auch die nicht mehr "
                      "benötigten COM-Nummern freigegeben werden?",
        ):
            # Erst nach der Aktualisierung prüfen, damit die neue Portliste zählt.
            self._nach_leerlauf(self.comdb_bereinigen)

    def _nach_leerlauf(self, aktion: Callable) -> None:
        if self._beschaeftigt:
            self.after(150, lambda: self._nach_leerlauf(aktion))
        else:
            aktion()

    # ================================================================ ComDB
    def comdb_bereinigen(self) -> None:
        if self._beschaeftigt or not self._adminrechte_pruefen():
            return

        def arbeit():
            aktuell = comdb.read_comdb()
            vorhanden = ports.list_ports()
            behalten = {p.number for p in vorhanden if p.number}
            behalten |= {int(n[3:]) for n in ports.active_port_names()
                         if n.startswith("COM") and n[3:].isdigit()}
            return aktuell, vorhanden, behalten

        self._im_hintergrund(arbeit, self._comdb_bestaetigen, "Lese COM-Nummern-Datenbank …")

    def _comdb_bestaetigen(self, ergebnis, fehler) -> None:
        if fehler:
            self._schreibe(f"ComDB konnte nicht gelesen werden: {fehler}", "fehler")
            return
        aktuell, vorhanden, behalten = ergebnis
        self.ports = vorhanden
        self._tabelle_fuellen()

        reserviert = comdb.reserved_numbers(aktuell)
        freigeben = reserviert - behalten
        if not freigeben:
            messagebox.showinfo(APP_NAME, "Es sind keine überflüssigen COM-Nummern reserviert.\n\n"
                                          f"Reserviert: {comdb.format_numbers(reserviert)}")
            self._schreibe("ComDB: nichts freizugeben.")
            return

        if not messagebox.askyesno(
            APP_NAME,
            "COM-Nummern-Datenbank bereinigen?\n\n"
            f"Werden freigegeben:\n  {comdb.format_numbers(freigeben)}\n\n"
            f"Bleiben reserviert (Geräte noch vorhanden):\n  {comdb.format_numbers(reserviert & behalten)}\n\n"
            "Vorher wird eine Sicherung (.reg) angelegt.",
            icon="warning",
        ):
            return

        neu = comdb.build_comdb(reserviert & behalten, length=len(aktuell))
        try:
            sicherung = comdb.backup_comdb(aktuell, system.data_dir() / "Sicherungen")
            comdb.write_comdb(neu)
        except OSError as exc:
            self._schreibe(f"ComDB konnte nicht geschrieben werden: {exc}", "fehler")
            messagebox.showerror(APP_NAME, f"ComDB konnte nicht geschrieben werden:\n{exc}")
            return

        self._schreibe(f"ComDB bereinigt – freigegeben: {comdb.format_numbers(freigeben)}", "ok")
        self._schreibe(f"Sicherung: {sicherung}")
        messagebox.showinfo(
            APP_NAME,
            f"Freigegeben: {comdb.format_numbers(freigeben)}\n\n"
            f"Sicherung zum Wiederherstellen (Doppelklick):\n{sicherung}",
        )
