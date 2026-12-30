"""České názvy políček a pravidel. Používá je formulář i hlášení o chybách."""

# Popisky políček. Ve stejném pořadí se políčka ukazují.
POPISKY = {
    "jmeno": "Jméno",
    "atestace": "Kvalifikace",
    "nazev": "Směna",
    "lekari": "Lékaři",
    "s": "Jen s někým z",
    "po": "Po směně",
    "nesmi": "Nesmí na směnu",
    "dnu": "Kolik dnů",
    "kvalifikace": "Kvalifikace",
    "pocet": "Počet",
    "max": "Nejvýš lékařů",
    "obdobi": "Za období",
    "smena": "Směna",
    "dny": "Jen ve dnech",
    "od": "Platí od",
    "do": "Platí do",
    "krome": "Neplatí ve dnech",
}

# Typ pravidla -> (název v nabídce, věta, do které se doplní hodnoty)
TYPY = {
    "zakaz": ("Nesmí sloužit", "{lekari}: nesmí sloužit"),
    "nejvyse": ("Nejvýš služeb", "{lekari}: nejvýš {pocet}× za {obdobi}"),
    "nejmene": ("Nejméně služeb", "{lekari}: aspoň {pocet}× za {obdobi}"),
    "navaznost": ("Volno po směně", "{lekari}: po směně {po} je zakázaná {nesmi} směna, dnů: {dnu}"),
    "dny_za_sebou": ("Nejvýš dnů za sebou", "{lekari}: nejvýš {pocet} dnů za sebou"),
    "kvalifikace": ("Kvalifikace na směně", "Na směně aspoň {pocet}× {kvalifikace}"),
    "nesmi_spolu": ("Nesmí sloužit spolu", "{lekari}: nesmí sloužit spolu"),
    "jen_s": ("Slouží jen s někým", "{lekari}: jen společně s někým z: {s}"),
    "preference": ("Přání (nezávazné)", "{lekari}: raději {smena}"),
}
