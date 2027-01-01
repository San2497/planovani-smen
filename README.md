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

1. Vlevo napiš zadání. Po spuštění je otevřená ukázka. **Nové** připraví kostru vlastního zadání, **Otevřít…** načte uložené.
   - **Lékaři:** jméno a v hranatých závorkách kvalifikace, třeba `"Adam": ["chirurgie"]`. Bez kvalifikace zůstanou závorky prázdné.
   - **Směny:** název a kolik lékařů slouží. Když je o víkendu potřeba jiný počet, napiš směnu dvakrát: jednou s dny po až pá, podruhé so a ne.
   - **Pravidla:** klikni do prázdného řádku mezi závorky u `pravidla`, vyber **Vložit pravidlo** a přepiš jméno a hodnoty. Mezi pravidly musí být čárka, za posledním ne.
   - Všechny možnosti popisuje [dokumentace](doc/dokumentace.md#5-formát-zadání), i s převodem vět na pravidla.
2. Vpravo vyber, kolik rozpisů hledat: nejvýš zadaný počet (LIMIT), nejdéle zadaný čas (TIMEOUT), nebo vše (bez omezení). Na začátku je nastavených 10 rozpisů. Všech bývají miliony a hledání může trvat velmi dlouho.
3. Stiskni **Start**. Sám od sebe se výpočet nikdy nespustí.
4. **Pauza** výpočet zastaví a **Pokračovat (Resume)** ho obnoví. Nalezené rozpisy si jde prohlížet už během výpočtu.
5. Když změníš zadání nebo nastavení, stiskni **Počítat znovu (Restart)**. Do té doby je u rozpisu upozornění, že je podle původního zadání.
6. Nalezenými rozpisy se listuje šipkami. Oranžové upozornění znamená, že rozpis pravidla splňuje, ale někdo má málo odpočinku nebo přes 48 hodin týdně.
7. Po kliknutí na den v tabulce rozpisu se pod ní ukážou **záskoky**: kdo může nahradit kterého lékaře, aniž by se porušilo pravidlo nebo změnil zbytek rozpisu.
8. **Výměny…** pro vybraný den ukáže, kdo si s kým může službu prohodit za službu v jiný den. Počet služeb se nikomu nezmění. Program výměnu jen navrhne, rozpis sám nepřepíše.
9. **Uložit do CSV…** uloží zobrazený rozpis jako tabulku pro Excel.
10. **Historie** ukáže, co dělaly jednotlivé procesy, i když program spadl.
11. **Ukončit aplikaci** ihned zastaví všechny procesy a zavře okno. Když zadání není uložené, nejdřív se zeptá. Stejně se ptá i **Nové** a **Otevřít…**.

## Testy

```powershell
python -m unittest discover test
```

Trvají asi minutu a krátce při nich blikají okna. Výpis `TypeError` je součástí testu pádu, rozhodující je `OK` na konci.

## Složky

| Složka | Obsah |
|---|---|
| `bin` | Spuštění dvojklikem |
| `src` | Zdrojové kódy |
| `test` | Testy |
| `data` | Ukázková zadání |
| `doc` | [Dokumentace](doc/dokumentace.md) včetně formátu zadání a přehledu pravidel |
| `log` | Záznamy výpočtů, vytvoří se sama |
