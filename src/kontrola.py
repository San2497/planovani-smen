"""Kontroly zadání před výpočtem a upozornění u hotového rozpisu."""

import time

from hledani import hledej
from pravidla import DNY, plati_pro, tyka_se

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


def rozdel_na_obdobi(smeny, obdobi):
    """Rozdělí směny do skupin po dnech, týdnech, nebo je nechá v jedné skupině."""
    skupiny = {}
    for smena in smeny:
        if obdobi == "den":
            klic = smena.datum
        elif obdobi == "týden":
            klic = smena.tyden
        else:
            klic = "celé období"
        skupiny.setdefault(klic, []).append(smena)
    return skupiny


def nejvic_sluzeb(zadani, lekar, smeny):
    """Kolik z daných směn může lékař nejvýš sloužit podle zákazů a pravidel "nejvyse".

    Je to horní odhad. Ve skutečnosti může mít služeb méně, ale nikdy ne více.
    """
    volne = []
    for smena in smeny:
        zakazana = False
        for pravidlo in zadani.pravidla:
            if pravidlo["typ"] == "zakaz" and plati_pro(pravidlo, lekar) and tyka_se(pravidlo, smena):
                zakazana = True
        if not zakazana:
            volne.append(smena)

    odhad = len(volne)
    for pravidlo in zadani.pravidla:
        if pravidlo["typ"] == "nejvyse" and plati_pro(pravidlo, lekar):
            omezene = [smena for smena in volne if tyka_se(pravidlo, smena)]
            soucet = len(volne) - len(omezene)
            for skupina in rozdel_na_obdobi(omezene, pravidlo["obdobi"]).values():
                soucet += min(len(skupina), pravidlo["pocet"])
            odhad = min(odhad, soucet)
    return odhad


def nedostatek_lekaru(zadani):
    """Najde týden nebo celé období, kde lékaři dohromady nestačí. Vrátí popis, nebo None."""
    for obdobi in ("týden", "vše"):
        for smeny in rozdel_na_obdobi(zadani.smeny, obdobi).values():
            # Každá potřeba: popis, kterých směn se týká, kdo ji může plnit, kolik služeb chybí
            potreby = [("celkem", smeny, zadani.lekari, sum(smena.pocet for smena in smeny))]
            for nazev in {smena.nazev for smena in smeny}:
                stejne = [smena for smena in smeny if smena.nazev == nazev]
                pocet = sum(smena.pocet for smena in stejne)
                potreby.append((f"na směnu {nazev}", stejne, zadani.lekari, pocet))
            for pravidlo in zadani.pravidla:
                if pravidlo["typ"] == "kvalifikace":
                    nazev = pravidlo["kvalifikace"]
                    maji = [lekar for lekar in zadani.lekari if nazev in zadani.lekari[lekar]]
                    jeho = [smena for smena in smeny if tyka_se(pravidlo, smena)]
                    potreby.append((f"s kvalifikací {nazev}", jeho, maji, pravidlo["pocet"] * len(jeho)))
            for popis, jeho, lekari, potreba in potreby:
                kapacita = sum(nejvic_sluzeb(zadani, lekar, jeho) for lekar in lekari)
                if kapacita < potreba:
                    return (
                        f"Od {smeny[0].datum:%d.%m.} do {smeny[-1].datum:%d.%m.} je {popis} potřeba "
                        f"{potreba} služeb, ale lékaři jich smějí mít nejvýš {kapacita}"
                    )
    return None


def nesplnitelne_minimum(zadani):
    """Najde pravidlo "nejmene", které nejde splnit. Vrátí popis, nebo None."""
    for pravidlo in zadani.pravidla:
        if pravidlo["typ"] != "nejmene":
            continue
        jeho = [smena for smena in zadani.smeny if tyka_se(pravidlo, smena)]
        lekari = [lekar for lekar in zadani.lekari if plati_pro(pravidlo, lekar)]
        for smeny in rozdel_na_obdobi(jeho, pravidlo["obdobi"]).values():
            kdy = f"Od {smeny[0].datum:%d.%m.} do {smeny[-1].datum:%d.%m.}"
            for lekar in lekari:
                muze = nejvic_sluzeb(zadani, lekar, smeny)
                if muze < pravidlo["pocet"]:
                    return f"{kdy} má mít {lekar} aspoň {pravidlo['pocet']} služeb, ale smí nejvýš {muze}"
            mist = sum(smena.max for smena in smeny)
            if pravidlo["pocet"] * len(lekari) > mist:
                return f"{kdy} je jen {mist} míst, na požadované minimum služeb to nestačí"
    return None


def proc_neexistuje(zadani):
    """Důvod, proč rozpis určitě neexistuje, nebo None. None ještě neznamená, že existuje."""
    dny = neobsaditelne_dny(zadani)
    if dny:
        popis = ", ".join(f"{DNY[datum.weekday()]} {datum:%d.%m.%Y}" for datum in dny)
        return f"Nejde obsadit: {popis}"
    return nedostatek_lekaru(zadani) or nesplnitelne_minimum(zadani)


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
        slouzi = [smena for smena, skupina in zip(zadani.smeny, rozpis) if lekar in skupina]
        for tyden in rozdel_na_obdobi(slouzi, "týden").values():
            if len(tyden) * HODIN_NA_SMENU > MAX_HODIN_TYDNE:
                pretizeni.add(lekar)

    texty = []
    if bez_odpocinku:
        texty.append(f"dvě směny bez odpočinku mezi nimi: {', '.join(sorted(bez_odpocinku))}")
    if pretizeni:
        texty.append(f"přes {MAX_HODIN_TYDNE} hodin za týden: {', '.join(sorted(pretizeni))}")
    return "; ".join(texty)
