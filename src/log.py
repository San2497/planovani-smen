"""Záznam činnosti procesů, který zůstane na disku i po pádu programu nebo počítače.

Každý výpočet má vlastní složku a v ní každý proces vlastní soubor. Do souboru
tak píše jen jeden proces a není potřeba žádný zámek. Kdyby proces spadl
se zamčeným zámkem, ostatní by na něj čekali navždy.

Jeden řádek souboru je jeden záznam v JSON. Když pád uřízne poslední řádek,
všechny předchozí jdou dál přečíst.
"""

import json
import os
from datetime import datetime
from pathlib import Path

LOGY = Path(__file__).parent.parent / "log"
HLAVNI = "hlavní"


def nova_slozka(logy):
    """Název podle času a čísla procesu, takže se dva spuštěné programy nepohádají."""
    slozka = Path(logy) / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}_{os.getpid()}"
    slozka.mkdir(parents=True)
    return slozka


class Log:
    def __init__(self, slozka, kdo):
        self.kdo = kdo
        self.soubor = open(Path(slozka) / f"{kdo}.jsonl", "a", encoding="utf-8")

    def zapis(self, udalost, na_disk=False, **podrobnosti):
        """Připíše záznam.

        flush předá záznam Windows, takže přežije pád programu. Výpadek proudu
        přežije až po fsync, který počká na skutečný zápis na disk. Je pomalejší,
        proto se používá jen u důležitých a pravidelných záznamů.
        """
        zaznam = {"cas": datetime.now().isoformat(sep=" ", timespec="milliseconds"), "kdo": self.kdo}
        zaznam["udalost"] = udalost
        zaznam.update(podrobnosti)
        try:
            self.soubor.write(json.dumps(zaznam, ensure_ascii=False, default=str) + "\n")
            self.soubor.flush()
            if na_disk:
                os.fsync(self.soubor.fileno())
        except OSError:
            pass  # třeba plný disk, kvůli logu se výpočet nezastaví

    def zavri(self):
        self.soubor.close()


def precti_soubor(cesta):
    """Vrátí záznamy z jednoho souboru. Poškozené řádky přeskočí."""
    zaznamy = []
    with open(cesta, encoding="utf-8", errors="replace") as soubor:
        for radek in soubor:
            try:
                zaznamy.append(json.loads(radek))
            except ValueError:
                continue
    return zaznamy


def precti_vypocet(slozka):
    """Záznamy všech procesů jednoho výpočtu seřazené podle času."""
    zaznamy = []
    for cesta in Path(slozka).glob("*.jsonl"):
        zaznamy.extend(precti_soubor(cesta))
    return sorted(zaznamy, key=lambda zaznam: zaznam["cas"])


def seznam_vypoctu(logy):
    """Od nejnovějšího: (složka, záznam o startu, záznam o konci nebo None)."""
    vypocty = []
    for cesta in sorted(Path(logy).glob(f"*/{HLAVNI}.jsonl"), reverse=True):
        start = konec = None
        for zaznam in precti_soubor(cesta):
            if zaznam["udalost"] == "start":
                start = zaznam
            if zaznam["udalost"] == "konec":
                konec = zaznam
        if start is not None:
            vypocty.append((cesta.parent, start, konec))
    return vypocty


def shrnuti(zaznamy):
    """Pro každý proces, co dělal naposledy. U spadlého výpočtu je to stav před pádem."""
    procesy = {}
    for zaznam in zaznamy:
        proces = procesy.setdefault(zaznam["kdo"], {"hotove": 0, "rozdelany": "", "nalezeno": ""})
        proces["cas"] = zaznam["cas"]
        proces["udalost"] = zaznam["udalost"]
        if "nalezeno" in zaznam:
            proces["nalezeno"] = zaznam["nalezeno"]
        if zaznam["udalost"] == "úkol začal":
            proces["rozdelany"] = zaznam["ukol"]
        if zaznam["udalost"] == "úkol hotový":
            proces["rozdelany"] = ""
            proces["hotove"] += 1
    return procesy
