"""Testy na příkladu VO1. Spuštění: python -m unittest discover test"""

import json
import sys
import unittest
from itertools import product
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from hledani import hledej
from nacteni import nacti, vytvor_zadani

VO1 = KOREN / "data" / "vo1.json"
PO_NOCNI = {"typ": "navaznost", "po": "noční", "nesmi": "denní"}


class TestVO1(unittest.TestCase):
    def test_shoda_s_hrubou_silou(self):
        """Zkusí všech 2^4 = 16 obsazení bez použití pravidel z programu."""
        spravne = set()
        for po_den, po_noc, ut_den, ut_noc in product(["Adam", "Barbora"], repeat=4):
            if po_den != po_noc and ut_den != ut_noc:
                spravne.add(((po_den,), (po_noc,), (ut_den,), (ut_noc,)))
        nalezene = list(hledej(nacti(VO1)))
        self.assertEqual(len(nalezene), 4)  # seznam by odhalil i duplicity
        self.assertEqual(set(nalezene), spravne)

    def test_zakaz_denni_po_nocni(self):
        zadani = nacti(VO1)
        zadani.pravidla.append(PO_NOCNI)
        a, b = ("Adam",), ("Barbora",)
        self.assertEqual(sorted(hledej(zadani)), [(a, b, a, b), (b, a, b, a)])

    def test_chybna_pravidla_se_odmitnou(self):
        chybna = [
            {"typ": "nejvic", "pocet": 1, "obdobi": "den"},  # neznámý typ
            {"typ": "nejvyse", "max": 1, "obdobi": "den"},  # špatný klíč
            {"typ": "nejvyse", "pocet": "1", "obdobi": "den"},  # text místo čísla
            {"typ": "nejvyse", "pocet": 1, "obdobi": "mesic"},
            {"typ": "navaznost", "po": "nocni", "nesmi": "denní"},
            {"typ": "zakaz", "lekari": ["Adma"]},
            {"typ": "zakaz", "lekari": "Adam"},  # chybí seznam
            {"typ": "zakaz", "lekari": []},
            {"typ": "zakaz", "lekari": ["Adam"], "dny": ["ut"]},
            {"typ": "zakaz", "lekari": ["Adam"], "od": "2027-02-01"},  # mimo období
            {"typ": "kvalifikace", "kvalifikace": "chirurgie", "pocet": 1},  # nikdo ji nemá
        ]
        for pravidlo in chybna:
            data = json.loads(VO1.read_text(encoding="utf-8"))
            data["pravidla"] = [pravidlo]
            with self.subTest(pravidlo=pravidlo), self.assertRaises(ValueError):
                vytvor_zadani(data)


if __name__ == "__main__":
    unittest.main()
