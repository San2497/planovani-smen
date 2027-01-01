"""Okno aplikace: zadání vlevo, nastavení, ovládání a výsledky vpravo."""

import json
import os
import tkinter as tk
import traceback
from collections import Counter
from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from historie import BEZ_KONCE, Historie
from kontrola import proc_neexistuje, varovani
from log import LOGY, seznam_vypoctu
from nacteni import precti_data, vytvor_zadani
from pravidla import DNY
from rozpis import tabulka_po_dnech, uloz_csv, vymeny, zaskoky
from tabulka import nastav_sloupce, vyprazdni, vytvor_tabulku
from vypocet import Vypocet

OBNOVENI = 100  # po kolika milisekundách se okno podívá na stav výpočtu
SOUBORY = [("Zadání JSON", "*.json")]
NAPOVEDA_ZASKOKU = "Klikni na den a uvidíš, kdo může za koho zaskočit. Pak jde zobrazit i výměny služeb."
POSTUP = (
    "Postup: vyplň lékaře, směny a pravidla, potom vpravo stiskni Start. "
    "Po spuštění je otevřená ukázka, vlastní zadání začni tlačítkem Nové. "
    "Pravidlo vložíš na místo kurzoru, mezi pravidly musí být čárka."
)
ZASTARALE = "Pozor, zadání se mezitím změnilo. Tento rozpis je podle původního, nový spočítá Restart."

POPIS_STAVU = {
    "připraven": "Připraveno, výpočet začne až po stisku Start",
    "běží": "Počítá se",
    "pauza": "Pozastaveno",
    "hotovo": "Hotovo, prohledaly se všechny možnosti",
    "limit": "Nalezen požadovaný počet rozpisů, další mohou existovat",
    "timeout": "Vypršel čas, další rozpisy mohou existovat",
    "ukončeno": "Ukončeno",
    "chyba": "Některý proces spadl, výsledek není úplný. Zkus Restart",
}

# Začátek vlastního zadání, ZAČÁTEK se nahradí datem.
NOVE_ZADANI = """{
  "nazev": "Nové zadání",
  "zacatek": "ZAČÁTEK",
  "dny": 7,
  "lekari": {
    "JMÉNO": [],
    "DRUHÉ JMÉNO": ["KVALIFIKACE"]
  },
  "smeny": [
    {"nazev": "denní", "pocet": 1},
    {"nazev": "noční", "pocet": 1}
  ],
  "pravidla": [

  ]
}
"""

# Vzory, které jde vložit do zadání. Jména a hodnoty si uživatel přepíše.
VZORY = {
    "Zákaz služby": '{"typ": "zakaz", "lekari": ["JMÉNO"], "dny": ["po"], "smena": "noční"}',
    "Nejvýš služeb": '{"typ": "nejvyse", "lekari": ["JMÉNO"], "pocet": 3, "obdobi": "týden"}',
    "Nejméně služeb": '{"typ": "nejmene", "lekari": ["JMÉNO"], "pocet": 2, "obdobi": "týden"}',
    "Po směně nesmí": '{"typ": "navaznost", "po": "noční", "nesmi": "denní"}',
    "Po směně volno": '{"typ": "navaznost", "po": "noční", "dnu": 2}',
    "Nejvýš nočních za sebou": '{"typ": "dny_za_sebou", "pocet": 3, "smena": "noční"}',
    "Nejvýš dnů za sebou": '{"typ": "dny_za_sebou", "lekari": ["JMÉNO"], "pocet": 3}',
    "Kvalifikace na směně": '{"typ": "kvalifikace", "kvalifikace": "NÁZEV", "pocet": 1}',
    "Nesmí spolu": '{"typ": "nesmi_spolu", "lekari": ["JMÉNO", "JMÉNO"]}',
    "Jen společně s": '{"typ": "jen_s", "lekari": ["JMÉNO"], "s": ["JMÉNO"]}',
    "Přání (nezávazné)": '{"typ": "preference", "lekari": ["JMÉNO"], "smena": "noční"}',
}


def cislo(text, nazev, typ=int):
    """Převede text z políčka na číslo, při chybě to řekne česky."""
    try:
        return typ(text.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{nazev}: {text!r} není platné číslo") from None


class Okno:
    def __init__(self, cesta, logy=LOGY):
        self.logy = logy
        self.vypocet = None
        self.poradi = 0  # který z uložených rozpisů je zobrazený
        self.zobrazeny = None  # co je teď v tabulce, aby se zbytečně nepřekreslovala
        self.ulozeny_text = ""  # zadání při posledním otevření nebo uložení
        self.pocitany_text = ""  # zadání, ze kterého vznikl zobrazený výsledek

        self.okno = tk.Tk()
        self.okno.title("Plánování směn")
        self.okno.geometry("1240x740")
        self.okno.protocol("WM_DELETE_WINDOW", self.ukonci)  # křížek
        self.okno.report_callback_exception = self.neocekavana_chyba
        self.okno.columnconfigure(0, weight=1)
        self.okno.columnconfigure(1, weight=1)
        self.okno.rowconfigure(0, weight=1)
        self.postav_zadani()
        pravy = ttk.Frame(self.okno, padding=8)
        pravy.grid(row=0, column=1, sticky="nsew")
        self.postav_nastaveni(pravy)
        self.postav_ovladani(pravy)
        self.postav_stav(pravy)
        self.postav_procesy(pravy)
        self.postav_vysledky(pravy)

        self.nacti_soubor(cesta)
        self.upozorni_na_pad()
        self.pravidelne()

    def spust(self):
        self.okno.mainloop()

    # --- stavba okna ---

    def postav_zadani(self):
        ram = ttk.Frame(self.okno, padding=8)
        ram.grid(row=0, column=0, sticky="nsew")
        lista = ttk.Frame(ram)
        lista.pack(fill="x", pady=(0, 6))
        ttk.Button(lista, text="Nové", command=self.nove).pack(side="left")
        ttk.Button(lista, text="Otevřít…", command=self.otevri).pack(side="left", padx=4)
        ttk.Button(lista, text="Uložit jako…", command=self.uloz).pack(side="left")
        tlacitko = ttk.Menubutton(lista, text="Vložit pravidlo")
        nabidka = tk.Menu(tlacitko, tearoff=False)
        for nazev, vzor in VZORY.items():
            nabidka.add_command(label=nazev, command=lambda vzor=vzor: self.vloz(vzor))
        tlacitko["menu"] = nabidka
        tlacitko.pack(side="left", padx=4)
        ttk.Button(lista, text="Historie", command=self.ukaz_historii).pack(side="right")

        ttk.Label(ram, text=POSTUP, wraplength=560).pack(anchor="w", pady=(0, 6))

        self.editor = ScrolledText(ram, font=("Consolas", 10), undo=True, wrap="word", width=54)
        self.editor.tag_configure("chyba", background="#ffd0d0")
        self.editor.pack(fill="both", expand=True)

    def postav_nastaveni(self, rodic):
        ram = ttk.LabelFrame(rodic, text="Kolik rozpisů hledat (platí od dalšího Startu nebo Restartu)", padding=6)
        ram.pack(fill="x")
        self.rezim = tk.StringVar(value="limit")  # všech rozpisů bývají miliony, stačí jich pár
        self.limit = tk.StringVar(value="10")
        self.timeout = tk.StringVar(value="30")
        self.procesy = tk.StringVar(value=str(os.cpu_count()))
        volby = [
            ("limit", "Nejvýš", self.limit, "rozpisů (LIMIT)"),
            ("timeout", "Nejdéle", self.timeout, "sekund (TIMEOUT)"),
            ("bez", "Vše (bez omezení)", None, ""),
        ]
        radek = ttk.Frame(ram)
        radek.pack(fill="x")
        for hodnota, text, promenna, jednotka in volby:
            ttk.Radiobutton(radek, text=text, value=hodnota, variable=self.rezim).pack(side="left")
            if promenna is not None:
                ttk.Entry(radek, textvariable=promenna, width=6).pack(side="left", padx=2)
                ttk.Label(radek, text=jednotka).pack(side="left", padx=(0, 6))
        ttk.Label(ram, text="Počet procesů (kolik jader počítače použít):").pack(side="left", pady=(6, 0))
        ttk.Entry(ram, textvariable=self.procesy, width=4).pack(side="left", padx=4, pady=(6, 0))

    def postav_ovladani(self, rodic):
        ram = ttk.Frame(rodic)
        ram.pack(fill="x", pady=8)
        self.tlacitka = {}
        for nazev, popisek, akce in [
            ("Start", "Start", self.start),
            ("Pauza", "Pauza", self.pauza),
            ("Resume", "Pokračovat (Resume)", self.pokracuj),
            ("Restart", "Počítat znovu (Restart)", self.start),  # start nejdřív ukončí to, co běží
            ("Ukončit aplikaci", "Ukončit aplikaci", self.ukonci),
        ]:
            self.tlacitka[nazev] = ttk.Button(ram, text=popisek, command=akce)
            self.tlacitka[nazev].pack(side="left", padx=(0, 4))

    def postav_stav(self, rodic):
        self.zprava = tk.StringVar()
        ttk.Label(rodic, textvariable=self.zprava, foreground="#b00020", wraplength=580).pack(fill="x")
        self.stav = tk.StringVar()
        ttk.Label(rodic, textvariable=self.stav, wraplength=580).pack(fill="x")
        self.postup = ttk.Progressbar(rodic)
        self.postup.pack(fill="x", pady=4)

    def postav_procesy(self, rodic):
        """Podrobnosti pro zvědavé. Jsou až dole, plánovač potřebuje hlavně rozpis."""
        ram = ttk.LabelFrame(rodic, text="Co dělají jednotlivé procesy", padding=4)
        ram.pack(side="bottom", fill="x", pady=(8, 0))
        sloupce = ["Proces", "Činnost", "Hotové části práce", "Nalezeno"]
        self.tabulka_procesu = vytvor_tabulku(ram, 4, sloupce)

    def postav_vysledky(self, rodic):
        lista = ttk.Frame(rodic)
        lista.pack(fill="x", pady=(8, 4))
        ttk.Button(lista, text="◀", width=3, command=lambda: self.listuj(-1)).pack(side="left")
        ttk.Button(lista, text="▶", width=3, command=lambda: self.listuj(1)).pack(side="left", padx=4)
        self.popis_rozpisu = tk.StringVar()
        ttk.Label(lista, textvariable=self.popis_rozpisu).pack(side="left")
        ttk.Button(lista, text="Uložit do CSV…", command=self.uloz_rozpis).pack(side="right")
        ttk.Button(lista, text="Výměny…", command=self.ukaz_vymeny).pack(side="right", padx=4)
        self.zastarale = tk.StringVar()
        ttk.Label(rodic, textvariable=self.zastarale, foreground="#b06000", wraplength=580).pack(fill="x")
        self.soucty = tk.StringVar()
        ttk.Label(rodic, textvariable=self.soucty, wraplength=580).pack(side="bottom", fill="x")
        self.zaskoky = tk.StringVar()
        ttk.Label(rodic, textvariable=self.zaskoky, wraplength=580).pack(side="bottom", fill="x")
        self.varovani = tk.StringVar()
        popisek = ttk.Label(rodic, textvariable=self.varovani, foreground="#b06000", wraplength=580)
        popisek.pack(side="bottom", fill="x")
        self.tabulka_rozpisu = vytvor_tabulku(rodic, 10)
        self.tabulka_rozpisu.bind("<<TreeviewSelect>>", self.ukaz_zaskoky)

    # --- zadání ---

    def text_zadani(self):
        return self.editor.get("1.0", "end-1c")  # Tk přidává na konec řádek navíc

    def smi_zahodit(self):
        """Když má zadání neuložené změny, zeptá se, jestli o ně uživatel může přijít."""
        if self.text_zadani() == self.ulozeny_text:
            return True
        return messagebox.askyesno("Neuložené zadání", "Změny v zadání nejsou uložené. Opravdu je zahodit?")

    def nacti_soubor(self, cesta):
        try:
            with open(cesta, encoding="utf-8-sig") as soubor:
                text = soubor.read()
        except (OSError, ValueError) as chyba:
            self.zprava.set(f"Soubor nejde otevřít: {chyba}")
            return
        self.editor.replace("1.0", "end", text)
        self.ulozeny_text = self.text_zadani()
        self.zprava.set("")

    def nove(self):
        """Připraví zadání na týden od příštího pondělí, stačí do něj dopsat lékaře a pravidla."""
        if not self.smi_zahodit():
            return
        pondeli = date.today() + timedelta(days=7 - date.today().weekday())
        self.editor.replace("1.0", "end", NOVE_ZADANI.replace("ZAČÁTEK", pondeli.isoformat()))
        self.ulozeny_text = self.text_zadani()  # o nevyplněné zadání není škoda přijít
        self.zprava.set("")

    def otevri(self):
        cesta = filedialog.askopenfilename(filetypes=SOUBORY)
        if cesta and self.smi_zahodit():
            self.nacti_soubor(cesta)

    def uloz(self):
        cesta = filedialog.asksaveasfilename(filetypes=SOUBORY, defaultextension=".json")
        if not cesta:
            return
        try:
            with open(cesta, "w", encoding="utf-8") as soubor:
                soubor.write(self.text_zadani())
            self.ulozeny_text = self.text_zadani()
        except OSError as chyba:
            self.zprava.set(f"Soubor nejde uložit: {chyba}")

    def uloz_rozpis(self):
        """Uloží právě zobrazený rozpis jako tabulku pro Excel."""
        if self.vypocet is None or not self.vypocet.rozpisy:
            self.zprava.set("Zatím není žádný rozpis, který by šel uložit")
            return
        cesta = filedialog.asksaveasfilename(filetypes=[("Tabulka CSV", "*.csv")], defaultextension=".csv")
        if not cesta:
            return
        try:
            uloz_csv(cesta, self.vypocet.zadani, self.vypocet.rozpisy[self.poradi])
        except OSError as chyba:
            self.zprava.set(f"Rozpis nejde uložit, nemáš soubor otevřený v Excelu? {chyba}")

    def vloz(self, vzor):
        self.editor.insert("insert", vzor)
        self.editor.focus_set()

    def precti_zadani(self):
        """Zkontroluje text z editoru. Řádek s chybným zápisem zvýrazní."""
        self.editor.tag_remove("chyba", "1.0", "end")
        try:
            return vytvor_zadani(precti_data(self.text_zadani()))
        except json.JSONDecodeError as chyba:
            self.editor.tag_add("chyba", f"{chyba.lineno}.0", f"{chyba.lineno + 1}.0")
            self.editor.see(f"{chyba.lineno}.0")
            raise ValueError(
                f"Chyba v zápisu u řádku {chyba.lineno}, třeba chybějící nebo přebývající čárka"
            ) from None
        except (TypeError, AttributeError):
            raise ValueError("Některá hodnota v zadání má špatný typ, třeba text místo čísla") from None

    # --- ovládání ---

    def start(self):
        """Spustí výpočet podle toho, co je právě v okně. Používá ho i Restart."""
        try:
            zadani = self.precti_zadani()
            limit = cislo(self.limit.get(), "LIMIT") if self.rezim.get() == "limit" else None
            timeout = cislo(self.timeout.get(), "TIMEOUT", float) if self.rezim.get() == "timeout" else None
            novy = Vypocet(zadani, cislo(self.procesy.get(), "Počet procesů"), limit, timeout, self.logy)
        except ValueError as chyba:
            self.zprava.set(str(chyba))  # předchozí výpočet běží dál
            return
        if self.vypocet is not None:
            self.vypocet.ukonci()
        self.vypocet = novy
        self.pocitany_text = self.text_zadani()
        self.poradi = 0
        self.zprava.set("")
        duvod = proc_neexistuje(zadani)
        if duvod is not None:
            self.zprava.set(f"Přípustný rozpis neexistuje. {duvod}")
        else:
            try:
                self.vypocet.start()
            except OSError as chyba:
                self.zprava.set(f"Nejde založit log výpočtu: {chyba}")
        self.obnov()

    def pauza(self):
        self.vypocet.pauza()
        self.obnov()

    def pokracuj(self):
        self.vypocet.pokracuj()
        self.obnov()

    def listuj(self, o_kolik):
        if self.vypocet is not None and 0 <= self.poradi + o_kolik < len(self.vypocet.rozpisy):
            self.poradi += o_kolik
            self.obnov()

    def ukonci(self):
        """Hned ukončí výpočet se všemi procesy. Až potom se ptá na neuložené zadání a zavře okno."""
        if self.vypocet is not None:
            self.vypocet.ukonci()
        if not self.smi_zahodit():
            return
        self.okno.after_cancel(self.dalsi_obnoveni)
        self.okno.destroy()

    def neocekavana_chyba(self, typ, chyba, stopa):
        self.zprava.set(f"Neočekávaná chyba: {typ.__name__}: {chyba}")
        if self.vypocet is not None and self.vypocet.stav in ("běží", "pauza"):
            popis = "".join(traceback.format_exception(typ, chyba, stopa))
            self.vypocet.log.zapis("chyba okna", na_disk=True, stopa=popis)

    # --- historie ---

    def upozorni_na_pad(self):
        vypocty = seznam_vypoctu(self.logy)
        if vypocty and vypocty[0][2] is None:
            self.zprava.set(f"Minulý výpočet je {BEZ_KONCE}. Podívej se do Historie.")

    def ukaz_historii(self):
        self.historie = Historie(self.okno, self.logy)

    # --- zobrazení ---

    def pravidelne(self):
        """Okno samo na nic nečeká, jen se krátce podívá na výpočet. Proto pořád reaguje."""
        self.dalsi_obnoveni = self.okno.after(OBNOVENI, self.pravidelne)
        if self.vypocet is not None:
            self.vypocet.aktualizuj()
        self.obnov()

    def obnov(self):
        stav = "připraven" if self.vypocet is None else self.vypocet.stav
        povolena = {
            "Start": stav not in ("běží", "pauza"),
            "Pauza": stav == "běží",
            "Resume": stav == "pauza",
            "Restart": stav != "připraven",
        }
        for nazev, povolit in povolena.items():
            self.tlacitka[nazev]["state"] = "normal" if povolit else "disabled"
        if self.vypocet is None:
            self.stav.set(POPIS_STAVU[stav])
            return
        self.obnov_stav()
        self.obnov_rozpis()

    def obnov_stav(self):
        vypocet = self.vypocet
        nalezeno = f"{vypocet.nalezeno():,}".replace(",", " ")
        popis = POPIS_STAVU[vypocet.stav]
        if vypocet.stav == "hotovo" and vypocet.nalezeno() == 0:
            popis = "Hotovo, přípustný rozpis neexistuje"
        if vypocet.stav == "běží" and vypocet.rozpisy:
            popis = "Počítá se, nalezené rozpisy si už můžeš prohlížet"
        if vypocet.stav == "připraven":  # kontrola před výpočtem ho nepustila, důvod je ve zprávě
            popis = "Výpočet se nespustil, po úpravě zadání stiskni Start"
        self.stav.set(
            f"{popis}. Čas {vypocet.cas():.1f} s, nalezeno {nalezeno}, "
            f"hotové části práce: {vypocet.hotovych_ukolu()} z {vypocet.pocet_ukolu or '?'}"
        )
        self.postup.configure(maximum=vypocet.pocet_ukolu or 1, value=vypocet.hotovych_ukolu())
        tabulka = self.tabulka_procesu
        radky = vypocet.prehled()
        if len(tabulka.get_children()) != len(radky):
            vyprazdni(tabulka)
            for i in range(len(radky)):
                tabulka.insert("", "end", iid=str(i))
        for i, radek in enumerate(radky):
            tabulka.item(str(i), values=(i + 1, *radek))

    def obnov_rozpis(self):
        rozpisy = self.vypocet.rozpisy
        self.popis_rozpisu.set(f"Rozpis {self.poradi + 1} z {len(rozpisy)} uložených" if rozpisy else "")
        zmeneno = self.text_zadani() != self.pocitany_text
        self.zastarale.set(ZASTARALE if rozpisy and zmeneno else "")
        zobrazit = (self.vypocet, self.poradi, bool(rozpisy))
        if zobrazit == self.zobrazeny:
            return
        self.zobrazeny = zobrazit
        tabulka = self.tabulka_rozpisu
        vyprazdni(tabulka)
        self.soucty.set("")
        self.varovani.set("")
        self.zaskoky.set("")
        if not rozpisy:
            return
        rozpis = rozpisy[self.poradi]
        sloupce, radky = tabulka_po_dnech(self.vypocet.zadani, rozpis)
        nastav_sloupce(tabulka, sloupce)
        for datum, hodnoty in radky.items():
            tabulka.insert("", "end", iid=datum.isoformat(), values=hodnoty)
        self.zaskoky.set(NAPOVEDA_ZASKOKU)
        pocty = Counter(lekar for skupina in rozpis for lekar in skupina)
        soucty = [f"{lekar} {pocty[lekar]}" for lekar in self.vypocet.zadani.lekari]
        self.soucty.set("Počet služeb: " + ", ".join(soucty))
        text = varovani(self.vypocet.zadani, rozpis)
        if text:
            self.varovani.set(f"Pozor, {text}")

    def ukaz_zaskoky(self, udalost):
        """Po kliknutí na den vypíše, kdo může nahradit koho."""
        vybrane = self.tabulka_rozpisu.selection()
        if not vybrane:  # výběr zmizel, protože se zobrazil jiný rozpis
            return
        datum = date.fromisoformat(vybrane[0])
        texty = []
        for smena, chybi, nahradnici in zaskoky(self.vypocet.zadani, self.vypocet.rozpisy[self.poradi], datum):
            texty.append(f"{smena}: {chybi} → {', '.join(nahradnici) or 'nikdo'}")
        self.zaskoky.set(f"Záskoky {datum:%d.%m.}\n" + "\n".join(texty))

    def ukaz_vymeny(self):
        """Otevře okno se všemi výměnami služeb pro den vybraný v tabulce."""
        vybrane = self.tabulka_rozpisu.selection()
        if not vybrane:
            self.zprava.set("Nejdřív klikni v tabulce rozpisu na den, ve kterém chce někdo volno")
            return
        self.zprava.set("")
        datum = date.fromisoformat(vybrane[0])
        self.okno_vymen = tk.Toplevel(self.okno)
        self.okno_vymen.title(f"Výměny služeb, {DNY[datum.weekday()]} {datum:%d.%m.%Y}")
        self.popis_vymen = ttk.Label(self.okno_vymen, padding=8)
        self.popis_vymen.pack(anchor="w")
        sloupce = ["Chce volno", "Jeho směna", "Vymění si s", "Za směnu"]
        self.tabulka_vymen = vytvor_tabulku(self.okno_vymen, 15, sloupce)
        nalezene = vymeny(self.vypocet.zadani, self.vypocet.rozpisy[self.poradi], datum)
        for smena, kdo, druhy, jina in nalezene:
            za = f"{DNY[jina.datum.weekday()]} {jina.datum:%d.%m.} {jina.nazev}"
            self.tabulka_vymen.insert("", "end", values=(kdo, smena.nazev, druhy, za))
        self.popis_vymen["text"] = f"Možných výměn: {len(nalezene)}. Rozpis po každé z nich splňuje všechna pravidla."
