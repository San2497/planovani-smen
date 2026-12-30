# Dokumentace: Plánování směn v malé nemocnici

| | |
|---|---|
| Autor | Hung San Nguyen |
| Kontakt | hung.san7450@gmail.com |
| Škola | SPŠE Ječná |
| Datum vypracování | 30. 12. 2026 |
| Druh práce | Školní projekt |

Obsah:

1. [Požadavky](#1-požadavky)
2. [Architektura](#2-architektura)
3. [Běh aplikace](#3-běh-aplikace)
4. [Synchronizace procesů](#4-synchronizace-procesů)
5. [Formát zadání](#5-formát-zadání)
6. [Konfigurace](#6-konfigurace)
7. [Instalace a spuštění](#7-instalace-a-spuštění)
8. [Chybové stavy](#8-chybové-stavy)
9. [Log](#9-log)
10. [Testování](#10-testování)
11. [Závislosti a rozhraní](#11-závislosti-a-rozhraní)
12. [Autorství a licence](#12-autorství-a-licence)
13. [Verze a známá omezení](#13-verze-a-známá-omezení)

## 1. Požadavky

Uživatel je člověk, který v nemocnici plánuje služby. Potřebuje popsat lékaře, směny a pravidla a dostat rozpisy, které všechna pravidla splňují.

```mermaid
flowchart LR
    U["Plánovač služeb"]
    U --- A(["Upravit zadání a pravidla"])
    U --- B(["Nastavit režim a počet procesů"])
    U --- C(["Spustit výpočet"])
    U --- D(["Pozastavit a obnovit"])
    U --- E(["Restartovat se změnou"])
    U --- F(["Prohlížet rozpisy"])
    U --- I(["Najít záskok"])
    U --- J(["Uložit rozpis do CSV"])
    U --- G(["Zjistit příčinu pádu"])
    U --- H(["Ukončit aplikaci"])
```

| Č. | Požadavek | Splnění |
|---|---|---|
| P1 | Použití pro různé nemocnice bez zásahu do kódu | Vše se vyplní ve formuláři nebo v JSON, viz [5](#5-formát-zadání) |
| P2 | Fyzicky paralelní výpočet | Samostatné procesy, viz [4](#4-synchronizace-procesů) |
| P3 | Režimy bez omezení, LIMIT N, TIMEOUT X | Volba v okně |
| P4 | Výpočet začne až na pokyn | Tlačítko Start |
| P5 | Stav výpočtu a jednotlivých procesů | Tabulka procesů v okně |
| P6 | Pauza, resume, restart, ukončení | Tlačítka v okně |
| P7 | Změna požadavků během výpočtu | Úprava zadání a Restart |
| P8 | Žádná práce dvakrát, žádné zaseknutí | Rozdělení podle začátku rozpisu, viz [4](#4-synchronizace-procesů) |
| P9 | Zpětná analýza po pádu | Log a okno Historie, viz [9](#9-log) |
| P10 | Srozumitelné výsledky | Tabulka po dnech a počet služeb každého lékaře |
| P11 | Něco navíc | Program najde, kdo může zaskočit za nemocného lékaře, aniž by se změnil zbytek rozpisu. Před výpočtem řekne, proč rozpis nemůže existovat. U hotového rozpisu upozorní na chybějící odpočinek a přetížení. První nalezené rozpisy rozdělují služby rovnoměrně |

Dva programy jde spustit najednou. Nic spolu nesdílejí a každý výpočet má vlastní složku logu.

## 2. Architektura

| Soubor | Odpovědnost |
|---|---|
| `main.py` | Spuštění okna |
| `okno.py` | Hlavní okno: text zadání, nastavení, ovládání, výsledky |
| `formular.py` | Formulář pro lékaře, směny a pravidla |
| `popisky.py` | České názvy políček a pravidel pro formulář a hlášení |
| `historie.py` | Okno s historií výpočtů |
| `rozpis.py` | Tabulka po dnech, export do CSV a záskoky |
| `tabulka.py` | Tabulka společná pro okno, formulář a historii |
| `vypocet.py` | Spouštění a řízení procesů, stav výpočtu |
| `pracovnik.py` | Pracovní proces |
| `hledani.py` | Hledání rozpisů a rozdělení práce |
| `kontrola.py` | Důvod, proč rozpis neexistuje, a upozornění u hotového rozpisu |
| `pravidla.py` | Jedna funkce pro každé pravidlo |
| `nacteni.py` | Načtení a kontrola zadání |
| `log.py` | Zápis a čtení logu |

```mermaid
classDiagram
    class Okno {
        vypocet
        start()
        pauza()
        pokracuj()
        ukonci()
        pravidelne()
    }
    class Formular {
        obdobi
        obnov()
        zmen_obdobi()
    }
    class Zalozka {
        cast
        obnov(data)
        postav_policka(data)
        pridej()
        odeber()
    }
    class Historie {
        vyber_vypocet()
        vyber_proces()
    }
    class Vypocet {
        stav
        rozpisy
        start()
        pauza()
        pokracuj()
        ukonci(duvod)
        aktualizuj()
        rozdavej_ukoly()
        prehled()
    }
    class Pracovnik {
        cislo
        run()
        pracuj()
        smi_pokracovat()
        zapis(rozpis)
    }
    class Sdilene {
        zadani
        ukoly
        vysledky
        bezi
        konec
        zbyva
        misto
        nalezeno
        hotove_ukoly
        cinnost
    }
    class Zadani {
        nazev
        lekari
        smeny
        pravidla
    }
    class Smena {
        den
        datum
        tyden
        nazev
        poradi
        pocet
        max
    }
    class Log {
        kdo
        zapis(udalost)
        zavri()
    }
    class Process {
        multiprocessing
    }
    Process <|-- Pracovnik
    Okno --> "0..1" Vypocet
    Okno *-- Formular
    Formular *-- "3" Zalozka
    Zalozka --> Okno : čte a mění text zadání
    Okno ..> Historie : otevírá
    Vypocet *-- "1..64" Pracovnik
    Vypocet *-- Sdilene
    Pracovnik --> Sdilene
    Vypocet --> Zadani
    Zadani *-- "1..*" Smena
    Vypocet --> Log
    Pracovnik --> Log
```

Použité postupy:

- **Producent a konzument:** hlavní proces dává úkoly do fronty, pracovní procesy si je berou. Výsledky jdou druhou frontou zpátky.
- **Tabulka pravidel:** slovník `PRAVIDLA` přiřazuje názvu pravidla jeho funkci. Nové pravidlo je jedna funkce a jeden řádek, hledání se nemění.
- **Jeden zdroj pravdy:** zadání je uložené jen v textu editoru. Formulář ho před změnou přečte a po ní zapíše zpátky, takže se s ním nemůže rozejít.
- **Backtracking:** směny se obsazují po jedné. Když začátek rozpisu poruší pravidlo, žádné jeho pokračování se nezkouší.

Rozložení za běhu:

```mermaid
flowchart LR
    subgraph PC["Jeden počítač"]
        subgraph H["Hlavní proces"]
            O["Okno"] --> V["Vypocet"]
        end
        V -- "zadání a úkoly" --> Q1[["Fronty"]]
        Q1 --> P1["Proces 01"]
        Q1 --> P2["Proces 02"]
        Q1 --> PN["Proces N"]
        P1 -- "rozpisy" --> Q2[["Fronta výsledků"]]
        P2 --> Q2
        PN --> Q2
        Q2 --> V
        V --> L[("Složka log")]
        P1 --> L
        P2 --> L
        PN --> L
    end
```

## 3. Běh aplikace

### Stavy výpočtu

```mermaid
stateDiagram-v2
    state "připraven" as pripraven
    state "běží" as bezi
    state "ukončeno" as ukonceno
    [*] --> pripraven
    pripraven --> bezi : Start
    bezi --> pauza : Pauza
    pauza --> bezi : Resume
    bezi --> hotovo : všechny úkoly hotové
    bezi --> limit : nalezeno N rozpisů
    bezi --> timeout : vypršel čas
    bezi --> chyba : některý proces spadl
    bezi --> ukonceno : Restart nebo Ukončit
    pauza --> ukonceno : Restart nebo Ukončit
    hotovo --> [*]
    limit --> [*]
    timeout --> [*]
    chyba --> [*]
    ukonceno --> [*]
```

Restart ukončí starý výpočet a vytvoří nový podle toho, co je právě v okně. Pauza se nepočítá do TIMEOUTu. Pokud proces spadne nebo dokončí poslední úkol těsně po stisku Pauzy, výpočet skončí i z pauzy.

### Úspěšný výpočet

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant O as Okno
    participant V as Vypocet
    participant F as Fronty
    participant P as Pracovnik (N×)
    U->>O: Start
    O->>O: kontrola zadání a proc_neexistuje()
    O->>V: start()
    V->>P: spuštění procesů
    V->>V: vlákno: rozdel_praci()
    V->>F: úkoly a značky konce
    loop dokud nepřijde značka konce
        P->>F: vezmi úkol
        F-->>P: začátek rozpisu
        P->>P: hledej()
        P->>F: nalezené rozpisy
    end
    loop každých 100 ms
        O->>V: aktualizuj()
        V->>F: přečti rozpisy
        F-->>V: rozpisy
        O->>U: stav a tabulky
    end
    P-->>V: procesy skončily
    V->>V: stav hotovo
    O->>U: výsledek
```

### Činnost pracovního procesu

```mermaid
flowchart TD
    S([Start]) --> B["Vezmi úkol z fronty"]
    B --> K{"Je to značka konce?"}
    K -- ano --> Z([Konec])
    K -- ne --> D["Obsaď další směnu"]
    D --> PA{"Je pauza?"}
    PA -- ano --> W["Čekej na Resume"] --> E
    PA -- ne --> E{"Má se skončit?"}
    E -- ano --> Z
    E -- ne --> J{"Je rozpis celý?"}
    J -- ne --> M{"Zbývá v úkolu něco vyzkoušet?"}
    J -- ano --> N["Započítej rozpis"] --> L{"Byl to poslední do limitu?"}
    L -- ano --> Z
    L -- ne --> M
    M -- ano --> D
    M -- ne --> B
```

Dotaz na pauzu a konec se kvůli rychlosti dělá jen po každých 1 000 zkoušených skupinách lékařů, tedy několikrát až mnohokrát za sekundu.

## 4. Synchronizace procesů

Procesy se používají proto, že v běžném Pythonu může v jednom procesu počítat vždy jen jedno vlákno (GIL).

**Rozdělení práce.** Vlákno hlavního procesu vytvoří aspoň 20 různých začátků rozpisu na každý proces, pokud jich tolik existuje. Každý rozpis má právě jeden začátek dané délky, takže se nic nepočítá dvakrát a nic nechybí. U velké nemocnice to trvá i několik sekund. Proto to dělá vlákno a okno mezitím dál reaguje. Pracovní procesy zatím čekají u fronty.

| Prvek | Účel | Proč zrovna tento |
|---|---|---|
| `Queue` úkolů | Každý úkol dostane jeden proces | Volný proces si vezme další práci sám |
| `None` ve frontě | Značka, že úkoly došly | Bez ní by proces čekal navždy |
| `Queue` výsledků | Předání rozpisů hlavnímu procesu | Procesy nesdílejí paměť |
| `Queue` se zadáním | Každý proces si vezme jednu kopii | Předání při vytváření procesu blokovalo okno |
| `Event` `bezi` | Pauza | Čekání nezatěžuje procesor a jedno zapnutí probudí všechny |
| `Event` `konec` | Pokyn všem skončit | Procesy skončí samy a stihnou odevzdat výsledky |
| `Value` se zámkem | Kolik rozpisů chybí do LIMITu | Kontrola a odečtení musí proběhnout najednou, jinak by se našlo N+1 |
| `Semaphore` | Nejvýš 1 000 uložených rozpisů | Miliardy rozpisů by zaplnily paměť |
| `Thread` | Rozdělení práce na úkoly | Zadání i fronta jsou v hlavním procesu, nic se nemusí nikam posílat |
| `Array` bez zámku | Počty a činnost procesů | Každý zapisuje jen na svoje místo, zámek by zdržoval |

**Proč se to nezasekne:**

- Při ukončení se nejdřív nastaví `konec` a potom `bezi`. Pozastavené procesy se probudí a konec hned uvidí.
- Hlavní proces při čekání dál čte výsledky. Proces totiž neskončí, dokud je neodevzdá.
- Vlákno se před každou zkoušenou skupinou ptá, jestli má ještě rozdělovat. Hlavní proces počká, až skončí.
- Proces, který neskončí do 1 sekundy, je ukončen násilím.
- Pracovní procesy sledují hlavní proces a po jeho pádu samy skončí.
- Pro nový výpočet se všechny sdílené prvky vytvoří znovu.

## 5. Formát zadání

### Formulář

Zadání jde vyplnit bez znalosti JSON v záložkách Lékaři, Směny a Pravidla. Záložka Text (JSON) ukazuje totéž zadání jako text. Formulář pracuje přímo s tímto textem: po každé změně ho přepíše a při přepnutí záložky se podle něj obnoví.

- Hotové položky se vypisují větou, třeba „Eva: nesmí sloužit (jen ve dnech út, čt)“.
- U pravidla se ukážou jen políčka, která k jeho typu patří. Určuje je tabulka `PRAVIDLA`, takže nové pravidlo potřebuje ve formuláři jen název a větu v tabulce `TYPY`. Nový klíč navíc popisek v `POPISKY`. Obě tabulky jsou v `popisky.py`.
- Data se ve formuláři píšou česky, třeba `11.1.2027`. Do JSON se uloží jako `2027-01-11`.
- Formulář nabízí směny `denní` a `noční`. Jiné názvy jdou zadat v textu.
- Položka se neupravuje, ale odebere a přidá znovu. Drobnou změnu jde udělat i v textu.
- Po každé změně program hned napíše, co zadání ještě chybí.
- Než se neuložené zadání zahodí (Nové, Otevřít, Ukončit aplikaci), program se zeptá.
- Když je v textu chyba, formulář se neotevře a místo něj zůstane text s hlášením.

### Soubor

Soubor JSON v kódování UTF-8. Zadání se z něj načítá i do něj ukládá, v okně tlačítky Otevřít a Uložit jako. Ukládá se přesně text z editoru, i s případnými chybami. Neznámý klíč, typ pravidla, jméno nebo směnu program při startu odmítne, aby se překlep tiše neignoroval.

| Klíč | Význam |
|---|---|
| `nazev` | Název situace |
| `zacatek` | První den období, `RRRR-MM-DD` |
| `dny` | Počet dnů, alespoň 1 |
| `lekari` | Jméno lékaře a seznam jeho kvalifikací. Jména se nesmí opakovat |
| `smeny` | Seznam směn, viz níže |
| `pravidla` | Seznam pravidel, může být prázdný |

Všechny tyto klíče jsou povinné. Noční služba patří ke dni, kdy začíná.

### Směny

| Klíč | Povinný | Význam |
|---|---|---|
| `nazev` | ano | Název směny. Směny se píšou v pořadí, v jakém jdou během dne |
| `pocet` | ano | Kolik lékařů musí sloužit |
| `max` | ne | Kolik jich smí být nejvíc. Bez něj slouží přesně `pocet` |
| `dny`, `od`, `do`, `krome` | ne | Ve kterých dnech směna platí, stejně jako [u pravidel](#kterých-směn-se-pravidlo-týká) |

Stejná směna se smí uvést vícekrát s jiným počtem, ale na jeden den smí připadnout jen jednou. Příklad: ve svátek 5. 2. stačí jeden lékař, jinak jsou potřeba dva.

```json
{"nazev": "denní", "pocet": 2, "krome": ["2027-02-05"]},
{"nazev": "denní", "pocet": 1, "od": "2027-02-05", "do": "2027-02-05"}
```

### Pravidla

| `typ` | Povinné klíče | Význam |
|---|---|---|
| `zakaz` | `lekari` | Uvedení lékaři nesmějí sloužit |
| `nejvyse` | `pocet`, `obdobi` | Nejvýš tolik služeb za období. Bez `lekari` platí pro každého |
| `nejmene` | `pocet`, `obdobi` | Aspoň tolik služeb za období. Bez `lekari` platí pro každého |
| `navaznost` | `po` | Po směně `po` nesmí být další den směna `nesmi`, bez klíče `nesmi` žádná. Nepovinné `dnu` říká, kolik dalších dnů to platí, jinak jeden. Bez `lekari` platí pro každého |
| `dny_za_sebou` | `pocet` | Nejvýš tolik pracovních dnů bez přestávky. S nepovinným `smena` se počítají jen dny s touto směnou. Bez `lekari` platí pro každého |
| `kvalifikace` | `kvalifikace`, `pocet` | Na směně je aspoň tolik lékařů s kvalifikací |
| `nesmi_spolu` | `lekari` | Na jedné směně smí být nejvýš jeden z uvedených |
| `jen_s` | `lekari`, `s` | Uvedení slouží, jen když je na směně i někdo z `s` |
| `preference` | `lekari`, `smena` | Nezávazné přání. Ovlivní jen to, které rozpisy se najdou dřív |

`obdobi` je `"den"`, `"týden"` (pondělí až neděle) nebo `"vše"`.

### Kterých směn se pravidlo týká

Nepovinné klíče pro všechna pravidla kromě `navaznost`, `dny_za_sebou` a `preference`, které mají jen klíče uvedené výše:

| Klíč | Příklad | Význam |
|---|---|---|
| `smena` | `"noční"` | Jen tato směna |
| `dny` | `["so", "ne"]` | Jen tyto dny: `po út st čt pá so ne` |
| `od`, `do` | `"2027-01-11"` | Jen od/do data včetně |
| `krome` | `["2027-01-25"]` | V tyto dny pravidlo neplatí |

### Převod vět na pravidla

| Věta | Pravidlo |
|---|---|
| Cyril může pracovat pouze v noci | `{"typ": "zakaz", "lekari": ["Cyril"], "smena": "denní"}` |
| David musí mít během týdne alespoň dvě služby | `{"typ": "nejmene", "lekari": ["David"], "pocet": 2, "obdobi": "týden"}` |
| Barbora nemůže v pondělí, kromě posledního v měsíci | `{"typ": "zakaz", "lekari": ["Barbora"], "dny": ["po"], "krome": ["2027-01-25"]}` |
| Eva a Filip spolu jen o víkendech | `{"typ": "nesmi_spolu", "lekari": ["Eva", "Filip"], "dny": ["po", "út", "st", "čt", "pá"]}` |
| Gabriela nesmí mít dvě noční po sobě | `{"typ": "navaznost", "lekari": ["Gabriela"], "po": "noční", "nesmi": "noční"}` |
| Nejvýš tři noční za sebou | `{"typ": "dny_za_sebou", "pocet": 3, "smena": "noční"}` |
| Po noční dva dny volna | `{"typ": "navaznost", "po": "noční", "dnu": 2}` |
| Na denní směně dva až tři lékaři | Ve `smeny`: `{"nazev": "denní", "pocet": 2, "max": 3}` |

Hotové příklady jsou ve složce `data`.

### Export rozpisu do CSV

Tlačítko Uložit do CSV uloží rozpis, který je právě zobrazený. První řádek jsou názvy sloupců: `Den` a názvy směn. Každý další řádek je jeden den a jména lékařů jsou oddělená čárkou. Když směna v daný den není, je v poli pomlčka. Sloupce odděluje středník a kódování je UTF-8 se značkou na začátku, aby soubor správně otevřel český Excel. Zpátky do programu se CSV načíst nedá.

### Záskoky

Po kliknutí na den program pro každého sloužícího lékaře zkusí všechny ostatní. Náhradníka vypíše, jen když rozpis po výměně splňuje všechna pravidla až do konce období. Počítají se i pravidla o chybějícím lékaři, třeba jeho minimum služeb. Výsledek „nikdo“ tedy znamená, že nestačí vyměnit jednoho člověka. Neznamená, že neexistuje úplně jiný rozpis.

## 6. Konfigurace

V okně, platí od dalšího Startu nebo Restartu:

| Nastavení | Přípustné hodnoty | Výchozí |
|---|---|---|
| Režim | LIMIT, TIMEOUT, bez omezení | LIMIT |
| LIMIT | Celé číslo od 1 | 10 |
| TIMEOUT | Sekundy, větší než 0, i desetinné | 30 |
| Procesů | 1 až 64 | Počet logických jader počítače |

Konstanty v kódu, které běžný uživatel měnit nemusí:

| Konstanta | Soubor | Hodnota | Význam |
|---|---|---|---|
| `UKOLU_NA_PROCES` | `vypocet.py` | 20 | Na kolik úkolů se práce dělí |
| `MAX_ULOZENYCH` | `vypocet.py` | 1000 | Kolik rozpisů jde prohlížet, další se jen počítají |
| `CEKANI_NA_KONEC` | `vypocet.py` | 1 | Sekundy do násilného ukončení |
| `KONTROLA_PO` | `pracovnik.py` | 1000 | Po kolika zkoušených skupinách se kontroluje pauza |
| `ZAPIS_PO` | `pracovnik.py` | 2 | Sekundy mezi pravidelnými záznamy do logu |
| `NECHTENA_SMENA` | `hledani.py` | 3 | Jak silně působí přání lékaře |
| `MAX_HODIN_TYDNE` | `kontrola.py` | 48 | Od kolika hodin týdně program upozorní na přetížení |
| `LOGY` | `log.py` | složka `log` | Kam se zapisuje log |

## 7. Instalace a spuštění

Instalace není potřeba, stačí Python a složka projektu. Spuštění a základní ovládání popisuje [README](../README.md).

## 8. Chybové stavy

| Hlášení | Příčina | Řešení |
|---|---|---|
| Nepřidáno. … | Ve formuláři chybí povinné políčko nebo má špatnou hodnotu | Opravit políčko a znovu stisknout Přidat |
| Zatím nejde spustit: … | Zadání ještě není úplné nebo je v něm chyba | Doplnit nebo opravit podle hlášení |
| … není platné datum | Překlep, nebo datum neexistuje | Ve formuláři psát `11.1.2027`, v textu `2027-01-11` |
| Chyba v zápisu u řádku N | Neplatný JSON | Zkontrolovat zvýrazněný řádek a řádek nad ním, nejčastěji čárku |
| Neznámý klíč nebo pravidlo | Překlep v textu | Opravit podle [5](#5-formát-zadání) |
| V políčku … je …, což zadání nezná | Překlep, nebo pravidlo mluví o odebraném lékaři či směně | Opravit hodnotu, nebo pravidlo odebrat |
| Zadání neobsahuje žádného lékaře nebo směnu | Zadání není hotové | Přidat je v uvedené záložce |
| Pozor, zadání se mezitím změnilo | Zobrazený rozpis je podle zadání před úpravou | Restart |
| … je na jednom místě zadání dvakrát | Třeba dva lékaři stejného jména | Jména odlišit |
| Směna … nepřipadá na žádný den | Datum nebo den je mimo období | Opravit datum, nebo směnu smazat |
| Směna … je … zadaná dvakrát | Dva zápisy stejné směny platí pro stejný den | Upravit `od`, `do` nebo `krome` |
| Pravidlo … se netýká žádné směny | Datum nebo den je mimo období | Opravit datum, nebo pravidlo smazat |
| Některá hodnota má špatný typ | Třeba text místo čísla | Čísla psát bez uvozovek |
| Přípustný rozpis neexistuje. Nejde obsadit: … | Výpočet se ani nespustil. V uvedený den nejde splnit všechna pravidla | Přidat lékaře nebo uvolnit pravidlo |
| Přípustný rozpis neexistuje. Od … do … | Za týden nebo celé období je potřeba víc služeb, než kolik jich lékaři smějí mít | Přidat lékaře nebo uvolnit pravidlo |
| Pozor, dvě směny bez odpočinku nebo přes 48 hodin | Rozpis pravidla splňuje, ale lékaře přetěžuje | Přidat pravidlo `navaznost` nebo `nejvyse` a dát Restart |
| Hotovo, přípustný rozpis neexistuje | Prohledalo se všechno | Uvolnit některé pravidlo |
| Některý proces spadl, výsledek není úplný | Chyba nebo ukončení procesu zvenku | Restart, příčinu ukáže Historie |
| Rozpis nejde uložit | Soubor je otevřený v Excelu, nebo se do složky nedá zapisovat | Zavřít soubor nebo vybrat jinou složku |
| Nejde založit log výpočtu | Do složky projektu se nedá zapisovat | Zkopírovat projekt jinam |
| Minulý výpočet je bez záznamu o konci | Program nebo počítač spadl, nebo běží v jiném okně | Podívat se do Historie |

Chyba v zadání nezastaví výpočet, který už běží.

## 9. Log

Každý výpočet má složku `log/<datum a čas>_<číslo procesu>` a v ní soubory `hlavní.jsonl`, `rozdělování.jsonl` pro vlákno, které rozděluje práci, a `proces NN.jsonl` pro každý pracovní proces. Do jednoho souboru píše jen jeden proces nebo vlákno, proto není potřeba zámek.

Jeden řádek je jeden JSON. Každý má klíče `cas`, `kdo` a `udalost`, další závisí na události.

| Událost | Kdo | Další klíče |
|---|---|---|
| `start` | hlavní | nastavení a celé zadání |
| `práce rozdělená` | rozdělování | `ukoly` |
| `start` | proces | `pid` |
| `úkol začal`, `úkol hotový` | proces | `ukol`, u hotového i `nalezeno` |
| `počítá` | proces | `nalezeno`, `kroky` |
| `pauza` | oba | `nalezeno` |
| `resume` | hlavní | |
| `konec pauzy` | proces | |
| `chyba` | proces, rozdělování | `chyba`, `stopa` |
| `pád procesu` | hlavní | `proces`, `kod` |
| `chyba okna` | hlavní | `stopa` |
| `hlavní proces zmizel` | proces | |
| `konec` | hlavní | `duvod`, `nalezeno`, `hotove_ukoly`, `sekund` |
| `konec` | proces | `nalezeno` |

`flush` po každém záznamu zajistí, že záznam přežije pád programu. `fsync` u důležitých a pravidelných záznamů počká na zápis na disk, aby přežil i výpadek proudu. Při dlouhém úkolu se tak mají ztratit nejvýš asi 2 sekundy záznamů.

## 10. Testování

Spuštění: `python -m unittest discover test`. Dne 30. 12. 2026 prošlo všech **73 testů** (Python 3.12.10, Windows 11, 16 logických jader).

| Soubor | Testů | Co ověřuje |
|---|---|---|
| `test_vo1.py` | 3 | VO1 proti hrubé síle, odmítnutí chybných pravidel |
| `test_nacteni.py` | 5 | Kódování, opakovaná jména, směny, výběr dnů |
| `test_kontrola.py` | 8 | Rozšířené směny a pravidla proti hrubé síle, důvody neřešitelnosti na 600 náhodných zadáních, upozornění |
| `test_ukazky.py` | 8 | VT2, VU3, O4V, R5X a počítací pravidla |
| `test_vypocet.py` | 11 | Úplnost, velká nemocnice, LIMIT, TIMEOUT, pauza, restart, pád procesu, dva výpočty najednou |
| `test_rozpis.py` | 2 | Záskoky proti seznamu všech přípustných rozpisů |
| `test_okno.py` | 18 | Tlačítka, neuložené zadání, rozpis podle starého zadání, záskoky, CSV, hlášení a upozornění, změna pravidel za běhu, chyby v zadání, soubory, Historie |
| `test_formular.py` | 12 | Všech pět ukázek naklikaných od nuly proti souborům, věty, chybné hodnoty, odebrání, chyba v textu |
| `test_log.py` | 6 | Úplnost logu, násilné ukončení, useknutý soubor |

Podmínky ukázek jsou v testech napsané znovu podle zadání, bez funkcí z programu. Chyba v pravidle se tak nemůže schovat tím, že by byla i v testu.

| Situace | Výsledek | Důkaz správnosti |
|---|---|---|
| VO1 | 4 rozpisy | Shoda se všemi 16 možnostmi |
| VT2 | 4 066 278 rozpisů | Stejné číslo vyšlo nezávislým výpočtem den po dni |
| VU3 | 10 různých rozpisů | Kontrola každého, úplnost ověřená na pondělí a úterý |
| O4V | Rozpis existuje | Kontrola všech závazných podmínek |
| R5X | Rozpis neexistuje | V pátek jsou potřeba 4 lékaři, k dispozici jsou 2 |

Celé VT2 trvalo na 16 procesech 15,5 s, při dřívějším měření v jednom procesu asi 2 minuty (odhad z rychlosti hledání).

Splnění požadavků: P1 až P10 pokrývají testy výše. Neověřené zůstává:

- běh na školním PC,
- skutečný výpadek proudu,
- výběr souboru a dotaz na neuložené zadání ve skutečném dialogu, v testech jsou nahrazené.

## 11. Závislosti a rozhraní

Aplikace **nepoužívá žádné knihovny třetích stran**, databázi, síť ani externí služby. Stačí standardní knihovna Pythonu, hlavně `multiprocessing`, `tkinter` a `json`.

| Závislost | Ověřená verze |
|---|---|
| Python | 3.12.10 |
| Tcl/Tk (součást Pythonu) | 8.6.15 |

Vstupní rozhraní je zadání v JSON ([5](#5-formát-zadání)), výstupní log v JSON Lines ([9](#9-log)).

## 12. Autorství a licence

- Projekt neobsahuje převzaté knihovny, obrázky ani grafiku, proto nemá složku `lib` ani `vendor`.
- Python je šířený pod licencí PSF, Tcl/Tk pod vlastní volnou licencí.
- Projekt zatím nemá zvolenou licenci. Bez svolení autora ho tedy nejde dál šířit ani upravovat nad rámec zákona.
- Rozpis je návrh. Za soulad se zákoníkem práce a vnitřními předpisy odpovídá nemocnice.

## 13. Verze a známá omezení

| Verze | Datum | Obsah |
|---|---|---|
| 0.1 | 29. 12. 2026 | Formát zadání, základní pravidla, VO1 |
| 1.0 | 29. 12. 2026 | Všechna pravidla, procesy, okno, log, dokumentace |
| 1.1 | 29. 12. 2026 | Počet lékařů podle data a v rozmezí, volno po směně, noční za sebou, důvod neřešitelnosti, upozornění na přetížení, rozdělování práce ve vlákně |
| 1.2 | 30. 12. 2026 | Záskoky, export do CSV, spuštění dvojklikem |
| 1.3 | 30. 12. 2026 | Formulář pro zadání bez znalosti JSON |
| 1.4 | 30. 12. 2026 | Srozumitelnější okno: postup, výchozí LIMIT, upozornění na neuložené zadání a na rozpis podle starého zadání |

Známá omezení:

- **Neřešitelné zadání může trvat dlouho**, když problém vzniká až kombinací pravidel. Kontrola před výpočtem pozná jen den, který nejde obsadit, a celkový nedostatek služeb. Nepozná třeba málo lékařů s kvalifikací za celý týden. Pomůže TIMEOUT.
- **Desítky lékařů a mnoho lidí na směně:** počet možných skupin prudce roste a první rozpis se může objevit až po několika sekundách.
- **Formulář je pro malou nemocnici.** Asi od 30 lékařů s dlouhými jmény se u některých pravidel nevejdou všechna políčka do okna. Pomůže okno zvětšit nebo použít text.
- **Program na přetížení lékařů jen upozorní, nezakáže ho.** Když chybí pravidlo o odpočinku, může naplánovat denní službu hned po noční. Do každého zadání proto patří `nejvyse` jedna služba za den a `navaznost` po noční, pokud situace neurčuje jinak.
- **Po pádu výpočet nenaváže** a nalezené rozpisy se do logu neukládají.
- **Staré logy se samy nemažou.**
- **Při LIMITu můžou pokaždé vyjít jiné rozpisy**, záleží na tom, který proces je najde dřív.
