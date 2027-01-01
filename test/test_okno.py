"""Testy okna. Mačkají skutečná tlačítka, jen místo myši voláním invoke()."""

import gc
import json
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from log import HLAVNI, Log, nova_slozka
from nacteni import nacti
from okno import VZORY, Okno
from pravidla import PRAVIDLA
from rozpis import vymeny

VT2 = KOREN / "data" / "vt2.json"


class TestOkno(unittest.TestCase):
    def otevri(self, ukazka, procesy=3):
        self.zavreno = False
        logy = tempfile.TemporaryDirectory()
        self.addCleanup(logy.cleanup)
        # Skutečný dotaz na neuložené zadání by čekal na myš
        dotaz = patch("okno.messagebox.askyesno", return_value=True)
        self.dotaz = dotaz.start()
        self.addCleanup(dotaz.stop)
        self.okno = Okno(KOREN / "data" / f"{ukazka}.json", logy.name)
        self.okno.procesy.set(str(procesy))
        self.okno.rezim.set("bez")
        self.addCleanup(self.zavri)
        return self.okno

    def zavri(self):
        if not self.zavreno:
            self.okno.ukonci()
        # Zbytky okna musí uklidit hlavní vlákno. Další test by je jinak mohl uklidit
        # ve vlákně, které rozděluje práci, a to Tk nedovolí. Aplikace má okno jen jedno.
        self.okno = None
        gc.collect()

    def cekej(self, podminka, nejdele=20):
        konec = time.monotonic() + nejdele
        while not podminka():
            self.assertLess(time.monotonic(), konec, self.okno.stav.get() + self.okno.zprava.get())
            self.okno.okno.update()
            time.sleep(0.005)

    def stiskni(self, nazev):
        self.assertEqual(str(self.okno.tlacitka[nazev]["state"]), "normal", nazev)
        self.okno.tlacitka[nazev].invoke()

    def povolena(self):
        return {n for n, t in self.okno.tlacitka.items() if str(t["state"]) == "normal"}

    def pridej_pravidlo(self, pravidlo):
        data = json.loads(self.okno.editor.get("1.0", "end"))
        data["pravidla"].append(pravidlo)
        self.okno.editor.delete("1.0", "end")
        self.okno.editor.insert("1.0", json.dumps(data, ensure_ascii=False, indent=2))

    def test_vo1_od_startu_po_vysledek(self):
        o = self.otevri("vo1")
        self.cekej(lambda: o.stav.get().startswith("Připraveno"))
        self.assertIsNone(o.vypocet)  # samo se nic nespustilo
        self.assertEqual(self.povolena(), {"Start", "Ukončit aplikaci"})
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "hotovo")
        self.assertIn("nalezeno 4", o.stav.get())
        self.assertEqual(o.popis_rozpisu.get(), "Rozpis 1 z 4 uložených")
        radky = [o.tabulka_rozpisu.item(i, "values") for i in o.tabulka_rozpisu.get_children()]
        self.assertEqual([radek[0] for radek in radky], ["po 04.01.2027", "út 05.01.2027"])
        for _ in range(9):
            o.listuj(1)  # za poslední rozpis se nedostane
        self.assertEqual(o.popis_rozpisu.get(), "Rozpis 4 z 4 uložených")
        self.assertEqual(self.povolena(), {"Start", "Restart", "Ukončit aplikaci"})

    def test_pauza_resume_a_zmena_pravidel_restartem(self):
        o = self.otevri("vu3")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.nalezeno() > 0)
        self.assertEqual(self.povolena(), {"Pauza", "Restart", "Ukončit aplikaci"})
        self.stiskni("Pauza")
        self.assertEqual(self.povolena(), {"Resume", "Restart", "Ukončit aplikaci"})
        self.stiskni("Resume")
        stary = o.vypocet
        self.pridej_pravidlo({"typ": "zakaz", "lekari": ["Adam"]})
        self.stiskni("Restart")
        self.assertFalse(stary.nekdo_bezi())
        self.cekej(lambda: o.vypocet.rozpisy)
        self.assertNotIn("Adam", {lekar for skupina in o.vypocet.rozpisy[0] for lekar in skupina})
        self.assertIn("Adam 0", o.soucty.get())

    def test_chyba_v_zadani_nezastavi_bezici_vypocet(self):
        o = self.otevri("vu3")
        self.stiskni("Start")
        bezici = o.vypocet
        for text in ('{"nazev": 1,,}', "[]", '{"nazev": "x"}', ""):
            with self.subTest(text=text):
                o.editor.delete("1.0", "end")
                o.editor.insert("1.0", text)
                self.stiskni("Restart")
                self.assertTrue(o.zprava.get())
                self.assertIs(o.vypocet, bezici)
                self.assertEqual(bezici.stav, "běží")

    def test_spatny_typ_a_nastaveni(self):
        o = self.otevri("vo1")
        o.rezim.set("limit")
        o.limit.set("deset")
        self.stiskni("Start")
        self.assertIn("LIMIT", o.zprava.get())
        o.limit.set("2")
        spravne = o.editor.get("1.0", "end")
        o.editor.delete("1.0", "end")
        o.editor.insert("1.0", spravne.replace('"dny": 2', '"dny": "2"'))
        self.stiskni("Start")
        self.assertIn("špatný typ", o.zprava.get())
        o.editor.delete("1.0", "end")
        o.editor.insert("1.0", spravne)
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "limit")
        self.assertEqual((o.vypocet.nalezeno(), o.zprava.get()), (2, ""))

    def test_r5x_rekne_ktery_den(self):
        o = self.otevri("r5x")
        self.stiskni("Start")
        self.assertIn("pá 08.01.2027", o.zprava.get())
        self.assertIn("nespustil", o.stav.get())
        self.assertFalse(o.vypocet.nekdo_bezi())

    def test_vt2_od_noveho_zadani_jen_ze_vzoru(self):
        """Stejná cesta jako u zkoušky: Nové, přepsat jména a vložit pravidla z nabídky."""
        o = self.otevri("vo1")
        o.nove()
        text = o.text_zadani().replace('"JMÉNO": []', ", ".join(f'"{j}": []' for j in ["Adam", "Barbora", "Cyril", "David"]))
        text = text.replace('"DRUHÉ JMÉNO": ["KVALIFIKACE"]', '"Eva": []').replace("Nové zadání", nacti(VT2).nazev)
        zacatek = json.loads(text)["zacatek"]
        o.editor.replace("1.0", "end", text.replace(zacatek, "2027-01-04"))
        pravidla = [
            ("Nejvýš služeb", '"lekari": ["JMÉNO"], "pocet": 3, "obdobi": "týden"', '"pocet": 1, "obdobi": "den"'),
            ("Po směně nesmí", "", ""),
            ("Zákaz služby", '["JMÉNO"], "dny": ["po"], "smena": "noční"', '["Adam"], "dny": ["po", "st"]'),
            ("Zákaz služby", '["JMÉNO"], "dny": ["po"], "smena": "noční"', '["Barbora"], "dny": ["so", "ne"]'),
            ("Zákaz služby", '["JMÉNO"], "dny": ["po"], "smena": "noční"', '["Cyril"], "smena": "denní"'),
            ("Nejméně služeb", "JMÉNO", "David"),
            ("Nejvýš služeb", "JMÉNO", "Eva"),
        ]
        o.editor.mark_set("insert", o.editor.search('"pravidla"', "1.0") + " +1 lines")
        for i, (nazev, puvodni, nove) in enumerate(pravidla):
            o.vloz((",\n" if i else "") + VZORY[nazev].replace(puvodni, nove))
        self.assertEqual(o.precti_zadani(), nacti(VT2))

    def test_upozorneni_na_chybejici_odpocinek(self):
        o = self.otevri("vo1")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "hotovo")
        texty = set()
        for _ in range(4):
            texty.add(o.varovani.get())
            o.listuj(1)
        self.assertIn("", texty)  # některé rozpisy jsou v pořádku
        self.assertTrue(any("bez odpočinku" in text for text in texty))

    def test_ukonceni_zavre_okno_i_procesy(self):
        o = self.otevri("vu3")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.nalezeno() > 0)
        self.stiskni("Ukončit aplikaci")
        self.zavreno = True
        self.assertFalse(o.vypocet.nekdo_bezi())

    def test_historie_ukaze_vypocet_i_jednotlivy_proces(self):
        o = self.otevri("vo1")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "hotovo")
        o.ukaz_historii()
        h = o.historie
        self.assertEqual(h.tabulka_vypoctu.item("0", "values")[2:], ("hotovo", "4"))
        h.tabulka_vypoctu.selection_set("0")
        radky = h.tabulka_zaznamu
        self.cekej(lambda: radky.get_children())

        def kdo():
            return {radky.item(i, "values")[1] for i in radky.get_children()}

        self.assertEqual(len(kdo()), 5)  # hlavní, vlákno a 3 procesy
        self.assertEqual(set(h.proces["values"]), {"všechny"} | kdo())
        h.proces.set("proces 02")
        h.proces.event_generate("<<ComboboxSelected>>")
        self.cekej(lambda: kdo() == {"proces 02"})

    def test_po_padu_okno_upozorni(self):
        with tempfile.TemporaryDirectory() as logy:
            log = Log(nova_slozka(logy), HLAVNI)
            log.zapis("start", nazev="spadlý")
            log.zavri()
            okno = Okno(KOREN / "data" / "vo1.json", logy)
            zprava = okno.zprava.get()
            okno.ukonci()
            del okno
            gc.collect()
        self.assertIn("bez záznamu o konci", zprava)

    def test_ulozeni_a_otevreni_souboru(self):
        """Dialog pro výběr souboru je nahrazený, zbytek je skutečný."""
        o = self.otevri("vu3")
        text = o.editor.get("1.0", "end-1c")
        with tempfile.TemporaryDirectory() as slozka:
            cesta = str(Path(slozka) / "moje zadání.json")
            with patch("okno.filedialog.asksaveasfilename", return_value=cesta):
                o.uloz()
            o.editor.delete("1.0", "end")
            with patch("okno.filedialog.askopenfilename", return_value=cesta):
                o.otevri()
            self.assertEqual(o.editor.get("1.0", "end-1c"), text)
            with patch("okno.filedialog.askopenfilename", return_value=cesta + ".neni"):
                o.otevri()
        self.assertIn("nejde otevřít", o.zprava.get())
        self.assertEqual(o.editor.get("1.0", "end-1c"), text)  # původní text zůstal

    def test_zaskoky_po_kliknuti_na_den(self):
        o = self.otevri("o4v")
        o.rezim.set("limit")
        o.limit.set("2")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "limit" and o.tabulka_rozpisu.get_children())
        self.assertIn("Klikni na den", o.zaskoky.get())
        o.tabulka_rozpisu.selection_set("2027-01-04")
        self.cekej(lambda: o.zaskoky.get().startswith("Záskoky 04.01."))
        self.assertEqual(len(o.zaskoky.get().splitlines()), 6)  # nadpis, 3 denní a 2 noční lékaři
        o.listuj(1)
        self.okno.okno.update()
        self.assertIn("Klikni na den", o.zaskoky.get())  # u jiného rozpisu staré záskoky neplatí

    def test_vymeny_pro_vybrany_den(self):
        o = self.otevri("vo1")
        o.ukaz_vymeny()
        self.assertIn("Nejdřív klikni", o.zprava.get())
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "hotovo" and o.tabulka_rozpisu.get_children())
        o.tabulka_rozpisu.selection_set("2027-01-04")
        o.ukaz_vymeny()
        self.assertEqual(o.zprava.get(), "")
        # Oba lékaři slouží každý den, výměna by tedy jednomu dala dvě služby v jeden den
        self.assertIn("výměn: 0.", o.popis_vymen["text"])

        o.nacti_soubor(VT2)
        o.rezim.set("limit")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "limit" and len(o.tabulka_rozpisu.get_children()) == 7)
        o.tabulka_rozpisu.selection_set("2027-01-06")
        o.ukaz_vymeny()
        self.assertEqual(o.okno_vymen.title(), "Výměny služeb, st 06.01.2027")
        radky = [o.tabulka_vymen.item(i, "values") for i in o.tabulka_vymen.get_children()]
        ocekavane = []
        for smena, kdo, druhy, jina in vymeny(nacti(VT2), o.vypocet.rozpisy[0], date(2027, 1, 6)):
            den = ["po", "út", "st", "čt", "pá", "so", "ne"][jina.datum.weekday()]
            ocekavane.append((kdo, smena.nazev, druhy, f"{den} {jina.datum:%d.%m.} {jina.nazev}"))
        self.assertTrue(radky)
        self.assertEqual(radky, ocekavane)

    def test_na_zacatku_hleda_jen_par_rozpisu(self):
        with tempfile.TemporaryDirectory() as logy:
            okno = Okno(KOREN / "data" / "vo1.json", logy)
            nastaveni = okno.rezim.get(), okno.limit.get()
            okno.ukonci()
            del okno
            gc.collect()
        self.assertEqual(nastaveni, ("limit", "10"))

    def test_neulozene_zadani_se_neztrati_bez_dotazu(self):
        o = self.otevri("vu3")
        self.stiskni("Start")
        o.nove()
        self.dotaz.assert_not_called()  # nic se nezměnilo
        o.nacti_soubor(KOREN / "data" / "vu3.json")
        self.pridej_pravidlo({"typ": "zakaz", "lekari": ["Adam"]})
        text = o.text_zadani()
        self.dotaz.return_value = False  # uživatel odpoví Ne
        o.nove()
        with patch("okno.filedialog.askopenfilename", return_value=str(KOREN / "data" / "vo1.json")):
            o.otevri()
        self.assertEqual(o.text_zadani(), text)
        self.stiskni("Ukončit aplikaci")
        self.assertEqual(self.dotaz.call_count, 3)
        self.assertFalse(o.vypocet.nekdo_bezi())  # procesy skončí hned, na odpověď nečekají
        self.assertTrue(o.okno.winfo_exists())
        with tempfile.TemporaryDirectory() as slozka:
            with patch("okno.filedialog.asksaveasfilename", return_value=str(Path(slozka) / "a.json")):
                o.uloz()
        self.stiskni("Ukončit aplikaci")
        self.zavreno = True
        self.assertEqual(self.dotaz.call_count, 3)  # po uložení se už neptá

    def test_rozpis_podle_stareho_zadani_se_oznaci(self):
        o = self.otevri("vo1")
        self.stiskni("Start")
        self.cekej(lambda: o.vypocet.stav == "hotovo" and o.popis_rozpisu.get())
        self.assertEqual(o.zastarale.get(), "")
        self.pridej_pravidlo({"typ": "nejvyse", "pocet": 1, "obdobi": "den"})
        self.cekej(lambda: "podle původního" in o.zastarale.get())
        self.stiskni("Restart")
        self.cekej(lambda: o.vypocet.stav == "hotovo" and o.popis_rozpisu.get())
        self.assertEqual(o.zastarale.get(), "")

    def test_ulozeni_do_csv(self):
        o = self.otevri("vo1")
        o.uloz_rozpis()
        self.assertIn("Zatím není", o.zprava.get())
        self.stiskni("Start")
        self.cekej(lambda: o.tabulka_rozpisu.get_children())
        with tempfile.TemporaryDirectory() as slozka:
            cesta = Path(slozka) / "rozpis.csv"
            with patch("okno.filedialog.asksaveasfilename", return_value=str(cesta)):
                o.uloz_rozpis()
            radky = cesta.read_text(encoding="utf-8-sig").splitlines()
            with patch("okno.filedialog.asksaveasfilename", return_value=slozka):  # složka místo souboru
                o.uloz_rozpis()
        zobrazene = [o.tabulka_rozpisu.item(i, "values") for i in o.tabulka_rozpisu.get_children()]
        self.assertEqual(radky, ["Den;denní;noční"] + [";".join(radek) for radek in zobrazene])
        self.assertIn("nejde uložit", o.zprava.get())

    def test_kdyz_nejde_zalozit_log_okno_to_rekne(self):
        o = self.otevri("vo1")
        o.logy = KOREN / "README.md"  # soubor místo složky
        self.stiskni("Start")
        self.assertIn("Nejde založit log", o.zprava.get())
        self.assertEqual(o.vypocet.stav, "připraven")

    def test_vzory_odpovidaji_pravidlum(self):
        typy = set()
        for vzor in VZORY.values():
            pravidlo = json.loads(vzor)
            typy.add(pravidlo.pop("typ"))
        self.assertEqual(typy, set(PRAVIDLA))
        for vzor in VZORY.values():
            pravidlo = json.loads(vzor)
            funkce, povinne, nepovinne = PRAVIDLA[pravidlo.pop("typ")]
            self.assertTrue(povinne <= pravidlo.keys() <= povinne | nepovinne)


if __name__ == "__main__":
    unittest.main()
