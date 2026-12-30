"""Testy formuláře. Vyplňují skutečná políčka a mačkají skutečná tlačítka."""

import gc
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

KOREN = Path(__file__).parent.parent
sys.path.insert(0, str(KOREN / "src"))

from formular import POPISKY, TYPY, na_text
from nacteni import nacti, vytvor_zadani
from okno import Okno
from pravidla import PRAVIDLA

UKAZKY = ["vo1", "vt2", "vu3", "o4v", "r5x"]


def cesky(text):
    return f"{date.fromisoformat(text):%d.%m.%Y}"


class TestFormular(unittest.TestCase):
    def setUp(self):
        logy = tempfile.TemporaryDirectory()
        self.addCleanup(logy.cleanup)
        dotaz = patch("okno.messagebox.askyesno", return_value=True)  # nečekat na myš
        dotaz.start()
        self.addCleanup(dotaz.stop)
        self.okno = Okno(KOREN / "data" / "vo1.json", logy.name)
        self.formular = self.okno.formular

    def tearDown(self):
        self.okno.ukonci()
        self.okno = self.formular = None
        gc.collect()  # důvod je v test_okno.py

    def data(self):
        return json.loads(self.okno.editor.get("1.0", "end"))

    def stiskni(self, zalozka, nazev):
        for prvek in zalozka.ram_policek.master.winfo_children():
            if prvek.winfo_class() == "TButton" and prvek["text"] == nazev:
                prvek.invoke()

    def vypln(self, zalozka, polozka):
        """Vyplní políčka podle položky zapsané v JSON a stiskne Přidat."""
        polozka = dict(polozka)
        if "typ" in polozka:
            zalozka.typ.current(list(TYPY).index(polozka.pop("typ")))
            zalozka.typ.event_generate("<<ComboboxSelected>>")
            self.okno.okno.update()
        for klic, hodnota in polozka.items():
            policko = zalozka.policka[klic]
            if isinstance(policko, dict):
                for jedna in hodnota:
                    policko[jedna].invoke()
                continue
            if klic in ("od", "do"):
                hodnota = cesky(hodnota)
            if klic == "krome":
                hodnota = ", ".join(cesky(den) for den in hodnota)
            if policko.winfo_class() == "TCombobox":
                self.assertIn(hodnota, policko["values"])
                policko.set(hodnota)
            else:
                policko.insert(0, hodnota)
        self.stiskni(zalozka, "Přidat")

    def napis_obdobi(self, klic, text):
        policko = self.formular.obdobi[klic]
        policko.delete(0, "end")
        policko.insert(0, text)
        self.formular.zmen_obdobi(None)

    def vety(self, zalozka):
        return [zalozka.seznam.item(i, "values")[0] for i in zalozka.seznam.get_children()]

    def test_ukazky_jdou_naklikat_od_nuly(self):
        """Z prázdného formuláře musí vzniknout totéž zadání jako ze souboru."""
        for ukazka in UKAZKY:
            with self.subTest(ukazka=ukazka):
                cesta = KOREN / "data" / f"{ukazka}.json"
                vzor = json.loads(cesta.read_text(encoding="utf-8"))
                self.okno.nove()
                self.napis_obdobi("nazev", vzor["nazev"])
                self.napis_obdobi("zacatek", cesky(vzor["zacatek"]))
                self.napis_obdobi("dny", str(vzor["dny"]))
                for jmeno, atestace in vzor["lekari"].items():
                    self.vypln(self.formular.lekari, {"jmeno": jmeno, "atestace": ", ".join(atestace)})
                for smena in vzor["smeny"]:
                    self.vypln(self.formular.smeny, smena)
                for pravidlo in vzor["pravidla"]:
                    self.vypln(self.formular.pravidla, pravidlo)
                self.assertEqual(self.okno.zprava.get(), "")
                self.assertEqual(vytvor_zadani(self.data()), nacti(cesta))

    def test_text_z_formulare_nic_neztrati(self):
        for ukazka in UKAZKY:
            data = json.loads((KOREN / "data" / f"{ukazka}.json").read_text(encoding="utf-8"))
            self.assertEqual(json.loads(na_text(data)), data)
        prazdne = {"lekari": {}, "smeny": [], "neznámý": {"a": [1]}, 'uvozovky "': None}
        self.assertEqual(json.loads(na_text(prazdne)), prazdne)

    def test_kazde_pravidlo_a_klic_ma_popis(self):
        self.assertEqual(set(TYPY), set(PRAVIDLA))
        for _, povinne, nepovinne in PRAVIDLA.values():
            self.assertLessEqual(povinne | nepovinne, set(POPISKY))

    def test_vety(self):
        self.okno.nacti_soubor(KOREN / "data" / "o4v.json")
        self.assertEqual(self.vety(self.formular.smeny), [
            "denní: lékařů 3 (jen ve dnech po, út, st, čt, pá)",
            "denní: lékařů 2 (jen ve dnech so, ne)",
            "noční: lékařů 2",
        ])
        self.assertEqual(self.vety(self.formular.pravidla), [
            "každý: nejvýš 1× za den",
            "Adam: nesmí sloužit (platí od 11.01.2027; platí do 17.01.2027)",
            "Barbora: nesmí sloužit (jen ve dnech po; neplatí ve dnech 25.01.2027)",
            "Cyril: nesmí sloužit (směna noční; platí do 17.01.2027)",
            "David: nejvýš 8× za celé období",
            "Eva, Filip: nesmí sloužit spolu (jen ve dnech po, út, st, čt, pá)",
            "Gabriela: nejvýš 3 dnů za sebou",
            "Hana: aspoň 1× za týden (směna denní)",
            "Ivan: raději noční",
            "Jana: raději denní",
        ])
        self.okno.nacti_soubor(KOREN / "data" / "vu3.json")
        vety = self.vety(self.formular.pravidla)
        self.assertIn("Na směně aspoň 1× chirurgie", vety)
        self.assertIn("David: jen společně s někým z: Adam, Gabriela", vety)
        self.assertIn("Gabriela: po směně noční je zakázaná noční směna, dnů: 1", vety)

    def test_chybna_polozka_se_neprida(self):
        pred = self.data()
        pokusy = [
            (self.formular.lekari, {"jmeno": " "}, "Vyplň políčko Jméno"),
            (self.formular.lekari, {"jmeno": "Adam"}, "už v seznamu je"),
            (self.formular.smeny, {"nazev": "denní"}, "Vyplň políčko Počet"),
            (self.formular.smeny, {"nazev": "denní", "pocet": "dva"}, "celé číslo"),
            (self.formular.pravidla, {"typ": "zakaz", "dny": ["po"]}, "Vyplň políčko Lékaři"),
        ]
        for zalozka, polozka, hlaseni in pokusy:
            with self.subTest(polozka=polozka):
                self.formular.obnov()
                self.vypln(zalozka, polozka)
                self.assertIn(hlaseni, self.okno.zprava.get())
                self.assertEqual(self.data(), pred)
        self.vypln(self.formular.pravidla, {"typ": "zakaz", "lekari": ["Adam"]})
        self.assertEqual(self.okno.zprava.get(), "")
        self.formular.pravidla.policka["lekari"]["Adam"].invoke()
        self.formular.pravidla.policka["od"].insert(0, "31.2.2027")
        self.stiskni(self.formular.pravidla, "Přidat")
        self.assertIn("'31.2.2027' není platné datum", self.okno.zprava.get())

    def test_nula_je_platny_pocet(self):
        self.vypln(self.formular.pravidla, {"typ": "nejvyse", "lekari": ["Adam"], "pocet": 0, "obdobi": "vše"})
        self.assertEqual(self.data()["pravidla"][-1]["pocet"], 0)

    def test_odebrani(self):
        pravidla = self.formular.pravidla
        self.vypln(pravidla, {"typ": "zakaz", "lekari": ["Adam"], "dny": ["po"]})
        self.vypln(pravidla, {"typ": "zakaz", "lekari": ["Barbora"], "dny": ["út"]})
        self.formular.lekari.seznam.selection_set("0")
        self.stiskni(self.formular.lekari, "Odebrat vybrané")
        self.assertEqual(list(self.data()["lekari"]), ["Barbora"])
        self.assertIn("'Nesmí sloužit': v políčku Lékaři je 'Adam'", self.okno.zprava.get())  # pravidlo o něm zůstalo
        pravidla.seznam.selection_set("0", "1")
        self.stiskni(pravidla, "Odebrat vybrané")
        self.assertEqual(self.vety(pravidla), ["Barbora: nesmí sloužit (jen ve dnech út)"])
        self.assertEqual(self.okno.zprava.get(), "")

    def test_denni_smena_je_vzdy_pred_nocni(self):
        self.okno.nove()
        self.vypln(self.formular.smeny, {"nazev": "noční", "pocet": 1})
        self.vypln(self.formular.smeny, {"nazev": "denní", "pocet": 2})
        self.assertEqual([smena["nazev"] for smena in self.data()["smeny"]], ["denní", "noční"])

    def test_pruchod_obdobim_bez_zmeny_neprepise_text(self):
        """Tab taky vyvolá zmen_obdobi. Nesmí to vypadat jako neuložená změna."""
        self.okno.nacti_soubor(KOREN / "data" / "o4v.json")
        self.formular.zmen_obdobi(None)
        self.assertEqual(self.okno.text_zadani(), self.okno.ulozeny_text)

    def test_nove_zadani_radi_co_doplnit(self):
        self.okno.nove()
        self.assertIn("přidej ho v záložce Lékaři", self.okno.zprava.get())
        self.vypln(self.formular.lekari, {"jmeno": "Adam"})
        self.assertIn("přidej ji v záložce Směny", self.okno.zprava.get())

    def test_nedopsane_obdobi_start_odmitne(self):
        for klic, text in [("zacatek", "4.1."), ("dny", ""), ("dny", "x")]:
            with self.subTest(klic=klic, text=text):
                self.okno.nacti_soubor(KOREN / "data" / "vo1.json")
                self.napis_obdobi(klic, text)
                self.assertIn("Zatím nejde spustit", self.okno.zprava.get())
                self.okno.tlacitka["Start"].invoke()
                self.assertIsNone(self.okno.vypocet)

    def test_chyba_v_textu_otevre_zalozku_s_textem(self):
        o = self.okno
        spravny = o.editor.get("1.0", "end")
        for text in ("{", "[]", '{"nazev": "x"}', spravny.replace("nejvyse", "nejvic")):
            with self.subTest(text=text[:20]):
                o.editor.replace("1.0", "end", text)
                o.zalozky.select(0)
                o.obnov_formular()
                self.assertEqual(o.zalozky.select(), str(o.ram_textu))
                self.assertIn("Zatím nejde spustit", o.zprava.get())
        o.editor.replace("1.0", "end", spravny.replace("Barbora", "Berta"))
        o.zalozky.select(0)
        o.obnov_formular()
        self.assertEqual(self.vety(self.formular.lekari)[1], "Berta: bez kvalifikace")


if __name__ == "__main__":
    unittest.main()
