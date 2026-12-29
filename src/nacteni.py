"""Načtení zadání z JSON a jeho kontrola ještě před výpočtem."""

import json
from datetime import date, timedelta
from typing import NamedTuple

from pravidla import PRAVIDLA

KLICE_ZADANI = {"nazev", "zacatek", "dny", "lekari", "smeny", "pravidla"}


class Smena(NamedTuple):
    den: int  # pořadí dne od nuly
    datum: date
    nazev: str
    pocet: int  # kolik lékařů má sloužit


class Zadani(NamedTuple):
    nazev: str
    lekari: dict  # jméno -> seznam kvalifikací
    smeny: list
    pravidla: list


def zkontroluj_klice(kde, objekt, klice):
    """Chybějící i neznámý klíč je chyba, aby se překlep tiše neignoroval."""
    if objekt.keys() != klice:
        raise ValueError(f"{kde}: očekávám klíče {sorted(klice)}, ale je tam {sorted(objekt)}")


def zkontroluj(data):
    zkontroluj_klice("Zadání", data, KLICE_ZADANI)
    if data["dny"] < 1:
        raise ValueError("Počet dnů musí být alespoň 1")
    for smena in data["smeny"]:
        zkontroluj_klice("Směna", smena, {"nazev", "pocet"})
    nazvy_smen = {smena["nazev"] for smena in data["smeny"]}
    for pravidlo in data["pravidla"]:
        typ = pravidlo.get("typ")
        if typ not in PRAVIDLA:
            raise ValueError(f"Neznámé pravidlo {typ!r}, umím jen {sorted(PRAVIDLA)}")
        klice = PRAVIDLA[typ][1]
        zkontroluj_klice(f"Pravidlo {typ}", pravidlo, klice | {"typ"})
        for klic in {"po", "nesmi"} & klice:
            if pravidlo[klic] not in nazvy_smen:
                raise ValueError(f"Pravidlo {typ}: směna {pravidlo[klic]!r} neexistuje")


def nacti(cesta):
    with open(cesta, encoding="utf-8") as soubor:
        data = json.load(soubor)
    zkontroluj(data)
    zacatek = date.fromisoformat(data["zacatek"])
    smeny = []
    for den in range(data["dny"]):
        for smena in data["smeny"]:
            datum = zacatek + timedelta(days=den)
            smeny.append(Smena(den, datum, smena["nazev"], smena["pocet"]))
    return Zadani(data["nazev"], data["lekari"], smeny, data["pravidla"])
