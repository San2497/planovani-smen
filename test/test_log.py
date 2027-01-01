"""Testy logu: úplnost záznamů a čitelnost po různých pádech."""

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from log import HLAVNI, precti_vypocet, seznam_vypoctu
from nacteni import nacti
from vypocet import Vypocet

# Samostatný program, který test uprostřed výpočtu násilně ukončí
PROGRAM = """
import sys, time
sys.path.insert(0, sys.argv[1])
from nacteni import nacti
from vypocet import Vypocet
vypocet = Vypocet(nacti(sys.argv[2]), 2, logy=sys.argv[3])
vypocet.start()
while True:
    vypocet.aktualizuj()
    time.sleep(0.05)
"""


class TestLog(unittest.TestCase):
    def setUp(self):
        slozka = tempfile.TemporaryDirectory()
        self.addCleanup(slozka.cleanup)
        self.logy = slozka.name

    def spust(self, zadani, procesy=2):
        self.vypocet = Vypocet(zadani, procesy, logy=self.logy)
        self.addCleanup(self.vypocet.ukonci)
        self.vypocet.start()
        return self.vypocet

    def cekej(self, podminka, nejdele=20):
        konec = time.monotonic() + nejdele
        while not podminka():
            self.assertLess(time.monotonic(), konec, "nedočkal jsem se")
            self.vypocet.aktualizuj()
            time.sleep(0.02)

    def zaznamy(self, udalost, kdo=None):
        vsechny = precti_vypocet(seznam_vypoctu(self.logy)[0][0])
        return [z for z in vsechny if z["udalost"] == udalost and kdo in (None, z["kdo"])]

    def test_kazdy_ukol_zacal_i_skoncil_prave_jednou(self):
        zadani = nacti(KOREN / "data" / "vt2.json")
        vypocet = self.spust(zadani._replace(smeny=zadani.smeny[8:]), procesy=4)
        self.cekej(lambda: vypocet.stav == "hotovo")
        cisla = list(range(1, vypocet.pocet_ukolu + 1))
        self.assertEqual(sorted(z["ukol"] for z in self.zaznamy("úkol začal")), cisla)
        self.assertEqual(sorted(z["ukol"] for z in self.zaznamy("úkol hotový")), cisla)
        slozka, start, konec = seznam_vypoctu(self.logy)[0]
        self.assertEqual((konec["duvod"], konec["nalezeno"]), ("hotovo", vypocet.nalezeno()))
        self.assertEqual(len({z["kdo"] for z in precti_vypocet(slozka)}), 6)  # hlavní, vlákno a 4 procesy

    def test_pauza_je_v_logu_vsech_procesu(self):
        vypocet = self.spust(nacti(KOREN / "data" / "vu3.json"))
        self.cekej(lambda: vypocet.nalezeno() > 0)
        vypocet.pauza()
        self.cekej(lambda: {radek[0] for radek in vypocet.prehled()} == {"pauza"})
        self.cekej(lambda: len(self.zaznamy("pauza")) == 3)
        vypocet.pokracuj()
        self.cekej(lambda: len(self.zaznamy("konec pauzy")) == 2)
        self.assertEqual(len(self.zaznamy("resume", HLAVNI)), 1)

    def test_nasilne_ukonceny_program_zanecha_citelny_log(self):
        prikaz = [sys.executable, "-B", "-c", PROGRAM, str(KOREN / "src"), str(KOREN / "data" / "vu3.json"), self.logy]
        program = subprocess.Popen(prikaz)
        time.sleep(4)
        program.kill()
        program.wait()
        konec = time.monotonic() + 10
        while len(self.zaznamy("hlavní proces zmizel")) < 2 or len(self.zaznamy("konec")) < 2:
            self.assertLess(time.monotonic(), konec, "procesy si pádu nevšimly")
            time.sleep(0.1)
        self.assertIsNone(seznam_vypoctu(self.logy)[0][2])  # hlavní proces konec nezapsal
        self.assertTrue(self.zaznamy("počítá"))  # pravidelný záznam z dlouhého úkolu
        time.sleep(0.5)  # ať procesy zavřou soubory, než se složka smaže

    def test_pad_jednoho_procesu(self):
        vypocet = self.spust(nacti(KOREN / "data" / "r5x.json"))
        self.cekej(lambda: len(self.zaznamy("úkol začal")) >= 2)
        vypocet.pracovnici[0].kill()
        self.cekej(lambda: self.zaznamy("pád procesu"))
        self.assertEqual([z["proces"] for z in self.zaznamy("pád procesu")], [1])

    def test_chyba_v_procesu_se_zapise_i_s_mistem(self):
        """Procesy přitom vypíšou chybu i do konzole. Je vyvolaná schválně."""
        zadani = nacti(KOREN / "data" / "vt2.json")
        rozbita = zadani.smeny[-1]._replace(pocet="x")  # projeví se až v pracovním procesu
        vypocet = self.spust(zadani._replace(smeny=zadani.smeny[:-1] + [rozbita]))
        self.cekej(lambda: vypocet.stav == "chyba")
        chyby = self.zaznamy("chyba")
        self.assertEqual(len(chyby), 2)
        self.assertIn("TypeError", chyby[0]["chyba"])
        self.assertIn("hledani.py", chyby[0]["stopa"])

    def test_useknuty_posledni_radek_nevadi(self):
        vypocet = self.spust(nacti(KOREN / "data" / "vo1.json"))
        self.cekej(lambda: vypocet.stav == "hotovo")
        slozka = seznam_vypoctu(self.logy)[0][0]
        pred = len(precti_vypocet(slozka))
        with open(slozka / "proces 01.jsonl", "ab") as soubor:
            soubor.write('{"cas": "2027-01-04T10:00:00", "kdo": "pro'.encode() + b"\xc4" + b"\0" * 50)
        self.assertEqual(len(precti_vypocet(slozka)), pred)


if __name__ == "__main__":
    unittest.main()
