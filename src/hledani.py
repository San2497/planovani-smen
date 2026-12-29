"""Hledání přípustných rozpisů metodou backtracking."""

from itertools import combinations

from pravidla import PRAVIDLA


def je_pripustny(zadani, rozpis):
    for pravidlo in zadani.pravidla:
        funkce = PRAVIDLA[pravidlo["typ"]][0]
        if not funkce(zadani.smeny, rozpis, pravidlo):
            return False
    return True


def hledej(zadani, rozpis=()):
    """Postupně vrací všechny přípustné rozpisy, které začínají daným rozpisem."""
    if len(rozpis) == len(zadani.smeny):
        yield rozpis
        return
    smena = zadani.smeny[len(rozpis)]
    for skupina in combinations(zadani.lekari, smena.pocet):
        novy = rozpis + (skupina,)
        if je_pripustny(zadani, novy):
            yield from hledej(zadani, novy)
