# Formát zadání (JSON, kódování UTF-8)

Všechny klíče jsou povinné. Neznámý klíč nebo neznámé pravidlo program odmítne.

| Klíč | Význam |
|---|---|
| `nazev` | Název situace |
| `zacatek` | První den období, `RRRR-MM-DD` |
| `dny` | Počet dnů, alespoň 1 |
| `lekari` | Jméno lékaře a seznam jeho kvalifikací. Jména se nesmí opakovat |
| `smeny` | Směny každého dne: `nazev` a `pocet` lékařů |
| `pravidla` | Seznam pravidel, může být prázdný |

Noční služba patří ke dni, kdy začíná.

## Hotová pravidla

| Příklad | Význam |
|---|---|
| `{"typ": "max_za_den", "max": 1}` | Nejvýš jedna služba denně |
| `{"typ": "navaznost", "po": "noční", "nesmi": "denní"}` | Po noční nesmí být další den denní |

## Zatím chybí (návrh)

| Pravidlo | Potřebuje ho třeba |
|---|---|
| Zákaz lékaře podle dne, data nebo směny, včetně výjimek | VT2, VU3, O4V, R5X |
| Nejméně a nejvíc služeb za týden nebo celé období | VT2, O4V |
| `navaznost` jen pro vybraného lékaře | VU3 (Gabriela) |
| Nejvíc dnů v práci za sebou | O4V (Gabriela) |
| Požadovaná kvalifikace na směně | VU3 |
| Kdo spolu nesmí a kdo smí jen s někým | VU3, O4V |
| Jiný počet lékařů ve všední den a o víkendu | O4V |
| Nezávazné preference | O4V |
