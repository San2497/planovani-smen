"""Okno s historií: co dělaly jednotlivé procesy, i když výpočet spadl."""

import tkinter as tk
from tkinter import ttk

from log import precti_vypocet, seznam_vypoctu, shrnuti
from tabulka import vyprazdni, vytvor_tabulku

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
        ttk.Label(ram, text="Co dělaly procesy naposledy").pack(anchor="w", pady=(8, 0))
        self.tabulka_procesu = vytvor_tabulku(
            ram, 6, ["Proces", "Poslední záznam", "Událost", "Hotové úkoly", "Rozdělaný úkol", "Nalezeno"]
        )
        ttk.Label(ram, text="Záznamy (po kliknutí na proces jen jeho)").pack(anchor="w", pady=(8, 0))
        self.tabulka_zaznamu = vytvor_tabulku(ram, 10, ["Čas", "Proces", "Událost", "Podrobnosti"])
        self.tabulka_zaznamu.column("Podrobnosti", width=480)

        for i, (_, start, konec) in enumerate(self.vypocty):
            vysledek = BEZ_KONCE if konec is None else konec["duvod"]
            nalezeno = "" if konec is None else konec["nalezeno"]
            radek = (start["cas"], start["nazev"], vysledek, nalezeno)
            self.tabulka_vypoctu.insert("", "end", iid=str(i), values=radek)
        self.tabulka_vypoctu.bind("<<TreeviewSelect>>", self.vyber_vypocet)
        self.tabulka_procesu.bind("<<TreeviewSelect>>", self.vyber_proces)

    def vyber_vypocet(self, udalost):
        vybrane = self.tabulka_vypoctu.selection()
        if not vybrane:
            return
        self.zaznamy = precti_vypocet(self.vypocty[int(vybrane[0])][0])
        vyprazdni(self.tabulka_procesu)
        for kdo, proces in sorted(shrnuti(self.zaznamy).items()):
            sloupce = ("cas", "udalost", "hotove", "rozdelany", "nalezeno")
            hodnoty = [kdo] + [proces[sloupec] for sloupec in sloupce]
            self.tabulka_procesu.insert("", "end", iid=kdo, values=hodnoty)
        self.ukaz_zaznamy(self.zaznamy)

    def vyber_proces(self, udalost):
        vybrane = self.tabulka_procesu.selection()
        if vybrane:
            self.ukaz_zaznamy([zaznam for zaznam in self.zaznamy if zaznam["kdo"] == vybrane[0]])

    def ukaz_zaznamy(self, zaznamy):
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
