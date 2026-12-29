"""Dočasné spuštění z příkazové řádky: python src/main.py data/vo1.json"""

import sys

from hledani import hledej
from nacteni import nacti

DNY = ["po", "út", "st", "čt", "pá", "so", "ne"]


def main():
    if len(sys.argv) != 2:
        sys.exit("Použití: python src/main.py <zadani.json>")
    try:
        zadani = nacti(sys.argv[1])
    except (OSError, ValueError) as chyba:
        sys.exit(f"Zadání nejde načíst: {chyba}")

    print(zadani.nazev)
    pocet = 0
    for rozpis in hledej(zadani):
        pocet += 1
        print(f"\nRozpis {pocet}")
        for smena, skupina in zip(zadani.smeny, rozpis):
            print(f"  {DNY[smena.datum.weekday()]} {smena.datum} {smena.nazev}: {', '.join(skupina)}")
    print(f"\nPočet přípustných rozpisů: {pocet}")


if __name__ == "__main__":
    main()
