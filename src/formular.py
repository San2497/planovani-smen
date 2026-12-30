"""Formulář, ve kterém jde zadání vyplnit bez znalosti JSON.

Zadání je uložené jen na jednom místě, v textu editoru. Formulář ho před každou
změnou přečte a po ní zapíše zpátky, takže se s textem nemůže rozejít.
"""

import json
from datetime import date, datetime
from tkinter import ttk

from nacteni import CISLA, KLICE_SMENY, preved_data, zkontroluj_hodnoty
from popisky import POPISKY, TYPY
from pravidla import DNY, OBDOBI, PRAVIDLA
from tabulka import vyprazdni, vytvor_tabulku

NAPOVEDA = (
    "Políčka s * jsou povinná. Když ostatní necháš prázdná, platí položka vždy a pro každého. "
    "Datum piš jako 11.1.2027, víc dat nebo kvalifikací odděl čárkou."
)
SIRKA = 60  # kolik znaků se vejde na řádek se zaškrtávacími políčky

VETA_LEKARE = "{jmeno}: {atestace}"
VETA_SMENY = "{nazev}: lékařů {pocet}"


def na_iso(text):
    """Z 4.1.2027 udělá 2027-01-04. Co není datum, vrátí beze změny a ohlásí to až kontrola."""
    try:
        return datetime.strptime(text.replace(" ", ""), "%d.%m.%Y").date().isoformat()
    except ValueError:
        return text


def na_cesky(text):
    try:
        return f"{date.fromisoformat(text):%d.%m.%Y}"
    except ValueError:
        return text


def preved(klic, text):
    """Převede text z políčka na hodnotu, která patří do zadání."""
    text = text.strip()
    if (klic in CISLA or klic == "dny") and text.isdecimal():
        return int(text)
    if klic in ("od", "do", "zacatek"):
        return na_iso(text)
    if klic in ("krome", "atestace"):
        casti = [cast.strip() for cast in text.split(",") if cast.strip()]
        return [na_iso(cast) for cast in casti]
    return text


def veta(vzor, polozka):
    """Doplní do vzoru hodnoty. Co ve vzoru není, třeba dny, připíše do závorky."""
    hodnoty = {"lekari": "každý", "nesmi": "jakákoli", "dnu": 1}  # když v pravidle chybí
    navic = []
    for klic, hodnota in polozka.items():
        if isinstance(hodnota, list):
            hodnota = ", ".join(na_cesky(str(jedna)) for jedna in hodnota)
        elif klic in ("od", "do"):
            hodnota = na_cesky(hodnota)
        elif hodnota == "vše":
            hodnota = "celé období"
        hodnoty[klic] = hodnota
        if klic != "typ" and "{" + klic + "}" not in vzor:
            navic.append(f"{POPISKY.get(klic, klic).lower()} {hodnota}")
    text = vzor.format_map(hodnoty)
    return f"{text} ({'; '.join(navic)})" if navic else text


def v_radku(hodnota):
    return json.dumps(hodnota, ensure_ascii=False)


def na_text(data):
    """JSON, ve kterém má každý lékař, směna a pravidlo vlastní řádek."""
    casti = []
    for klic, hodnota in data.items():
        text = v_radku(hodnota)
        if hodnota and isinstance(hodnota, list):
            text = "[\n    " + ",\n    ".join(v_radku(jedna) for jedna in hodnota) + "\n  ]"
        if hodnota and isinstance(hodnota, dict):
            radky = [f"{v_radku(jmeno)}: {v_radku(seznam)}" for jmeno, seznam in hodnota.items()]
            text = "{\n    " + ",\n    ".join(radky) + "\n  }"
        casti.append(f"  {v_radku(klic)}: {text}")
    return "{\n" + ",\n".join(casti) + "\n}\n"


class Zalozka:
    """Hotové položky napsané větou a pod nimi políčka pro novou."""

    def __init__(self, okno, cast, nadpis):
        self.okno = okno
        self.cast = cast  # která část zadání to je: lekari, smeny, nebo pravidla
        ram = ttk.Frame(okno.zalozky, padding=8)
        poradi = len(okno.zalozky.tabs()) + 1  # číslo kroku, aby bylo vidět, čím začít
        okno.zalozky.add(ram, text=f"{poradi}. {nadpis}")
        self.nahore = ttk.Frame(ram)
        self.nahore.pack(fill="x")
        # Skládá se odspodu a seznam až nakonec. Když je málo místa, zmenší se jen on
        napoveda = ttk.Label(ram, text=NAPOVEDA, wraplength=520, foreground="#606060")
        napoveda.pack(side="bottom", anchor="w", pady=(8, 0))
        ttk.Button(ram, text="Přidat", command=self.pridej).pack(side="bottom", anchor="w")
        self.ram_policek = ttk.Frame(ram)
        self.ram_policek.pack(side="bottom", fill="x", pady=6)
        self.typ = ttk.Combobox(ram, state="readonly", values=[nazev for nazev, _ in TYPY.values()])
        self.typ.current(0)
        self.typ.bind("<<ComboboxSelected>>", self.zmen_typ)
        if cast == "pravidla":
            self.typ.pack(side="bottom", anchor="w")
        odebrat = ttk.Button(ram, text="Odebrat vybrané", command=self.odeber)
        odebrat.pack(side="bottom", anchor="w", pady=(4, 10))
        self.seznam = vytvor_tabulku(ram, 6, [nadpis])

    def klice(self):
        """Povinné a nepovinné klíče nové položky."""
        if self.cast == "lekari":
            return {"jmeno"}, {"atestace"}
        if self.cast == "smeny":
            return KLICE_SMENY
        return PRAVIDLA[self.vybrany_typ()][1:]

    def vybrany_typ(self):
        return list(TYPY)[self.typ.current()]

    def zmen_typ(self, udalost):
        self.postav_policka(self.okno.precti_data())

    def obnov(self, data):
        """Ukáže, co je v zadání, a připraví prázdná políčka."""
        if self.cast == "lekari":
            vety = []
            for jmeno, atestace in data["lekari"].items():
                vety.append(veta(VETA_LEKARE, {"jmeno": jmeno, "atestace": atestace or "bez kvalifikace"}))
        elif self.cast == "smeny":
            vety = [veta(VETA_SMENY, smena) for smena in data["smeny"]]
        else:
            vety = [veta(TYPY[pravidlo["typ"]][1], pravidlo) for pravidlo in data["pravidla"]]
        vyprazdni(self.seznam)
        for i, text in enumerate(vety):
            self.seznam.insert("", "end", iid=str(i), values=[text])
        self.seznam.yview_moveto(1)
        self.postav_policka(data)

    def postav_policka(self, data):
        """Ukáže jen políčka, která k položce patří. Druh políčka záleží na klíči."""
        for prvek in self.ram_policek.winfo_children():
            prvek.destroy()
        lekari = list(data["lekari"])
        smeny = list(dict.fromkeys(smena["nazev"] for smena in data["smeny"]))
        kvalifikace = list(dict.fromkeys(jedna for seznam in data["lekari"].values() for jedna in seznam))
        zaskrtavaci = {"lekari": lekari, "s": lekari, "dny": DNY}
        nabidky = {
            "nazev": ["denní", "noční"],
            "smena": smeny,
            "po": smeny,
            "nesmi": smeny,
            "obdobi": OBDOBI,
            "kvalifikace": kvalifikace,
        }
        povinne, nepovinne = self.klice()
        self.policka = {}  # klíč -> políčko, u zaškrtávacích slovník hodnota -> políčko
        for radek, klic in enumerate(klic for klic in POPISKY if klic in povinne | nepovinne):
            popisek = POPISKY[klic] + (" *" if klic in povinne else "")
            ttk.Label(self.ram_policek, text=popisek).grid(row=radek, column=0, sticky="nw", padx=(0, 8), pady=2)
            if klic in zaskrtavaci:
                policko = ttk.Frame(self.ram_policek)
                self.policka[klic] = self.postav_zaskrtavaci(policko, zaskrtavaci[klic])
            elif klic in nabidky:
                policko = ttk.Combobox(self.ram_policek, state="readonly", values=["", *nabidky[klic]])
                self.policka[klic] = policko
            else:
                policko = ttk.Entry(self.ram_policek, width=40)
                self.policka[klic] = policko
            policko.grid(row=radek, column=1, sticky="w", pady=2)

    def postav_zaskrtavaci(self, ram, hodnoty):
        nejdelsi = max((len(hodnota) for hodnota in hodnoty), default=0)
        na_radek = max(1, SIRKA // (nejdelsi + 5))  # pět znaků zabere čtvereček a mezera
        tlacitka = {}
        for i, hodnota in enumerate(hodnoty):
            tlacitka[hodnota] = ttk.Checkbutton(ram, text=hodnota)
            tlacitka[hodnota].state(["!alternate"])  # na začátku nezaškrtnuté
            tlacitka[hodnota].grid(row=i // na_radek, column=i % na_radek, sticky="w", padx=(0, 8))
        return tlacitka

    def precti_policka(self):
        """Vrátí novou položku. Prázdná políčka vynechá, chybu vyvolá jako ValueError."""
        povinne, _ = self.klice()
        polozka = {"typ": self.vybrany_typ()} if self.cast == "pravidla" else {}
        for klic, policko in self.policka.items():
            if isinstance(policko, dict):
                hodnota = [jedna for jedna, tlacitko in policko.items() if tlacitko.instate(["selected"])]
            else:
                hodnota = preved(klic, policko.get())
            if hodnota not in ("", []):  # nula je platný počet
                polozka[klic] = hodnota
            elif klic in povinne:
                raise ValueError(f"Vyplň políčko {POPISKY[klic]}")
        if self.cast != "lekari":
            zkontroluj_hodnoty("Nová položka", polozka, {})
            preved_data(polozka)  # vyvolá chybu, když některé datum neexistuje
        return polozka

    def pridej(self):
        data = self.okno.precti_data()
        try:
            polozka = self.precti_policka()
            if self.cast == "lekari" and polozka["jmeno"] in data["lekari"]:
                raise ValueError(f"Lékař {polozka['jmeno']} už v seznamu je, přidej třeba příjmení")
        except ValueError as chyba:
            self.okno.zprava.set(f"Nepřidáno. {chyba}")
            return
        if self.cast == "lekari":
            data["lekari"][polozka["jmeno"]] = polozka.get("atestace", [])
        else:
            data[self.cast].append(polozka)
        # Na pořadí směn záleží: musí být tak, jak jdou během dne
        data["smeny"].sort(key=lambda smena: smena["nazev"] == "noční")
        self.okno.zapis_data(data)
        self.obnov(data)

    def odeber(self):
        data = self.okno.precti_data()
        vybrane = [int(iid) for iid in self.seznam.selection()]
        for i in sorted(vybrane, reverse=True):  # od konce, aby se ostatním nezměnilo pořadí
            if self.cast == "lekari":
                del data["lekari"][list(data["lekari"])[i]]
            else:
                del data[self.cast][i]
        self.okno.zapis_data(data)
        self.obnov(data)


class Formular:
    """Záložky Lékaři, Směny a Pravidla. Nad směnami je název a období."""

    def __init__(self, okno):
        self.okno = okno
        self.lekari = Zalozka(okno, "lekari", "Lékaři")
        self.smeny = Zalozka(okno, "smeny", "Směny")
        self.pravidla = Zalozka(okno, "pravidla", "Pravidla")
        self.obdobi = {}
        for klic, popisek, sirka in [("nazev", "Název", 28), ("zacatek", "Začátek", 11), ("dny", "Dnů", 5)]:
            ttk.Label(self.smeny.nahore, text=popisek).pack(side="left", padx=(0, 4), pady=(0, 8))
            self.obdobi[klic] = ttk.Entry(self.smeny.nahore, width=sirka)
            self.obdobi[klic].pack(side="left", padx=(0, 10), pady=(0, 8))
            self.obdobi[klic].bind("<KeyRelease>", self.zmen_obdobi)

    def obnov(self):
        data = self.okno.precti_data()
        for zalozka in (self.lekari, self.smeny, self.pravidla):
            zalozka.obnov(data)
        for klic, policko in self.obdobi.items():
            policko.delete(0, "end")
            policko.insert(0, na_cesky(str(data[klic])))

    def zmen_obdobi(self, udalost):
        """Zapíše i nedopsanou hodnotu. Start ji odmítne, místo aby potichu použil starou."""
        data = self.okno.precti_data()
        for klic, policko in self.obdobi.items():
            data[klic] = preved(klic, policko.get())
        if data != self.okno.precti_data():  # třeba Tab nic nezměnil, text tedy zůstane, jak je
            self.okno.zapis_data(data)
