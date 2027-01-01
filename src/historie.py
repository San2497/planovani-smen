"""Okno s historií: co dělaly jednotlivé procesy, i když výpočet spadl."""

import tkinter as tk
from tkinter import ttk

from log import precti_vypocet, seznam_vypoctu
from tabulka import vyprazdni, vytvor_tabulku

VSECHNY = "všechny"
BEZ_KONCE = "bez záznamu o konci: spadl, nebo ještě běží"
MAX_ZAZNAMU = 2000  # delší výpis by okno zdržoval, celý je v souborech
MAX_ZNAKU = 300


class Historie:
    def __init__(self, rodic, logy):
        self.zaznamy = []
        self.vypocty = seznam_vypoctu(logy)
        self.okno = tk.Toplevel(rodic)
        self.okno.title("Historie výpočtů")
        self.okno.geometry("1000x640")
        ram = ttk.Frame(self.okno, padding=8)
        ram.pack(fill="both", expand=True)

        ttk.Label(ram, text="Výpočty").pack(anchor="w")
        self.tabulka_vypoctu = vytvor_tabulku(ram, 6, ["Začátek", "Zadání", "Výsledek", "Nalezeno"])
        ttk.Label(ram, text="Záznamy procesu:").pack(anchor="w", pady=(8, 0))
        self.proces = ttk.Combobox(ram, state="readonly")
        self.proces.pack(anchor="w", pady=(0, 4))
        self.tabulka_zaznamu = vytvor_tabulku(ram, 16, ["Čas", "Proces", "Událost", "Podrobnosti"])
        self.tabulka_zaznamu.column("Čas", width=180)
        self.tabulka_zaznamu.column("Podrobnosti", width=480)

        for i, (_, start, konec) in enumerate(self.vypocty):
            vysledek = BEZ_KONCE if konec is None else konec["duvod"]
            nalezeno = "" if konec is None else konec["nalezeno"]
            radek = (start["cas"], start["nazev"], vysledek, nalezeno)
            self.tabulka_vypoctu.insert("", "end", iid=str(i), values=radek)
        self.tabulka_vypoctu.bind("<<TreeviewSelect>>", self.vyber_vypocet)
        self.proces.bind("<<ComboboxSelected>>", self.ukaz_zaznamy)

    def vyber_vypocet(self, udalost):
        vybrane = self.tabulka_vypoctu.selection()
        if not vybrane:
            return
        self.zaznamy = precti_vypocet(self.vypocty[int(vybrane[0])][0])
        self.proces["values"] = [VSECHNY] + sorted({zaznam["kdo"] for zaznam in self.zaznamy})
        self.proces.set(VSECHNY)
        self.ukaz_zaznamy()

    def ukaz_zaznamy(self, udalost=None):
        """Vypíše záznamy vybraného procesu, nebo všech procesů podle času."""
        zaznamy = [zaznam for zaznam in self.zaznamy if self.proces.get() in (VSECHNY, zaznam["kdo"])]
        vyprazdni(self.tabulka_zaznamu)
        for zaznam in zaznamy[-MAX_ZAZNAMU:]:
            podrobnosti = []
            for klic, hodnota in zaznam.items():
                if klic not in ("cas", "kdo", "udalost"):
                    podrobnosti.append(f"{klic}: {hodnota}")
            text = ", ".join(podrobnosti).replace("\n", " ")[:MAX_ZNAKU]
            radek = (zaznam["cas"], zaznam["kdo"], zaznam["udalost"], text)
            self.tabulka_zaznamu.insert("", "end", values=radek)
        self.tabulka_zaznamu.yview_moveto(1)  # na konec, tam bývá příčina
