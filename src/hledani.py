"""Hledání přípustných rozpisů metodou backtracking."""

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


def obsad_dalsi_smenu(zadani, rozpis, kontroly, smi_pokracovat=None):
    """Vrací všechny přípustné rozpisy, které jsou o jednu směnu delší.

    Funkce smi_pokracovat se volá u každé zkoušené skupiny, i když se zrovna nic
    nenachází. Pracovní proces v ní čeká při pauze a vrácením False hledání ukončí.
    """
    smena = zadani.smeny[len(rozpis)]
    lekari = poradi_lekaru(zadani, rozpis)
    for pocet in range(smena.pocet, smena.max + 1):
        for skupina in combinations(lekari, pocet):
            if smi_pokracovat is not None and not smi_pokracovat():
                return
            novy = rozpis + (skupina,)
            if je_pripustny(zadani, novy, kontroly):
                yield novy


def hledej(zadani, rozpis=(), kontroly=None, smi_pokracovat=None):
    """Postupně vrací všechny přípustné rozpisy, které začínají daným rozpisem."""
    if kontroly is None:  # jen první volání, rekurze už je dostane hotové
        kontroly = priprav_kontroly(zadani)
    if len(rozpis) == len(zadani.smeny):
        yield rozpis
        return
    for novy in obsad_dalsi_smenu(zadani, rozpis, kontroly, smi_pokracovat):
        yield from hledej(zadani, novy, kontroly, smi_pokracovat)


def rozdel_praci(zadani, kolik, smi_pokracovat=None):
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
            delsi.extend(obsad_dalsi_smenu(zadani, zacatek, kontroly, smi_pokracovat))
        zacatky = delsi
    return zacatky
