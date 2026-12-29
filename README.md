# Plánování směn v malé nemocnici

Školní projekt. Aplikace hledá přípustné rozpisy denních a nočních služeb lékařů podle zadaných pravidel. Počítá ve více procesech najednou a jde za běhu ovládat.

## Spuštění

Potřebuješ jen Python s knihovnou `tkinter`, která je součástí běžné instalace na Windows. Vyvíjeno a testováno na Pythonu 3.12 ve Windows 11. Nic dalšího se neinstaluje.

Dvakrát klikni na soubor `bin/spustit.bat`, nebo ve složce projektu spusť:

```powershell
python src/main.py
```

Jiné zadání se dá otevřít rovnou:

```powershell
python src/main.py data/vu3.json
```

## Použití

1. Vlevo otevři nebo napiš zadání. **Vložit pravidlo** vloží vzor, ve kterém přepíšeš jména a hodnoty.
2. Vpravo vyber režim (bez omezení, LIMIT, TIMEOUT) a počet procesů.
3. Stiskni **Start**. Sám od sebe se výpočet nikdy nespustí.
4. **Pauza** a **Resume** výpočet zastaví a obnoví.
5. Když změníš zadání nebo nastavení, stiskni **Restart**.
6. Nalezenými rozpisy se listuje šipkami. Oranžové upozornění znamená, že rozpis pravidla splňuje, ale někdo má málo odpočinku nebo přes 48 hodin týdně.
7. Po kliknutí na den v tabulce rozpisu se pod ní ukážou **záskoky**: kdo může nahradit kterého lékaře, aniž by se porušilo pravidlo nebo změnil zbytek rozpisu.
8. **Uložit do CSV…** uloží zobrazený rozpis jako tabulku pro Excel.
9. **Historie** ukáže, co dělaly jednotlivé procesy, i když program spadl.
10. **Ukončit aplikaci** ihned zastaví všechny procesy a zavře okno. Neuložené zadání se ztratí.

## Testy

```powershell
python -m unittest discover test
```

Trvají asi 40 sekund a krátce při nich blikají okna. Výpis `TypeError` je součástí testu pádu, rozhodující je `OK` na konci.

## Složky

| Složka | Obsah |
|---|---|
| `bin` | Spuštění dvojklikem |
| `src` | Zdrojové kódy |
| `test` | Testy |
| `data` | Ukázková zadání |
| `doc` | [Dokumentace](doc/dokumentace.md) včetně formátu zadání a přehledu pravidel |
| `log` | Záznamy výpočtů, vytvoří se sama |
