"""Práce s hotovým rozpisem: tabulka po dnech, export do CSV, záskoky a výměny služeb."""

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


def nahrad(rozpis, i, kdo, kym):
    """Vrátí kopii rozpisu, kde na směně s pořadím i slouží místo jednoho lékaře jiný."""
    skupina = tuple(kym if jmeno == kdo else jmeno for jmeno in rozpis[i])
    return rozpis[:i] + (skupina,) + rozpis[i + 1 :]


def plati_od(zadani, rozpis, kontroly, i):
    """Platí rozpis i po změně směny i?

    Změna může porušit pravidlo i později, třeba volno po noční. Proto se
    kontroluje každá směna od změněné až do konce. Dřívějších se změna netýká.
    """
    return all(je_pripustny(zadani, rozpis[:konec], kontroly) for konec in range(i + 1, len(rozpis) + 1))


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
                if plati_od(zadani, nahrad(rozpis, i, chybi, lekar), kontroly, i):
                    nahradnici.append(lekar)
            vysledek.append((smena.nazev, chybi, nahradnici))
    return vysledek


def vymeny(zadani, rozpis, datum):
    """S kým si může lékař prohodit službu z daného dne za službu v jiný den.

    Každý z dvojice odslouží službu toho druhého, počet služeb se tedy nikomu nezmění.
    Vrátí seznam čtveřic (směna, kdo ji chce dát pryč, s kým si ji vymění, směna toho druhého).
    """
    kontroly = priprav_kontroly(zadani)
    sluzby = [(i, lekar) for i, skupina in enumerate(rozpis) for lekar in sorted(skupina)]
    vysledek = []
    for i, kdo in sluzby:
        if zadani.smeny[i].datum != datum:
            continue
        for j, druhy in sluzby:
            if zadani.smeny[j].datum == datum:
                continue  # volno v daný den by tím nezískal
            if kdo in rozpis[j] or druhy in rozpis[i]:
                continue  # jeden člověk nemůže být na směně dvakrát
            novy = nahrad(nahrad(rozpis, i, kdo, druhy), j, druhy, kdo)
            if plati_od(zadani, novy, kontroly, min(i, j)):
                vysledek.append((zadani.smeny[i], kdo, druhy, zadani.smeny[j]))
    return vysledek
