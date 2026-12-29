"""Načtení zadání z JSON a jeho kontrola ještě před výpočtem."""

import json
from datetime import date, timedelta
from typing import NamedTuple

from pravidla import DNY, OBDOBI, PRAVIDLA, tyka_se

KLICE_ZADANI = {"nazev", "zacatek", "dny", "lekari", "smeny", "pravidla"}
SEZNAMY = {"lekari", "s", "dny", "krome"}  # klíče, jejichž hodnota musí být seznam
CISLA = {"pocet": 0, "max": 1, "dnu": 1}  # klíče s celým číslem a jejich nejmenší hodnota


class Smena(NamedTuple):
    den: int  # pořadí dne od nuly
    datum: date
    tyden: date  # pondělí týdne, do kterého směna patří
    nazev: str
    poradi: int  # kolikátá je během dne, od nuly
    pocet: int  # kolik lékařů musí sloužit nejméně
    max: int  # a kolik jich smí být nejvíc


class Zadani(NamedTuple):
    nazev: str
    lekari: dict  # jméno -> seznam kvalifikací
    smeny: list
    pravidla: list


def zkontroluj_klice(kde, objekt, povinne, nepovinne):
    """Překlep v klíči je chyba, aby se část zadání tiše neignorovala."""
    for klic in povinne:
        if klic not in objekt:
            raise ValueError(f"{kde}: chybí klíč {klic!r}")
    for klic in objekt:
        if klic not in povinne and klic not in nepovinne:
            raise ValueError(f"{kde}: neznámý klíč {klic!r}")


def zkontroluj_hodnoty(kde, objekt, povolene):
    """Slovník povolene říká, jaké hodnoty smí mít který klíč, třeba jména lékařů."""
    for klic, hodnota in objekt.items():
        if klic in SEZNAMY and not isinstance(hodnota, list):
            raise ValueError(f"{kde}: {klic!r} musí být seznam v hranatých závorkách")
        if hodnota == []:
            raise ValueError(f"{kde}: {klic!r} je prázdný seznam, takže by nic neurčoval")
        if klic not in SEZNAMY and isinstance(hodnota, list):
            raise ValueError(f"{kde}: {klic!r} nesmí být seznam")
        if klic in CISLA and (type(hodnota) is not int or hodnota < CISLA[klic]):
            raise ValueError(f"{kde}: {klic!r} musí být celé číslo, nejméně {CISLA[klic]}")
        if klic in povolene:
            hodnoty = hodnota if klic in SEZNAMY else [hodnota]
            for jedna in hodnoty:
                if jedna not in povolene[klic]:
                    raise ValueError(f"{kde}: neznámá hodnota {jedna!r} v {klic!r}")


def preved_data(objekt):
    """Vrátí kopii pravidla nebo směny, kde jsou data převedená z textu."""
    objekt = dict(objekt)
    if "od" in objekt:
        objekt["od"] = date.fromisoformat(objekt["od"])
    if "do" in objekt:
        objekt["do"] = date.fromisoformat(objekt["do"])
    if "krome" in objekt:
        objekt["krome"] = [date.fromisoformat(den) for den in objekt["krome"]]
    return objekt


def vytvor_smeny(data):
    """Rozepíše směny na jednotlivé dny v pořadí, v jakém se budou obsazovat."""
    zacatek = date.fromisoformat(data["zacatek"])
    nazvy = []  # názvy směn tak, jak jdou během dne za sebou
    smeny = []
    pouzite = []  # dvojice (datum, název), aby šla poznat směna zadaná dvakrát
    for popis in data["smeny"]:
        popis = preved_data(popis)
        nazev = popis["nazev"]
        nejvic = popis.get("max", popis["pocet"])
        if nejvic < popis["pocet"]:
            raise ValueError(f"Směna {nazev!r}: 'max' nesmí být menší než 'pocet'")
        if nazev not in nazvy:
            nazvy.append(nazev)
        pred = len(smeny)
        for den in range(data["dny"]):
            datum = zacatek + timedelta(days=den)
            pondeli = datum - timedelta(days=datum.weekday())
            smena = Smena(den, datum, pondeli, nazev, nazvy.index(nazev), popis["pocet"], nejvic)
            if not tyka_se(popis, smena):
                continue
            if (datum, nazev) in pouzite:
                raise ValueError(f"Směna {nazev!r} je {datum} zadaná dvakrát")
            pouzite.append((datum, nazev))
            smeny.append(smena)
        if len(smeny) == pred:
            raise ValueError(f"Směna {nazev!r} nepřipadá na žádný den, zkontroluj dny a data")
    if not smeny:
        raise ValueError("Zadání neobsahuje žádnou směnu")
    smeny.sort(key=lambda smena: (smena.den, smena.poradi))
    return smeny


def nacti_pravidlo(pravidlo, povolene, smeny):
    """Zkontroluje pravidlo a převede v něm data z textu."""
    typ = pravidlo.get("typ")
    if typ not in PRAVIDLA:
        raise ValueError(f"Neznámé pravidlo {typ!r}, umím jen {sorted(PRAVIDLA)}")
    funkce, povinne, nepovinne = PRAVIDLA[typ]
    zkontroluj_klice(f"Pravidlo {typ}", pravidlo, povinne | {"typ"}, nepovinne)
    zkontroluj_hodnoty(f"Pravidlo {typ}", pravidlo, povolene)

    pravidlo = preved_data(pravidlo)
    for smena in smeny:
        if tyka_se(pravidlo, smena):
            return pravidlo
    raise ValueError(f"Pravidlo {typ} se netýká žádné směny, zkontroluj dny a data")


def vytvor_zadani(data):
    """Z dat načtených z JSON vytvoří zkontrolované Zadani."""
    zkontroluj_klice("Zadání", data, KLICE_ZADANI, set())
    lekari = data["lekari"]
    kvalifikace = []
    for seznam in lekari.values():
        kvalifikace.extend(seznam)
    povolene = {
        "lekari": lekari,
        "s": lekari,
        "dny": DNY,
        "obdobi": OBDOBI,
        "kvalifikace": kvalifikace,
    }

    nazvy = []
    for smena in data["smeny"]:
        zkontroluj_klice("Směna", smena, {"nazev", "pocet"}, {"max", "dny", "od", "do", "krome"})
        zkontroluj_hodnoty("Směna", smena, povolene)
        nazvy.append(smena["nazev"])
    for klic in ("smena", "po", "nesmi"):
        povolene[klic] = nazvy

    smeny = vytvor_smeny(data)
    pravidla = []
    for pravidlo in data["pravidla"]:
        pravidla.append(nacti_pravidlo(pravidlo, povolene, smeny))
    return Zadani(data["nazev"], lekari, smeny, pravidla)


def bez_opakovani(dvojice):
    """JSON by z opakovaného klíče tiše nechal jen poslední, třeba ze dvou Adamů jednoho."""
    objekt = {}
    for klic, hodnota in dvojice:
        if klic in objekt:
            raise ValueError(f"{klic!r} je na jednom místě zadání dvakrát")
        objekt[klic] = hodnota
    return objekt


def precti_text(text):
    return vytvor_zadani(json.loads(text, object_pairs_hook=bez_opakovani))


def nacti(cesta):
    with open(cesta, encoding="utf-8-sig") as soubor:  # sig: snese i značku z Poznámkového bloku
        return precti_text(soubor.read())
