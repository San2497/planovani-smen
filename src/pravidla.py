"""Pravidla plánování. Každé pravidlo je funkce, která vrátí True, když není porušené.

Rozpis je n-tice skupin lékařů, skupina na pozici i slouží směnu smeny[i].
Funkce kontroluje jen naposledy přidanou směnu, protože ty předchozí
už byly zkontrolované ve chvíli, kdy se přidávaly.
"""


def max_za_den(smeny, rozpis, pravidlo):
    """Lékař smí mít za jeden den nejvýš pravidlo["max"] služeb."""
    den = smeny[len(rozpis) - 1].den
    slouzi_dnes = []
    for smena, skupina in zip(smeny, rozpis):
        if smena.den == den:
            slouzi_dnes.extend(skupina)
    return all(slouzi_dnes.count(lekar) <= pravidlo["max"] for lekar in rozpis[-1])


def navaznost(smeny, rozpis, pravidlo):
    """Po směně pravidlo["po"] nesmí lékař další den na směnu pravidlo["nesmi"]."""
    posledni = smeny[len(rozpis) - 1]
    if posledni.nazev != pravidlo["nesmi"]:
        return True
    for smena, skupina in zip(smeny, rozpis):
        if smena.den == posledni.den - 1 and smena.nazev == pravidlo["po"]:
            if set(skupina) & set(rozpis[-1]):
                return False
    return True


# "typ" z JSON -> (funkce, klíče, které pravidlo musí mít)
PRAVIDLA = {
    "max_za_den": (max_za_den, {"max"}),
    "navaznost": (navaznost, {"po", "nesmi"}),
}
