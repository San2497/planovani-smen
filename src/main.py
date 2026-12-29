"""Spuštění aplikace: python src/main.py [zadani.json]"""

import sys
from pathlib import Path

UKAZKA = Path(__file__).parent.parent / "data" / "vo1.json"


# Podmínka je nutná: každý pracovní proces si tento soubor na Windows načte znovu
# a bez ní by otevřel další okno. Proto se i okno importuje až uvnitř.
if __name__ == "__main__":
    from okno import Okno

    cesta = sys.argv[1] if len(sys.argv) > 1 else UKAZKA
    Okno(cesta).spust()
