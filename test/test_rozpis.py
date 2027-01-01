"""Testy práce s hotovým rozpisem."""

import sys
import unittest
from itertools import islice
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from hledani import hledej
from nacteni import nacti, vytvor_zadani
from rozpis import vymeny, zaskoky


class TestZaskoky(unittest.TestCase):
    def test_vt2_proti_seznamu_vsech_rozpisu(self):
        """Náhradník je správný právě tehdy, když je rozpis po výměně mezi všemi přípustnými."""
        zadani = nacti(KOREN / "data" / "vt2.json")
        zadani = zadani._replace(smeny=zadani.smeny[:8])  # čtyři dny, všech rozpisů je pak málo
        vsechny = set(hledej(zadani))
        nalezeno = 0
        for rozpis in islice(vsechny, 40):
            for datum in {smena.datum for smena in zadani.smeny}:
                for nazev, chybi, nahradnici in zaskoky(zadani, rozpis, datum):
                    i = [(s.datum, s.nazev) for s in zadani.smeny].index((datum, nazev))
                    self.assertEqual(rozpis[i], (chybi,))
                    spravne = []
                    for lekar in zadani.lekari:
                        if lekar != chybi and rozpis[:i] + ((lekar,),) + rozpis[i + 1 :] in vsechny:
                            spravne.append(lekar)
                    self.assertEqual(nahradnici, spravne)
                    nalezeno += len(nahradnici)
        self.assertGreater(nalezeno, 0)

    def test_vymena_nesmi_porusit_pozdejsi_smenu(self):
        zadani = vytvor_zadani({
            "nazev": "test", "zacatek": "2027-02-01", "dny": 2,
            "lekari": {"A": [], "B": [], "C": []},
            "smeny": [{"nazev": "denní", "pocet": 1}, {"nazev": "noční", "pocet": 1}],
            "pravidla": [
                {"typ": "nejvyse", "pocet": 1, "obdobi": "den"},
                {"typ": "navaznost", "po": "noční", "nesmi": "denní"},
            ],
        })
        rozpis = (("A",), ("B",), ("C",), ("A",))
        prvni_den = zaskoky(zadani, rozpis, zadani.smeny[0].datum)
        # Za B v noci nemůže A (slouží ve dne) ani C (slouží ráno po noční)
        self.assertEqual(prvni_den, [("denní", "A", ["C"]), ("noční", "B", [])])


class TestVymeny(unittest.TestCase):
    def over(self, zadani, kolik_rozpisu):
        """Zkusí prohodit každé dvě služby. Výměna je správná, jen když vznikne některý ze všech rozpisů."""

        def bez_poradi(rozpis):
            return tuple(frozenset(skupina) for skupina in rozpis)

        vsechny = {bez_poradi(rozpis) for rozpis in hledej(zadani)}
        nalezeno = odmitnuto = 0
        for rozpis in islice(hledej(zadani), 0, None, max(1, len(vsechny) // kolik_rozpisu)):
            for datum in {smena.datum for smena in zadani.smeny}:
                spravne = set()
                for i, prvni in enumerate(zadani.smeny):
                    for j, druha in enumerate(zadani.smeny):
                        if prvni.datum != datum or druha.datum == datum:
                            continue
                        for a in set(rozpis[i]) - set(rozpis[j]):
                            for b in set(rozpis[j]) - set(rozpis[i]):
                                novy = list(bez_poradi(rozpis))
                                novy[i] = novy[i] - {a} | {b}
                                novy[j] = novy[j] - {b} | {a}
                                if tuple(novy) in vsechny:
                                    spravne.add((prvni, a, b, druha))
                                else:
                                    odmitnuto += 1
                vysledek = vymeny(zadani, rozpis, datum)
                self.assertEqual(len(vysledek), len(set(vysledek)))
                self.assertEqual(set(vysledek), spravne)
                nalezeno += len(vysledek)
        self.assertGreater(nalezeno, 0)
        self.assertGreater(odmitnuto, 0)

    def test_vt2_proti_seznamu_vsech_rozpisu(self):
        zadani = nacti(KOREN / "data" / "vt2.json")
        self.over(zadani._replace(smeny=zadani.smeny[:8]), 40)

    def test_dva_lekari_na_smene(self):
        zadani = nacti(KOREN / "data" / "vu3.json")
        self.over(zadani._replace(smeny=zadani.smeny[:3]), 40)  # po denní, po noční, út denní


if __name__ == "__main__":
    unittest.main()
