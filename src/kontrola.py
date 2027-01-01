"""Kontroly zadání před výpočtem a upozornění u hotového rozpisu."""

import time
from collections import Counter

from hledani import hledej
from pravidla import DNY

HODIN_NA_SMENU = 12
MAX_HODIN_TYDNE = 48


def neobsaditelne_dny(zadani, nejdele=0.5):
    """Dny, které nejdou obsadit ani samy o sobě. Stačí jeden a rozpis neexistuje.

    Pravidlo "nejmene" se vynechává, protože se dá splnit i v jiných dnech.
    Kontrola trvá nejvýš daný počet sekund. Co se nestihne prokázat, to se nehlásí.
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


def proc_neexistuje(zadani):
    """Důvod, proč rozpis určitě neexistuje, nebo None. None ještě neznamená, že existuje."""
    dny = neobsaditelne_dny(zadani)
    if not dny:
        return None
    return "Nejde obsadit: " + ", ".join(f"{DNY[datum.weekday()]} {datum:%d.%m.%Y}" for datum in dny)


def varovani(zadani, rozpis):
    """Upozorní na rozpis, který pravidla splňuje, ale pro lékaře není bezpečný."""
    # Směny očíslujeme podle času. Sousední čísla znamenají směny hned po sobě.
    # Den má vždy aspoň dvě místa, i když nemocnice nemá noční směny.
    smen_denne = max(2, max(smena.poradi for smena in zadani.smeny) + 1)
    bez_odpocinku = set()
    for i in range(1, len(rozpis)):
        predchozi, smena = zadani.smeny[i - 1], zadani.smeny[i]
        cas_predchozi = predchozi.den * smen_denne + predchozi.poradi
        cas = smena.den * smen_denne + smena.poradi
        if cas - cas_predchozi == 1:
            bez_odpocinku |= set(rozpis[i - 1]) & set(rozpis[i])

    pretizeni = set()
    for lekar in zadani.lekari:
        tydny = Counter(smena.tyden for smena, skupina in zip(zadani.smeny, rozpis) if lekar in skupina)
        if any(sluzeb * HODIN_NA_SMENU > MAX_HODIN_TYDNE for sluzeb in tydny.values()):
            pretizeni.add(lekar)

    texty = []
    if bez_odpocinku:
        texty.append(f"dvě směny bez odpočinku mezi nimi: {', '.join(sorted(bez_odpocinku))}")
    if pretizeni:
        texty.append(f"přes {MAX_HODIN_TYDNE} hodin za týden: {', '.join(sorted(pretizeni))}")
    return "; ".join(texty)
