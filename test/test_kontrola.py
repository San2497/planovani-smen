"""Testy rozšířených pravidel, kontrol před výpočtem a upozornění."""

import random
import sys
import unittest
from itertools import product
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from hledani import hledej
from kontrola import proc_neexistuje, varovani
from nacteni import vytvor_zadani

DENNI, NOCNI = {"nazev": "denní", "pocet": 1}, {"nazev": "noční", "pocet": 1}


def zadani(smeny, pravidla=(), dny=4, lekari="ABC", zacatek="2027-02-01"):
    """Malé zadání, 1. února 2027 je pondělí. Lékař A má kvalifikaci x."""
    return vytvor_zadani({
        "nazev": "test", "zacatek": zacatek, "dny": dny,
        "lekari": {lekar: ["x"] if lekar == "A" else [] for lekar in lekari},
        "smeny": smeny, "pravidla": list(pravidla),
    })


class TestRozsireni(unittest.TestCase):
    def porovnej(self, zadani_testu, je_spravne):
        """Každá směna má jednoho lékaře. Projde všechna obsazení bez pravidel z programu."""
        vsechna = product("ABC", repeat=len(zadani_testu.smeny))
        spravne = {tuple((lekar,) for lekar in r) for r in vsechna if je_spravne(r)}
        nalezene = list(hledej(zadani_testu))
        self.assertTrue(spravne)
        self.assertEqual(len(nalezene), len(spravne))
        self.assertEqual(set(nalezene), spravne)

    def test_nejvys_dve_nocni_za_sebou(self):
        pravidlo = {"typ": "dny_za_sebou", "pocet": 2, "smena": "noční"}
        self.porovnej(
            zadani([DENNI, NOCNI], [pravidlo]),
            lambda r: not r[1] == r[3] == r[5] and not r[3] == r[5] == r[7],
        )

    def test_po_nocni_dva_dny_volna(self):
        def spravne(r):
            for den in range(4):
                nocni = r[2 * den + 1]
                if nocni in r[2 * den + 2 : 2 * den + 6]:  # všechny směny dalších dvou dnů
                    return False
            return True

        self.porovnej(zadani([DENNI, NOCNI], [{"typ": "navaznost", "po": "noční", "dnu": 2}]), spravne)

    def test_jiny_pocet_podle_data(self):
        smeny = [
            {"nazev": "denní", "pocet": 2, "krome": ["2027-02-02"], "do": "2027-02-03"},
            {"nazev": "noční", "pocet": 1},
            {"nazev": "denní", "pocet": 1, "od": "2027-02-02", "do": "2027-02-02"},
            {"nazev": "denní", "pocet": 3, "od": "2027-02-04"},
        ]
        vysledek = [(s.datum.day, s.nazev, s.pocet) for s in zadani(smeny).smeny]
        ocekavane = [(1, 2), (2, 1), (3, 2), (4, 3)]
        self.assertEqual([(d, p) for d, nazev, p in vysledek if nazev == "denní"], ocekavane)
        self.assertEqual([nazev for _, nazev, _ in vysledek], ["denní", "noční"] * 4)  # pořadí dne

    def test_dva_az_tri_lekari(self):
        nalezene = list(hledej(zadani([{"nazev": "denní", "pocet": 2, "max": 3}], dny=2)))
        self.assertEqual(len(set(nalezene)), 16)  # každý den 3 dvojice a 1 trojice
        self.assertEqual({len(skupina) for rozpis in nalezene for skupina in rozpis}, {2, 3})

    def test_chybne_smeny_a_pravidla(self):
        chybne = [
            ([{"nazev": "denní", "pocet": 3, "max": 2}], []),
            ([{"nazev": "denní", "pocet": 1, "od": "2027-03-01"}], []),
            ([DENNI, {"nazev": "denní", "pocet": 2, "od": "2027-02-02"}], []),  # překrývají se
            ([DENNI], [{"typ": "navaznost", "po": "denní", "dnu": 0}]),
        ]
        for smeny, pravidla in chybne:
            with self.subTest(smeny=smeny, pravidla=pravidla), self.assertRaises(ValueError):
                zadani(smeny, pravidla)


class TestKontrola(unittest.TestCase):
    def test_duvody(self):
        tydne = {"obdobi": "týden"}
        pripady = [
            ("celkem potřeba 8", [{"typ": "nejvyse", "pocet": 2, **tydne}]),
            ("na směnu noční", [{"typ": "nejvyse", "pocet": 1, "smena": "noční", **tydne}]),
            ("s kvalifikací x", [
                {"typ": "kvalifikace", "kvalifikace": "x", "pocet": 1},
                {"typ": "nejvyse", "lekari": ["A"], "pocet": 7, **tydne},
            ]),
            ("má mít B aspoň 3", [
                {"typ": "nejmene", "lekari": ["B"], "pocet": 3, **tydne},
                {"typ": "nejvyse", "lekari": ["B"], "pocet": 2, **tydne},
            ]),
            ("je jen 8 míst", [{"typ": "nejmene", "pocet": 3, **tydne}]),
        ]
        for text, pravidla in pripady:
            with self.subTest(text=text):
                self.assertIn(text, proc_neexistuje(zadani([DENNI, NOCNI], pravidla)) or "nic")

    def test_kontrola_nikdy_neodmitne_resitelne_zadani(self):
        """Na náhodných zadáních: když kontrola hlásí důvod, hledání opravdu nic nenajde."""
        nahoda = random.Random(1)
        hlaseno = 0
        for _ in range(600):
            pravidla = []
            for _ in range(nahoda.randint(1, 4)):
                typ = nahoda.choice(["nejvyse", "nejvyse", "nejmene", "zakaz", "kvalifikace"])
                pravidlo = {"typ": typ}
                if typ in ("nejvyse", "nejmene"):
                    pravidlo["pocet"] = nahoda.randint(1, 3)
                    pravidlo["obdobi"] = nahoda.choice(["den", "týden", "vše"])
                if typ == "kvalifikace":
                    pravidlo.update(kvalifikace="x", pocet=1)
                if typ == "zakaz" or (typ != "kvalifikace" and nahoda.random() < 0.5):
                    pravidlo["lekari"] = nahoda.sample("ABC", nahoda.randint(1, 2))
                if nahoda.random() < 0.4:
                    pravidlo["smena"] = nahoda.choice(["denní", "noční"])
                if nahoda.random() < 0.4:
                    pravidlo["dny"] = nahoda.sample(["so", "ne", "po", "út"], 2)
                pravidla.append(pravidlo)
            smeny = [{"nazev": "denní", "pocet": 1, "max": nahoda.randint(1, 2)}, NOCNI]
            pokus = zadani(smeny, pravidla, zacatek="2027-02-06")  # sobota až úterý, dva týdny
            duvod = proc_neexistuje(pokus)
            if duvod is not None:
                hlaseno += 1
                self.assertIsNone(next(hledej(pokus), None), (duvod, pravidla))
        self.assertGreater(hlaseno, 100)

    def test_varovani(self):
        dvousmenny = zadani([DENNI, NOCNI], dny=2)
        a, b, c = ("A",), ("B",), ("C",)
        self.assertEqual(varovani(dvousmenny, (a, b, a, b)), "")
        self.assertIn("bez odpočinku mezi nimi: B", varovani(dvousmenny, (a, b, b, c)))  # noční a denní
        self.assertIn("bez odpočinku mezi nimi: A", varovani(dvousmenny, (a, a, b, c)))  # celý den
        jen_denni = zadani([DENNI], dny=7)
        self.assertEqual(varovani(jen_denni, (a, a, a, a, b, b, b)), "")  # 48 hodin je ještě v pořádku
        self.assertIn("hodin za týden: A", varovani(jen_denni, (a, a, a, a, a, b, b)))


if __name__ == "__main__":
    unittest.main()
