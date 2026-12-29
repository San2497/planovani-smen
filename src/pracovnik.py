"""Pracovní proces, který bere úkoly z fronty a hledá v nich rozpisy."""

import signal
import time
import traceback
from multiprocessing import Process, parent_process
from queue import Empty
from typing import Any, NamedTuple

from hledani import hledej, priprav_kontroly
from log import Log

KONTROLA_PO = 1000  # po kolika zkoušených skupinách se proces podívá na pauzu a konec
ZAPIS_PO = 2  # sekundy mezi záznamy při dlouhém úkolu, o víc se výpadkem proudu nepřijde
CINNOSTI = ["startuje", "počítá", "pauza", "skončil"]
STARTUJE, POCITA, PAUZA, SKONCIL = range(4)


class Sdilene(NamedTuple):
    """Všechno, přes co spolu procesy komunikují."""

    zadani: Any  # Queue: pro každý proces jedna kopie zadání
    ukoly: Any  # Queue: dvojice (číslo, začátek rozpisu), každou dostane jen jeden proces
    vysledky: Any  # Queue: nalezené rozpisy pro hlavní proces
    bezi: Any  # Event: zapnutý = počítá se, vypnutý = pauza
    konec: Any  # Event: zapnutý = všichni mají skončit
    zbyva: Any  # Value se zámkem: kolik rozpisů chybí do limitu, nebo None
    misto: Any  # Semaphore: kolik rozpisů se ještě smí uložit do paměti
    # Pole bez zámku: každý proces zapisuje jen na svoje místo, hlavní proces jen čte
    nalezeno: Any
    hotove_ukoly: Any
    cinnost: Any


class Pracovnik(Process):
    def __init__(self, cislo, sdilene, slozka_logu):
        super().__init__(daemon=True)  # daemon: skončí spolu s hlavním procesem
        self.cislo = cislo
        self.sdilene = sdilene
        self.slozka_logu = slozka_logu
        self.kroky = 0
        self.preruseno = False

    def run(self):
        """Tohle běží v novém procesu, ostatní metody se volají odsud."""
        signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C řeší hlavní proces
        self.log = Log(self.slozka_logu, f"proces {self.cislo + 1:02}")
        self.posledni_zapis = time.monotonic()
        self.log.zapis("start", pid=self.pid)
        try:
            self.pracuj()
        except Exception as chyba:
            self.log.zapis("chyba", na_disk=True, chyba=repr(chyba), stopa=traceback.format_exc())
            raise  # proces skončí s chybovým kódem a hlavní proces pozná pád
        self.log.zapis("konec", na_disk=True, nalezeno=self.sdilene.nalezeno[self.cislo])

    def pracuj(self):
        """Bere úkoly z fronty, dokud nedojdou nebo dokud nemá skončit."""
        self.zadani = self.vyzvedni(self.sdilene.zadani)
        if self.zadani is None:
            return
        kontroly = priprav_kontroly(self.zadani)
        self.nastav_cinnost(POCITA)
        while not self.preruseno:
            ukol = self.vyzvedni(self.sdilene.ukoly)
            if ukol is None:  # značka, že úkoly došly
                break
            cislo_ukolu, zacatek = ukol
            self.log.zapis("úkol začal", ukol=cislo_ukolu)
            for rozpis in hledej(self.zadani, zacatek, kontroly, self.smi_pokracovat):
                if not self.zapis(rozpis):
                    self.preruseno = True
                    break
            if not self.preruseno:
                self.sdilene.hotove_ukoly[self.cislo] += 1
                nalezeno = self.sdilene.nalezeno[self.cislo]
                self.log.zapis("úkol hotový", ukol=cislo_ukolu, nalezeno=nalezeno)
        self.nastav_cinnost(SKONCIL)

    def vyzvedni(self, fronta):
        """Počká na další věc z fronty. Vrátí None, když hlavní proces zmizel."""
        while parent_process().is_alive():
            try:
                return fronta.get(timeout=1)
            except Empty:
                pass  # úkoly se ještě rozdělují, zkusíme to znovu
        return None

    def nastav_cinnost(self, cinnost):
        self.sdilene.cinnost[self.cislo] = cinnost

    def smi_pokracovat(self):
        """Při pauze čeká. Vrátí False, když má proces skončit."""
        self.kroky += 1
        if self.kroky % KONTROLA_PO != 0 or self.preruseno:
            return not self.preruseno  # ptát se sdílených událostí po každém kroku by zdržovalo
        if not self.sdilene.bezi.is_set():
            self.cekej_na_konec_pauzy()
        if self.sdilene.konec.is_set():
            self.preruseno = True
        if not parent_process().is_alive():
            self.log.zapis("hlavní proces zmizel", na_disk=True)
            self.sdilene.vysledky.cancel_join_thread()  # výsledky už nemá kdo přečíst
            self.preruseno = True
        if time.monotonic() - self.posledni_zapis >= ZAPIS_PO:
            nalezeno = self.sdilene.nalezeno[self.cislo]
            self.log.zapis("počítá", na_disk=True, nalezeno=nalezeno, kroky=self.kroky)
            self.posledni_zapis = time.monotonic()
        return not self.preruseno

    def cekej_na_konec_pauzy(self):
        self.nastav_cinnost(PAUZA)
        self.log.zapis("pauza", na_disk=True, nalezeno=self.sdilene.nalezeno[self.cislo])
        # wait nezatěžuje procesor, jednou za sekundu ověříme, že hlavní proces žije
        while not self.sdilene.bezi.wait(timeout=1) and parent_process().is_alive():
            pass
        self.nastav_cinnost(POCITA)
        self.log.zapis("konec pauzy")

    def zapis(self, rozpis):
        """Započítá nalezený rozpis. Vrátí False, když se tím hledání končí."""
        posledni = False
        if self.sdilene.zbyva is not None:
            with self.sdilene.zbyva.get_lock():  # zjištění i odečtení musí proběhnout najednou
                if self.sdilene.zbyva.value == 0:
                    return False
                self.sdilene.zbyva.value -= 1
                posledni = self.sdilene.zbyva.value == 0
        self.sdilene.nalezeno[self.cislo] += 1
        if self.sdilene.misto.acquire(block=False):
            self.sdilene.vysledky.put(rozpis)
        if posledni:
            self.sdilene.konec.set()
        return not posledni
