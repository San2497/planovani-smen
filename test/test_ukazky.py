"""Testy na příkladech VT2, VU3, O4V a R5X.

Podmínky jsou tu napsané znovu podle vět ze zadání, bez funkcí z pravidla.py.
Chyba v pravidle se tak nemůže schovat tím, že by byla i v testu.
"""

import sys
import time
import unittest
from collections import Counter
from datetime import date
from itertools import combinations, islice, product
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from hledani import hledej
from kontrola import neobsaditelne_dny
from nacteni import nacti, vytvor_zadani

DATA = KOREN / "data"


def pocet_vt2(dny):
    """Spočítá rozpisy VT2 den po dni bez jejich vypisování.

    Pamatuje si jen to, co ovlivní další dny: kdo měl noční a kolik služeb
    mají David a Eva. Dny jsou čísla od pondělí (0) do neděle (6).
    """
    stavy = Counter({(None, 0, 0): 1})
    for den in dny:
        dalsi = Counter()
        for (mel_nocni, david, eva), kolik in stavy.items():
            for denni, nocni in product(["Adam", "Barbora", "Cyril", "David", "Eva"], repeat=2):
                slouzi = {denni, nocni}
                if denni == nocni or denni == mel_nocni or denni == "Cyril":
                    continue
                if "Adam" in slouzi and den in (0, 2) or "Barbora" in slouzi and den in (5, 6):
                    continue
                dalsi[nocni, david + ("David" in slouzi), eva + ("Eva" in slouzi)] += kolik
        stavy = dalsi
    return sum(kolik for (_, david, eva), kolik in stavy.items() if david >= 2 and eva <= 3)


def vu3_v_poradku(rozpis):
    chirurgove = {"Adam", "Barbora", "Cyril", "Gabriela"}
    for den in range(len(rozpis) // 2):
        denni, nocni = set(rozpis[2 * den]), set(rozpis[2 * den + 1])
        if len(denni) != 2 or len(nocni) != 2 or denni & nocni or "Hana" in nocni:
            return False
        for smena in (denni, nocni):
            if not smena & chirurgove or {"Barbora", "Cyril"} <= smena:
                return False
            if "David" in smena and not smena & {"Adam", "Gabriela"}:
                return False
            if "Eva" in smena and den in (1, 3) or "Filip" in smena and den in (5, 6):
                return False
        if den > 0 and "Gabriela" in nocni and "Gabriela" in rozpis[2 * den - 1]:
            return False
    return True


class TestUkazky(unittest.TestCase):
    def test_vt2_pocet(self):
        """Středa až neděle. Celý týden trvá minuty, proto není součástí testů."""
        zadani = nacti(DATA / "vt2.json")
        zadani = zadani._replace(smeny=zadani.smeny[4:])
        rozpisy = list(hledej(zadani))
        self.assertEqual(len(rozpisy), pocet_vt2(range(2, 7)))
        self.assertEqual(len(set(rozpisy)), len(rozpisy))

    def test_vu3_deset_rozpisu(self):
        rozpisy = list(islice(hledej(nacti(DATA / "vu3.json")), 10))
        ruzne = {tuple(frozenset(skupina) for skupina in rozpis) for rozpis in rozpisy}
        self.assertEqual(len(ruzne), 10)
        for rozpis in rozpisy:
            self.assertEqual(len(rozpis), 14)
            self.assertTrue(vu3_v_poradku(rozpis))

    def test_vu3_uplnost(self):
        """Pondělí a úterý: porovná hledání se všemi 28^4 = 614 656 obsazeními."""
        zadani = nacti(DATA / "vu3.json")
        zadani = zadani._replace(smeny=zadani.smeny[:4])
        dvojice = list(combinations(zadani.lekari, 2))
        spravne = sum(vu3_v_poradku(rozpis) for rozpis in product(dvojice, repeat=4))
        self.assertEqual(sum(1 for _ in hledej(zadani)), spravne)

    def test_o4v_rozpis(self):
        zadani = nacti(DATA / "o4v.json")
        rozpis = next(hledej(zadani))
        self.assertEqual(len(rozpis), 56)
        dny_gabriely = set()
        hana_denni = set()
        for den in range(28):
            denni, nocni = set(rozpis[2 * den]), set(rozpis[2 * den + 1])
            vikend = den % 7 in (5, 6)
            self.assertEqual((len(denni), len(nocni)), (2 if vikend else 3, 2))
            self.assertFalse(denni & nocni)
            if 7 <= den < 14:
                self.assertNotIn("Adam", denni | nocni)
            if den in (0, 7, 14):  # poslední pondělí v lednu 2027 je den 21
                self.assertNotIn("Barbora", denni | nocni)
            if den < 14:
                self.assertNotIn("Cyril", nocni)
            if not vikend:
                self.assertFalse({"Eva", "Filip"} <= denni or {"Eva", "Filip"} <= nocni)
            if "Gabriela" in denni | nocni:
                dny_gabriely.add(den)
            if "Hana" in denni:
                hana_denni.add(den // 7)
        self.assertLessEqual(sum("David" in skupina for skupina in rozpis), 8)
        self.assertEqual(hana_denni, {0, 1, 2, 3})
        for den in range(25):
            self.assertFalse({den, den + 1, den + 2, den + 3} <= dny_gabriely)

    def test_r5x_nejde_v_patek(self):
        self.assertEqual(neobsaditelne_dny(nacti(DATA / "r5x.json")), [date(2027, 1, 8)])

    def test_kontrola_dnu_ma_casovy_strop(self):
        """Den, který nejde obsadit, ale důkaz by trval dlouho. Okno mezitím nesmí zamrznout."""
        zadani = vytvor_zadani({
            "nazev": "velká", "zacatek": "2027-01-04", "dny": 1,
            "lekari": {f"L{i}": [] for i in range(16)},
            "smeny": [{"nazev": nazev, "pocet": 3} for nazev in "abcdef"],
            "pravidla": [{"typ": "nejvyse", "pocet": 1, "obdobi": "den"}],
        })
        zacatek = time.monotonic()
        self.assertEqual(neobsaditelne_dny(zadani, nejdele=0.3), [])
        self.assertLess(time.monotonic() - zacatek, 2)

    def test_resitelne_ukazky_projdou_kontrolou_dnu(self):
        for soubor in ("vo1", "vt2", "vu3", "o4v"):
            with self.subTest(soubor=soubor):
                self.assertEqual(neobsaditelne_dny(nacti(DATA / f"{soubor}.json")), [])

    def test_pocitaci_pravidla_hrubou_silou(self):
        """Pátek až středa, jeden lékař denně: 3^6 = 729 obsazení, hranice týdne je uvnitř."""
        zadani = vytvor_zadani({
            "nazev": "test", "zacatek": "2027-01-08", "dny": 6,
            "lekari": {"A": [], "B": [], "C": []},
            "smeny": [{"nazev": "denní", "pocet": 1}],
            "pravidla": [
                {"typ": "dny_za_sebou", "pocet": 2},
                {"typ": "nejmene", "lekari": ["A"], "pocet": 1, "obdobi": "týden"},
                {"typ": "nejvyse", "lekari": ["B"], "pocet": 2, "obdobi": "vše"},
                {"typ": "zakaz", "lekari": ["C"], "dny": ["so", "ne", "po"], "krome": ["2027-01-10"]},
            ],
        })
        spravne = set()
        for r in product("ABC", repeat=6):
            trikrat = any(r[i] == r[i + 1] == r[i + 2] for i in range(4))
            if not trikrat and "A" in r[:3] and "A" in r[3:] and r.count("B") <= 2:
                if r[1] != "C" and r[3] != "C":
                    spravne.add(tuple((lekar,) for lekar in r))
        self.assertTrue(spravne)
        self.assertEqual(set(hledej(zadani)), spravne)


if __name__ == "__main__":
    unittest.main()
