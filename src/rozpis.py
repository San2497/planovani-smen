"""Práce s hotovým rozpisem: tabulka po dnech, export do CSV a záskoky."""

import csv

from hledani import je_pripustny, priprav_kontroly
from pravidla import DNY


def tabulka_po_dnech(zadani, rozpis):
    """Vrátí názvy sloupců a slovník datum -> hodnoty v řádku."""
    nazvy = list(dict.fromkeys(smena.nazev for smena in zadani.smeny))  # bez opakování, v pořadí
    dny = {}  # datum -> {název směny: kdo slouží}
    for smena, skupina in zip(zadani.smeny, rozpis):
        dny.setdefault(smena.datum, {})[smena.nazev] = ", ".join(sorted(skupina))
    radky = {}
    for datum, obsazeni in dny.items():
        den = f"{DNY[datum.weekday()]} {datum:%d.%m.%Y}"
        radky[datum] = [den] + [obsazeni.get(nazev, "—") for nazev in nazvy]
    return ["Den"] + nazvy, radky


def uloz_csv(cesta, zadani, rozpis):
    """Středník a značka na začátku (utf-8-sig) jsou kvůli českému Excelu."""
    sloupce, radky = tabulka_po_dnech(zadani, rozpis)
    with open(cesta, "w", encoding="utf-8-sig", newline="") as soubor:
        zapisovac = csv.writer(soubor, delimiter=";")
        zapisovac.writerow(sloupce)
        zapisovac.writerows(radky.values())


def zaskoky(zadani, rozpis, datum):
    """Kdo může v daný den nahradit jednoho lékaře, když se zbytek rozpisu nezmění.

    Vrátí seznam trojic (název směny, kdo chybí, seznam možných náhradníků).
    """
    kontroly = priprav_kontroly(zadani)
    vysledek = []
    for i, smena in enumerate(zadani.smeny):
        if smena.datum != datum:
            continue
        for chybi in sorted(rozpis[i]):
            nahradnici = []
            for lekar in zadani.lekari:
                if lekar in rozpis[i]:
                    continue
                skupina = tuple(lekar if jmeno == chybi else jmeno for jmeno in rozpis[i])
                novy = rozpis[:i] + (skupina,) + rozpis[i + 1 :]
                # Výměna může porušit pravidlo i později, třeba volno po noční.
                # Proto se kontroluje každá směna od změněné až do konce.
                if all(je_pripustny(zadani, novy[:konec], kontroly) for konec in range(i + 1, len(novy) + 1)):
                    nahradnici.append(lekar)
            vysledek.append((smena.nazev, chybi, nahradnici))
    return vysledek
