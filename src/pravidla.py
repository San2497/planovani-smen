"""Pravidla plánování. Každé pravidlo je funkce, která vrátí True, když není porušené.

Rozpis je n-tice skupin lékařů, skupina na pozici i slouží směnu zadani.smeny[i].
Funkce kontroluje jen naposledy přidanou směnu, protože ty předchozí
už byly zkontrolované ve chvíli, kdy se přidávaly.

Parametr pozice říká, na kterých místech rozpisu jsou směny, kterých se pravidlo
týká ve stejném období. Potřebují ho jen pravidla, která počítají služby nebo dny.
"""

DNY = ["po", "út", "st", "čt", "pá", "so", "ne"]
OBDOBI = ["den", "týden", "vše"]


def tyka_se(pravidlo, smena):
    """Týká se pravidlo této směny? Klíč, který v pravidle chybí, nic neomezuje."""
    if "smena" in pravidlo and smena.nazev != pravidlo["smena"]:
        return False
    if "dny" in pravidlo and DNY[smena.datum.weekday()] not in pravidlo["dny"]:
        return False
    if "od" in pravidlo and smena.datum < pravidlo["od"]:
        return False
    if "do" in pravidlo and smena.datum > pravidlo["do"]:
        return False
    if "krome" in pravidlo and smena.datum in pravidlo["krome"]:
        return False
    return True


def plati_pro(pravidlo, lekar):
    """Platí pravidlo pro lékaře? Bez klíče "lekari" platí pro každého."""
    return "lekari" not in pravidlo or lekar in pravidlo["lekari"]


def pozice_v_obdobi(zadani, pravidlo, aktualni):
    """Pozice směn, kterých se pravidlo týká a jsou ve stejném období jako směna aktualni."""
    obdobi = pravidlo.get("obdobi", "vše")
    pozice = []
    for i, smena in enumerate(zadani.smeny):
        if not tyka_se(pravidlo, smena):
            continue
        if obdobi == "den" and smena.datum != aktualni.datum:
            continue
        if obdobi == "týden" and smena.tyden != aktualni.tyden:
            continue
        pozice.append(i)
    return pozice


def pocet_sluzeb(lekar, rozpis, pozice):
    """Kolik služeb už lékař má na daných pozicích. Neobsazené směny se přeskočí."""
    pocet = 0
    for i in pozice:
        if i < len(rozpis) and lekar in rozpis[i]:
            pocet += 1
    return pocet


def zakaz(zadani, rozpis, pravidlo, pozice):
    """Uvedení lékaři nesmějí sloužit."""
    for lekar in rozpis[-1]:
        if lekar in pravidlo["lekari"]:
            return False
    return True


def nejvyse(zadani, rozpis, pravidlo, pozice):
    """Lékař má za období nejvýš daný počet služeb."""
    for lekar in rozpis[-1]:
        if plati_pro(pravidlo, lekar) and pocet_sluzeb(lekar, rozpis, pozice) > pravidlo["pocet"]:
            return False
    return True


def nejmene(zadani, rozpis, pravidlo, pozice):
    """Lékař má za období aspoň daný počet služeb, nebo ho ještě může stihnout."""
    zbyva = 0  # kolik směn v období ještě není obsazených
    for i in pozice:
        if i >= len(rozpis):
            zbyva += 1
    for lekar in zadani.lekari:
        if plati_pro(pravidlo, lekar):
            if pocet_sluzeb(lekar, rozpis, pozice) + zbyva < pravidlo["pocet"]:
                return False
    return True


def navaznost(zadani, rozpis, pravidlo, pozice):
    """Po směně "po" nesmí lékař dalších "dnu" dnů na směnu "nesmi".

    Bez klíče "dnu" platí jeden den, bez klíče "nesmi" má lékař úplné volno.
    """
    posledni = zadani.smeny[len(rozpis) - 1]
    if "nesmi" in pravidlo and posledni.nazev != pravidlo["nesmi"]:
        return True
    for smena, skupina in zip(zadani.smeny, rozpis):
        rozdil = posledni.den - smena.den
        if smena.nazev == pravidlo["po"] and 1 <= rozdil <= pravidlo.get("dnu", 1):
            for lekar in rozpis[-1]:
                if plati_pro(pravidlo, lekar) and lekar in skupina:
                    return False
    return True


def dny_za_sebou(zadani, rozpis, pravidlo, pozice):
    """Lékař pracuje nejvýš daný počet dnů bez přestávky, s klíčem "smena" jen na této směně."""
    dnes = zadani.smeny[len(rozpis) - 1].den
    for lekar in rozpis[-1]:
        if not plati_pro(pravidlo, lekar):
            continue
        pracovni_dny = []
        for i in pozice:
            if i < len(rozpis) and lekar in rozpis[i]:
                pracovni_dny.append(zadani.smeny[i].den)
        za_sebou = 1  # dnešek
        while dnes - za_sebou in pracovni_dny:  # jdeme zpátky, dokud nenajdeme volný den
            za_sebou += 1
        if za_sebou > pravidlo["pocet"]:
            return False
    return True


def kvalifikace(zadani, rozpis, pravidlo, pozice):
    """Na směně je aspoň daný počet lékařů s danou kvalifikací."""
    pocet = 0
    for lekar in rozpis[-1]:
        if pravidlo["kvalifikace"] in zadani.lekari[lekar]:
            pocet += 1
    return pocet >= pravidlo["pocet"]


def nesmi_spolu(zadani, rozpis, pravidlo, pozice):
    """Z uvedených lékařů smí být na jedné směně nejvýš jeden."""
    pocet = 0
    for lekar in rozpis[-1]:
        if lekar in pravidlo["lekari"]:
            pocet += 1
    return pocet <= 1


def jen_s(zadani, rozpis, pravidlo, pozice):
    """Uvedení lékaři smějí sloužit, jen když je na směně i někdo ze seznamu "s"."""
    slouzi_hlidany = False
    slouzi_doprovod = False
    for lekar in rozpis[-1]:
        if lekar in pravidlo["lekari"]:
            slouzi_hlidany = True
        if lekar in pravidlo["s"]:
            slouzi_doprovod = True
    if slouzi_hlidany and not slouzi_doprovod:
        return False
    return True


# Nepovinné klíče, které vybírají, kterých směn se pravidlo týká
VYBER = {"smena", "dny", "od", "do", "krome"}

# "typ" z JSON -> (funkce, povinné klíče, nepovinné klíče)
# Preference nic nezakazuje, proto nemá funkci. Jen mění pořadí zkoušení v hledani.py.
PRAVIDLA = {
    "zakaz": (zakaz, {"lekari"}, VYBER),
    "nejvyse": (nejvyse, {"pocet", "obdobi"}, VYBER | {"lekari"}),
    "nejmene": (nejmene, {"pocet", "obdobi"}, VYBER | {"lekari"}),
    "navaznost": (navaznost, {"po"}, {"nesmi", "dnu", "lekari"}),
    "dny_za_sebou": (dny_za_sebou, {"pocet"}, {"lekari", "smena"}),
    "kvalifikace": (kvalifikace, {"kvalifikace", "pocet"}, VYBER),
    "nesmi_spolu": (nesmi_spolu, {"lekari"}, VYBER),
    "jen_s": (jen_s, {"lekari", "s"}, VYBER),
    "preference": (None, {"lekari", "smena"}, set()),
}
