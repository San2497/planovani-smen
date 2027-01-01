"""Testy načítání souboru a výběru směn, kterých se pravidlo týká."""

import sys
import tempfile
import unittest
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from nacteni import nacti, precti_data, vytvor_zadani
from pravidla import tyka_se

VO1 = (KOREN / "data" / "vo1.json").read_text(encoding="utf-8")


class TestNacteni(unittest.TestCase):
    def nacti_bajty(self, bajty):
        with tempfile.TemporaryDirectory() as slozka:
            cesta = Path(slozka) / "zadani.json"
            cesta.write_bytes(bajty)
            return nacti(cesta)

    def test_soubor_z_poznamkoveho_bloku(self):
        """Poznámkový blok umí na začátek souboru přidat značku BOM."""
        self.assertEqual(self.nacti_bajty(VO1.encode("utf-8-sig")), vytvor_zadani(precti_data(VO1)))

    def test_spatne_kodovani_se_odmitne(self):
        with self.assertRaises(ValueError):
            self.nacti_bajty(VO1.encode("cp1250"))

    def test_dva_lekari_stejneho_jmena(self):
        with self.assertRaisesRegex(ValueError, "Adam"):
            precti_data(VO1.replace("Barbora", "Adam"))

    def test_smeny_se_odmitnou(self):
        chybne = [
            [],
            [{"nazev": "denní", "pocet": -1}],
            [{"nazev": "denní", "pocet": 1}, {"nazev": "denní", "pocet": 2}],
            [{"nazev": "denní", "pocet": 1, "dny": ["so"]}],  # období je jen po a út
        ]
        for smeny in chybne:
            with self.subTest(smeny=smeny), self.assertRaises(ValueError):
                vytvor_zadani({
                    "nazev": "test", "zacatek": "2027-01-04", "dny": 2,
                    "lekari": {"Adam": []}, "smeny": smeny, "pravidla": [],
                })

    def test_hlaseni_rekne_kde_je_chyba(self):
        pokusy = [
            ('"zacatek": "2027-01-04"', '"zacatek": "2027-02-31"', "'2027-02-31' není platné datum"),
            ('"Adam": []', '"Petr": []', "'lekari' je 'Adam', což zadání nezná"),
            ('"typ": "zakaz"', '"typ": "zakas"', "Neznámé pravidlo 'zakas'"),
            ('"lekari": ["Adam"]}', '"lekari": "Adam"}', "'lekari' musí být seznam"),
            ('"lekari": ["Adam"]}', '"lekar": ["Adam"]}', "chybí klíč 'lekari'"),
            ('"lekari": {"Adam": [], "Eva": []}', '"lekari": {}', "žádného lékaře"),
        ]
        spravne = """{"nazev": "test", "zacatek": "2027-01-04", "dny": 2, "lekari": {"Adam": [], "Eva": []},
            "smeny": [{"nazev": "denní", "pocet": 1}], "pravidla": [{"typ": "zakaz", "lekari": ["Adam"]}]}"""
        vytvor_zadani(precti_data(spravne))
        for puvodni, chybne, hlaseni in pokusy:
            with self.subTest(hlaseni=hlaseni), self.assertRaisesRegex(ValueError, hlaseni):
                self.assertIn(puvodni, spravne)
                vytvor_zadani(precti_data(spravne.replace(puvodni, chybne)))

    def test_vyber_smen(self):
        """Leden 2027 začíná v pátek, období je pondělí 4. až neděle 17."""
        def dny(**vyber):
            zadani = vytvor_zadani({
                "nazev": "test", "zacatek": "2027-01-04", "dny": 14, "lekari": {"Adam": []},
                "smeny": [{"nazev": "denní", "pocet": 1}, {"nazev": "noční", "pocet": 1}],
                "pravidla": [{"typ": "zakaz", "lekari": ["Adam"], **vyber}],
            })
            pravidlo = zadani.pravidla[0]
            return [(s.datum.day, s.nazev[0]) for s in zadani.smeny if tyka_se(pravidlo, s)]

        self.assertEqual(len(dny()), 28)
        self.assertEqual(dny(smena="noční", od="2027-01-16"), [(16, "n"), (17, "n")])
        self.assertEqual(dny(do="2027-01-04"), [(4, "d"), (4, "n")])
        self.assertEqual(dny(dny=["po"], krome=["2027-01-11"]), [(4, "d"), (4, "n")])


if __name__ == "__main__":
    unittest.main()
