"""Testy práce s hotovým rozpisem."""

import sys
import unittest
from itertools import islice
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from hledani import hledej
from nacteni import nacti, vytvor_zadani
from rozpis import zaskoky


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


if __name__ == "__main__":
    unittest.main()
