"""Testy paralelního výpočtu: úplnost, limit, čas, pauza, restart a pád procesu."""

import sys
import tempfile
import time
import unittest
from pathlib import Path

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from hledani import hledej, rozdel_praci
from nacteni import nacti, vytvor_zadani
from vypocet import MAX_ULOZENYCH, Vypocet

PROCESY = 4


def nacti_ukazku(nazev):
    return nacti(KOREN / "data" / f"{nazev}.json")


class TestVypocet(unittest.TestCase):
    def vytvor(self, zadani, limit=None, timeout=None):
        logy = tempfile.TemporaryDirectory()
        self.addCleanup(logy.cleanup)
        vypocet = Vypocet(zadani, PROCESY, limit, timeout, logy.name)
        self.addCleanup(vypocet.ukonci)  # ani neúspěšný test nenechá běžet procesy
        return vypocet

    def cekej(self, vypocet, podminka, nejdele=30):
        konec = time.monotonic() + nejdele
        while not podminka():
            self.assertLess(time.monotonic(), konec, f"nedočkal jsem se, stav {vypocet.stav}")
            vypocet.aktualizuj()
            time.sleep(0.01)

    def dobehni(self, vypocet):
        self.cekej(vypocet, lambda: vypocet.stav not in ("běží", "pauza"))
        self.assertFalse(vypocet.nekdo_bezi())

    def cinnosti(self, vypocet):
        return {radek[0] for radek in vypocet.prehled()}

    def test_ukoly_se_neprekryvaji_a_nic_nechybi(self):
        zadani = nacti_ukazku("vt2")
        zadani = zadani._replace(smeny=zadani.smeny[6:])
        nalezene = []
        for zacatek in rozdel_praci(zadani, 50):
            nalezene.extend(hledej(zadani, zacatek))
        self.assertEqual(len(nalezene), len(set(nalezene)))
        self.assertEqual(set(nalezene), set(hledej(zadani)))

    def test_vo1_da_stejne_rozpisy_jako_jeden_proces(self):
        zadani = nacti_ukazku("vo1")
        vypocet = self.vytvor(zadani, limit=100)  # řešení je méně než limit
        self.assertEqual(vypocet.stav, "připraven")  # bez pokynu se nic nepočítá
        self.assertEqual((vypocet.cas(), vypocet.nalezeno(), vypocet.prehled()), (0, 0, []))
        vypocet.start()
        self.dobehni(vypocet)
        self.assertEqual(vypocet.stav, "hotovo")
        self.assertEqual(sorted(vypocet.rozpisy), sorted(hledej(zadani)))

    def test_pauza_nic_neztrati_ani_nezdvoji(self):
        zadani = nacti_ukazku("vt2")
        zadani = zadani._replace(smeny=zadani.smeny[4:])
        spravne = sum(1 for _ in hledej(zadani))
        vypocet = self.vytvor(zadani)
        vypocet.start()
        self.cekej(vypocet, lambda: vypocet.nalezeno() > 0)
        vypocet.pauza()
        time.sleep(0.3)
        vypocet.pokracuj()
        self.dobehni(vypocet)
        self.assertEqual((vypocet.stav, vypocet.nalezeno()), ("hotovo", spravne))
        self.assertEqual(len(set(vypocet.rozpisy)), min(spravne, MAX_ULOZENYCH))

    def test_limit_je_presny(self):
        vypocet = self.vytvor(nacti_ukazku("vu3"), limit=10)
        for _ in range(3):  # opakovaně, protože o poslední rozpis procesy soutěží
            vypocet.start()
            self.dobehni(vypocet)
            self.assertEqual((vypocet.stav, vypocet.nalezeno()), ("limit", 10))
            self.assertEqual(len(set(vypocet.rozpisy)), 10)

    def test_pauza_zastavi_praci_i_cas_a_timeout_pak_skonci(self):
        vypocet = self.vytvor(nacti_ukazku("vu3"), timeout=2)
        vypocet.start()
        self.cekej(vypocet, lambda: self.cinnosti(vypocet) == {"počítá"})
        vypocet.pauza()
        self.cekej(vypocet, lambda: self.cinnosti(vypocet) == {"pauza"})
        cas, nalezeno = vypocet.cas(), vypocet.nalezeno()
        time.sleep(2.2)  # déle než timeout
        vypocet.aktualizuj()
        self.assertEqual((vypocet.stav, vypocet.cas()), ("pauza", cas))
        self.assertEqual(vypocet.nalezeno(), nalezeno)
        vypocet.pokracuj()
        self.dobehni(vypocet)
        self.assertEqual(vypocet.stav, "timeout")
        self.assertGreater(vypocet.nalezeno(), nalezeno)
        self.assertLess(vypocet.cas(), 3)

    def test_pauza_i_konec_kdyz_se_nic_nenachazi(self):
        """R5X nemá řešení, procesy tedy dlouho jen marně hledají."""
        vypocet = self.vytvor(nacti_ukazku("r5x"))
        vypocet.start()
        self.cekej(vypocet, lambda: self.cinnosti(vypocet) == {"počítá"})
        vypocet.pauza()
        self.cekej(vypocet, lambda: self.cinnosti(vypocet) == {"pauza"}, nejdele=2)
        zacatek = time.monotonic()
        vypocet.ukonci()  # rovnou z pauzy
        self.assertLess(time.monotonic() - zacatek, 0.9)  # tedy bez násilného ukončení
        self.assertEqual((vypocet.stav, vypocet.nalezeno()), ("ukončeno", 0))
        self.assertFalse(vypocet.nekdo_bezi())

    def test_restart_pocita_od_zacatku(self):
        zadani = nacti_ukazku("vt2")
        zadani = zadani._replace(smeny=zadani.smeny[6:])
        vypocet = self.vytvor(zadani)
        vypocet.start()
        self.cekej(vypocet, lambda: vypocet.nalezeno() > 0)
        stari = vypocet.pracovnici
        vypocet.ukonci()
        vypocet.start()
        self.assertFalse(any(pracovnik.is_alive() for pracovnik in stari))
        self.dobehni(vypocet)
        spravne = sum(1 for _ in hledej(zadani))
        self.assertEqual((vypocet.stav, vypocet.nalezeno()), ("hotovo", spravne))

    def test_pad_procesu_se_nevydava_za_uplny_vysledek(self):
        zadani = nacti_ukazku("vt2")
        vypocet = self.vytvor(zadani._replace(smeny=zadani.smeny[4:]))
        vypocet.start()
        self.cekej(vypocet, lambda: self.cinnosti(vypocet) == {"počítá"})
        vypocet.pracovnici[0].kill()
        self.dobehni(vypocet)
        self.assertEqual(vypocet.stav, "chyba")

    def test_velka_nemocnice_nezdrzi_start_ani_konec(self):
        """Už první směna má 593 775 možností, rozdělení práce tedy trvá několik sekund."""
        zadani = vytvor_zadani({
            "nazev": "velká", "zacatek": "2027-02-01", "dny": 7,
            "lekari": {f"L{i}": [] for i in range(30)},
            "smeny": [{"nazev": "denní", "pocet": 6}, {"nazev": "noční", "pocet": 5}],
            "pravidla": [{"typ": "nejvyse", "pocet": 1, "obdobi": "den"}],
        })
        vypocet = self.vytvor(zadani)
        zacatek = time.monotonic()
        vypocet.start()
        self.assertIsNone(vypocet.pocet_ukolu)  # ještě se rozděluje
        self.assertLess(time.monotonic() - zacatek, 1)
        time.sleep(0.5)
        zacatek = time.monotonic()
        vypocet.ukonci()
        self.assertLess(time.monotonic() - zacatek, 1.5)
        self.assertFalse(vypocet.vlakno.is_alive())

    def test_dva_vypocty_najednou_se_neovlivni(self):
        prvni = self.vytvor(nacti_ukazku("vu3"), limit=10)
        druhy = self.vytvor(nacti_ukazku("vo1"))
        prvni.start()
        druhy.start()
        self.dobehni(prvni)
        self.dobehni(druhy)
        self.assertEqual((prvni.stav, prvni.nalezeno()), ("limit", 10))
        self.assertEqual((druhy.stav, druhy.nalezeno()), ("hotovo", 4))

    def test_nesmyslne_nastaveni_se_odmitne(self):
        zadani = nacti_ukazku("vo1")
        for procesy, limit, timeout in [(0, None, None), (1000, None, None), (1, 0, None), (1, None, 0)]:
            with self.assertRaises(ValueError):
                Vypocet(zadani, procesy, limit, timeout)


if __name__ == "__main__":
    unittest.main()
