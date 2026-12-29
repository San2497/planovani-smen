"""Řízení výpočtu: spouští pracovní procesy, pozastavuje je, ukončuje a sbírá výsledky.

Kdo výpočet používá, musí pravidelně volat aktualizuj(). Tam se čtou výsledky,
hlídá časový limit a pozná se konec.
"""

import time
import traceback
from multiprocessing import Array, Event, Queue, Semaphore, Value
from queue import Empty
from threading import Thread

from hledani import rozdel_praci
from log import HLAVNI, LOGY, Log, nova_slozka
from pracovnik import CINNOSTI, SKONCIL, STARTUJE, Pracovnik, Sdilene

UKOLU_NA_PROCES = 20  # víc menších úkolů, aby rychlejší procesy nečekaly na pomalejší
MAX_ULOZENYCH = 1000  # další rozpisy se jen počítají, miliardy by se nevešly do paměti
ROZDELOVANI = "rozdělování"  # název vlákna v logu
MAX_PROCESU = 64  # překlep v počtu procesů nesmí zahltit počítač
CEKANI_NA_KONEC = 1  # sekund, pak se proces ukončí násilím


class Vypocet:
    """Stavy: připraven, běží, pauza a po skončení hotovo, limit, timeout, ukončeno, chyba."""

    def __init__(self, zadani, procesy, limit=None, timeout=None, logy=LOGY):
        if not 1 <= procesy <= MAX_PROCESU:
            raise ValueError(f"Počet procesů musí být od 1 do {MAX_PROCESU}")
        if limit is not None and limit < 1:
            raise ValueError("LIMIT musí být alespoň 1")
        if timeout is not None and timeout <= 0:
            raise ValueError("TIMEOUT musí být větší než 0")
        self.zadani = zadani
        self.procesy = procesy
        self.limit = limit
        self.timeout = timeout
        self.logy = logy
        self.log = None
        self.stav = "připraven"
        self.vynuluj()

    def vynuluj(self):
        self.rozpisy = []
        self.pracovnici = []
        self.spadle = []
        self.pocet_ukolu = None  # nevíme, dokud se práce nerozdělí
        self.odpracovano = 0  # sekundy před poslední pauzou

    def start(self):
        """Začne počítat od začátku. Všechno sdílené vytvoří znovu, nic nezbude z minula."""
        if self.stav in ("běží", "pauza"):
            return
        self.vynuluj()
        slozka = nova_slozka(self.logy)
        self.log = Log(slozka, HLAVNI)
        self.log.zapis(
            "start",
            na_disk=True,
            nazev=self.zadani.nazev,
            procesy=self.procesy,
            limit=self.limit,
            timeout=self.timeout,
            lekari=self.zadani.lekari,
            smeny=self.zadani.smeny,
            pravidla=self.zadani.pravidla,
        )
        self.sdilene = Sdilene(
            zadani=Queue(),
            ukoly=Queue(),
            vysledky=Queue(),
            bezi=Event(),
            konec=Event(),
            zbyva=None if self.limit is None else Value("q", self.limit),
            misto=Semaphore(MAX_ULOZENYCH),
            nalezeno=Array("q", self.procesy, lock=False),
            hotove_ukoly=Array("q", self.procesy, lock=False),
            cinnost=Array("i", [STARTUJE] * self.procesy, lock=False),
        )
        # Nevyzvednuté věci ve frontách nesmí zdržet konec programu
        self.sdilene.zadani.cancel_join_thread()
        self.sdilene.ukoly.cancel_join_thread()
        for _ in range(self.procesy):
            # Jako parametr procesu by velké zadání zdržovalo: start by čekal, až si ho převezme
            self.sdilene.zadani.put(self.zadani)
        self.sdilene.bezi.set()

        for cislo in range(self.procesy):
            pracovnik = Pracovnik(cislo, self.sdilene, slozka)
            pracovnik.start()
            self.pracovnici.append(pracovnik)
        self.rozdavat = True
        self.vlakno = Thread(target=self.rozdavej_ukoly, args=(Log(slozka, ROZDELOVANI),), daemon=True)
        self.vlakno.start()
        self.stav = "běží"
        self.bezi_od = time.monotonic()

    def rozdavej_ukoly(self, log):
        """Rozdělí práci do fronty. Běží ve vlákně, aby při tom okno dál reagovalo."""
        try:
            ukoly = rozdel_praci(self.zadani, self.procesy * UKOLU_NA_PROCES, self.smi_rozdavat)
            if self.rozdavat:
                for ukol in enumerate(ukoly, start=1):  # číslo úkolu je kvůli logu
                    self.sdilene.ukoly.put(ukol)
                self.pocet_ukolu = len(ukoly)
                log.zapis("práce rozdělená", na_disk=True, ukoly=len(ukoly))
        except Exception as chyba:  # počet úkolů zůstane None, výpočet tedy skončí jako chyba
            log.zapis("chyba", na_disk=True, chyba=repr(chyba), stopa=traceback.format_exc())
        for _ in range(self.procesy):
            self.sdilene.ukoly.put(None)  # každý proces dostane svoji značku konce
        log.zavri()

    def smi_rozdavat(self):
        return self.rozdavat

    def cas(self):
        """Čistý čas výpočtu v sekundách, pauza se nepočítá."""
        if self.stav == "běží":
            return self.odpracovano + time.monotonic() - self.bezi_od
        return self.odpracovano

    def pauza(self):
        if self.stav == "běží":
            self.sdilene.bezi.clear()
            self.odpracovano = self.cas()
            self.stav = "pauza"
            self.log.zapis("pauza", na_disk=True, nalezeno=self.nalezeno())

    def pokracuj(self):
        if self.stav == "pauza":
            self.bezi_od = time.monotonic()
            self.stav = "běží"
            self.log.zapis("resume", na_disk=True)
            self.sdilene.bezi.set()

    def ukonci(self, duvod="ukončeno"):
        """Zastaví všechny procesy. Vrátí se, až žádný neběží."""
        if self.stav not in ("běží", "pauza"):
            return
        self.rozdavat = False
        self.sdilene.konec.set()
        self.sdilene.bezi.set()  # probudí pozastavené procesy, aby si všimly konce
        self.vlakno.join()
        nejpozdeji = time.monotonic() + CEKANI_NA_KONEC
        while self.nekdo_bezi() and time.monotonic() < nejpozdeji:
            self.precti_vysledky()  # proces neskončí, dokud neodevzdá svoje výsledky
            time.sleep(0.01)
        self.precti_vysledky()
        self.zaznamenej_pady()
        for pracovnik in self.pracovnici:
            pracovnik.terminate()  # už skončenému procesu nic neudělá
            pracovnik.join()
        self.odpracovano = self.cas()
        self.stav = duvod
        self.log.zapis(
            "konec",
            na_disk=True,
            duvod=duvod,
            nalezeno=self.nalezeno(),
            hotove_ukoly=self.hotovych_ukolu(),
            sekund=round(self.odpracovano, 1),
        )
        self.log.zavri()

    def zaznamenej_pady(self):
        """Proces, který spadl, má nenulový návratový kód. Každý pád se zapíše jednou."""
        for pracovnik in self.pracovnici:
            if pracovnik.exitcode not in (None, 0) and pracovnik not in self.spadle:
                self.spadle.append(pracovnik)
                kod = pracovnik.exitcode
                self.log.zapis("pád procesu", na_disk=True, proces=pracovnik.cislo + 1, kod=kod)

    def nekdo_bezi(self):
        return any(pracovnik.is_alive() for pracovnik in self.pracovnici)

    def precti_vysledky(self):
        while True:
            try:
                self.rozpisy.append(self.sdilene.vysledky.get_nowait())
            except Empty:
                return

    def aktualizuj(self):
        if self.stav not in ("běží", "pauza"):
            return
        # Nejdřív zjistit, jestli někdo běží, a až pak číst. Opačně by mohl
        # poslední proces něco odevzdat mezi tím a výsledek by se ztratil.
        nekdo_bezi = self.nekdo_bezi()
        self.precti_vysledky()
        self.zaznamenej_pady()
        if not nekdo_bezi:
            if self.hotovych_ukolu() == self.pocet_ukolu:
                self.ukonci("hotovo")
            elif self.sdilene.konec.is_set():
                self.ukonci("limit")
            else:
                self.ukonci("chyba")  # některý proces spadl a jeho úkol chybí
        elif self.timeout is not None and self.cas() >= self.timeout:
            self.ukonci("timeout")

    def nalezeno(self):
        return sum(nalezeno for _, _, nalezeno in self.prehled())

    def hotovych_ukolu(self):
        return sum(ukoly for _, ukoly, _ in self.prehled())

    def prehled(self):
        """Pro každý proces: činnost, počet hotových úkolů a nalezených rozpisů."""
        radky = []
        for i, pracovnik in enumerate(self.pracovnici):
            cinnost = CINNOSTI[self.sdilene.cinnost[i]]
            if not pracovnik.is_alive() and self.sdilene.cinnost[i] != SKONCIL:
                cinnost = "zastaven"
            radky.append((cinnost, self.sdilene.hotove_ukoly[i], self.sdilene.nalezeno[i]))
        return radky
