# Veilige formule-engine (ME-11)

## Doel en afbakening

De formule-engine zet één formule en één vector met indicatorwaarden om in één
criteriumscore. Zij leest geen simulatiemodel, voert geen simulatiestappen uit
en verandert de bestaande ScoreCalculator niet. Dezelfde formule kan daardoor
later op een eerder opgeslagen IndicatorSet worden toegepast. Stakeholder-
wegingen, de frontend en permanente opslag vallen buiten ME-11.

## ME-11.1 — Formuletaal

De toegestane grammatica is bewust klein. De volgende notatie gebruikt
`{}` voor herhaling en `[]` voor een optioneel grammaticadeel; deze tekens
zijn geen geldige onderdelen van een gebruikersformule.

```text
expression = term { ("+" | "-") term }
term       = unary { ("*" | "/") unary }
unary      = ("+" | "-") unary | primary
primary    = number | identifier | "(" expression ")"
             | function "(" expression { "," expression } ")"
function   = "scale" | "clamp" | "min" | "max"
```

- Alleen decimale numerieke constanten (zoals `5`, `0.5`, `.5` en
  `1e-3`), exacte indicator-ID's uit de catalogus en de genoemde functies
  zijn toegestaan. Namen zijn hoofdlettergevoelig.
- De operators volgen de gebruikelijke rekenvolgorde: unair plus/min,
  vermenigvuldigen/delen, optellen/aftrekken. Gelijke prioriteit wordt van
  links naar rechts verwerkt. Haakjes wijzigen de rekenvolgorde.
- Witruimte tussen tokens wordt genegeerd; het decimaalteken is een punt en
  komma's scheiden functieargumenten. Er is geen impliciete vermenigvuldiging.
- Andere operatoren (zoals macht, modulo, vergelijking, logica en toewijzing),
  strings, collecties, attributen, indexering, imports en statements worden
  afgewezen. Alleen de ASCII-tekens van de gekozen taal zijn toegestaan.

| Functie | Argumenten | Gedrag |
| --- | --- | --- |
| `scale(x, worst, best)` | exact 3 | Lineaire omzetting van slechtste waarde (0) naar beste waarde (100), ook bij dalende schalen. Buiten het bereik begrenzen; gelijke grenzen zijn ongeldig. |
| `clamp(x, lower, upper)` | exact 3 | Begrens x tussen lower en upper. Omgekeerde grenzen zijn ongeldig; gelijke grenzen zijn geldig. |
| `min(a, b, ...)` | 1–16 | Kleinste argument. |
| `max(a, b, ...)` | 1–16 | Grootste argument. |

Een eindige, succesvol berekende criteriumscore wordt pas aan het einde
begrensd tussen 0 en 100 (geen tussentijdse afronding of algemene
tussenbegrenzing; scale en clamp begrenzen wel hun eigen resultaat).

### Voorbeelden

- `scale(lane_departures_school_zone, 3, 0)`: één afwijking geeft
  circa 66,67 punten.
- `scale(packages_delivered, 0, 20)`: tien pakketten geven 50 punten.
- `scale(lane_departures / km_total * 100, 5, 0)`: bij nul kilometer
  is deze formule niet berekenbaar; er wordt geen fictieve score gebruikt.
- `clamp(revenue_eur - cost_eur, 0, 100)`: een begrensde economische score.

## Technische afspraken

De parser accepteert uitsluitend deze grammatica en levert een interne,
niet-uitvoerbare expressieboom. De evaluator bedient alleen toegestane
operatoren en functies. De implementatie gebruikt geen Python-code-uitvoering,
dynamische imports of objecttoegang.

Voorafgaande validatie controleert syntaxis, catalogusnamen en functieargumenten.
Pas bij berekening worden de gebruikte indicatorwaarden opgezocht.
Een ontbrekende waarde of `None` is onbekend en is niet hetzelfde als nul.
Alle gebruikte waarden en tussenresultaten moeten eindige getallen zijn;
booleans zijn geen numerieke indicatoren.

De engine gebruikt floating-pointberekeningen. De grenzen voor invoerlengte,
tokens, boomgrootte, diepte en functieargumenten worden vóór en tijdens
het parsen afgedwongen. De concrete limieten staan bij de implementatie.
