"""Hledání přípustných rozpisů metodou backtracking."""

import time
from collections import Counter
from itertools import combinations

from pravidla import PRAVIDLA, pozice_v_obdobi, tyka_se

NECHTENA_SMENA = 3  # o kolik služeb vytíženější se zdá lékař, který by radši jinou směnu


def priprav_kontroly(zadani):
    """Pro každou směnu předem vybere pravidla, která se jí týkají.

    Při hledání by se totéž zjišťovalo znovu u každého z milionů rozpisů.
    """
    kontroly = []
    for smena in zadani.smeny:
        pro_smenu = []
        for pravidlo in zadani.pravidla:
            funkce = PRAVIDLA[pravidlo["typ"]][0]
            if funkce and tyka_se(pravidlo, smena):
                pro_smenu.append((funkce, pravidlo, pozice_v_obdobi(zadani, pravidlo, smena)))
        kontroly.append(pro_smenu)
    return kontroly


def je_pripustny(zadani, rozpis, kontroly):
    for funkce, pravidlo, pozice in kontroly[len(rozpis) - 1]:
        if not funkce(zadani, rozpis, pravidlo, pozice):
            return False
    return True


def poradi_lekaru(zadani, rozpis):
    """Nejdřív zkoušíme méně vytížené lékaře, aby první nalezené rozpisy byly spravedlivé."""
    smena = zadani.smeny[len(rozpis)]
    vytizeni = Counter(lekar for skupina in rozpis for lekar in skupina)
    for pravidlo in zadani.pravidla:
        if pravidlo["typ"] == "preference" and pravidlo["smena"] != smena.nazev:
            for lekar in pravidlo["lekari"]:
                vytizeni[lekar] += NECHTENA_SMENA
    return sorted(zadani.lekari, key=lambda lekar: vytizeni[lekar])


def obsad_dalsi_smenu(zadani, rozpis, kontroly):
    """Vrací všechny přípustné rozpisy, které jsou o jednu směnu delší."""
    smena = zadani.smeny[len(rozpis)]
    for skupina in combinations(poradi_lekaru(zadani, rozpis), smena.pocet):
        novy = rozpis + (skupina,)
        if je_pripustny(zadani, novy, kontroly):
            yield novy


def hledej(zadani, rozpis=(), kontroly=None, smi_pokracovat=None):
    """Postupně vrací všechny přípustné rozpisy, které začínají daným rozpisem.

    Funkce smi_pokracovat se volá po každém kroku, i když se zrovna nic nenachází.
    Pracovní proces v ní čeká při pauze a vrácením False hledání ukončí.
    """
    if kontroly is None:  # jen první volání, rekurze už je dostane hotové
        kontroly = priprav_kontroly(zadani)
    if len(rozpis) == len(zadani.smeny):
        yield rozpis
        return
    for novy in obsad_dalsi_smenu(zadani, rozpis, kontroly):
        if smi_pokracovat is not None and not smi_pokracovat():
            return
        yield from hledej(zadani, novy, kontroly, smi_pokracovat)


def rozdel_praci(zadani, kolik):
    """Vrátí aspoň tolik různých začátků rozpisu, pokud jich tolik existuje.

    Každý rozpis má právě jeden začátek dané délky. Když každý začátek zpracuje
    jeden proces, nic se nepočítá dvakrát a nic se nevynechá.
    """
    kontroly = priprav_kontroly(zadani)
    zacatky = [()]
    for _ in zadani.smeny:
        if len(zacatky) >= kolik:
            break
        delsi = []
        for zacatek in zacatky:
            delsi.extend(obsad_dalsi_smenu(zadani, zacatek, kontroly))
        zacatky = delsi
    return zacatky


def neobsaditelne_dny(zadani, nejdele=1):
    """Dny, které nejdou obsadit ani samy o sobě. Stačí jeden a rozpis neexistuje.

    Pravidlo "nejmene" se vynechává, protože se dá splnit i v jiných dnech.
    Kontrola trvá přibližně nejvýš daný počet sekund. Co se nestihne prokázat, to se nehlásí.
    """
    konec = time.monotonic() + nejdele

    def je_cas():
        return time.monotonic() < konec

    pravidla = [pravidlo for pravidlo in zadani.pravidla if pravidlo["typ"] != "nejmene"]
    dny = []
    for datum in sorted({smena.datum for smena in zadani.smeny}):
        smeny = [smena for smena in zadani.smeny if smena.datum == datum]
        jeden_den = zadani._replace(smeny=smeny, pravidla=pravidla)
        nalezeny = next(hledej(jeden_den, smi_pokracovat=je_cas), None)
        if not je_cas():
            break  # hledání skončilo předčasně, takže nic nedokazuje
        if nalezeny is None:
            dny.append(datum)
    return dny
