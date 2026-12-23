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

## ME-11.2–ME-11.5 — Implementatie en API

De implementatie staat in
`backend/score/stakeholder/formula_engine.py`. Zij heeft geen externe
afhankelijkheden en importeert geen simulatiecomponenten.

```mermaid
flowchart TD
    A["Formule (tekst)"] --> B["Tokenizer en parser"]
    B --> C["Interne expressieboom"]
    C --> D["Validatie: catalogus, argumenten, constante fouten"]
    D --> E["Evaluator: uitsluitend toegestane operatoren en functies"]
    F["IndicatorSet.fleet of indicatorvector"] --> G["Lees en controleer gebruikte waarden"]
    G --> E
    E --> H["Begrens eindige score tot 0–100"]
    B --> I["Validatiefout"]
    D --> I
    G --> J["Berekeningsfout"]
    E --> J
```

De publieke functies zijn:

| Functie | Resultaat |
| --- | --- |
| `validate_formula(formula)` | Een `frozenset` met de unieke gebruikte indicator-ID's, of een validatiefout. Voor deze stap zijn geen meetgegevens nodig. |
| `evaluate_formula(formula, indicators)` | Een eindige `float` tussen 0 en 100, of een expliciete fout. Accepteert een IndicatorSet of een mapping van indicator-ID's naar waarden. |

```python
from backend.score.stakeholder.formula_engine import (
    evaluate_formula,
    validate_formula,
)
from backend.score.stakeholder.models import IndicatorSet

formula = "scale(lane_departures_school_zone, 3, 0)"
required = validate_formula(formula)
snapshot = IndicatorSet(
    run_id="run-1",
    source="simulation",
    fleet={"lane_departures_school_zone": 1},
)
score = evaluate_formula(formula, snapshot)
# required: frozenset({"lane_departures_school_zone"})
# score: approximately 66.6667
```

Een losse vector zoals `{"lane_departures_school_zone": 1}` is ook
toegestaan. De catalogus bepaalt welke indicator-ID's beschikbaar zijn
voor het fleet-niveau; er wordt geen tweede lijst met indicatornamen
bijgehouden. Per-auto-, huis- en zonedetails worden niet automatisch
opgeteld door de formule-engine. Dat blijft de verantwoordelijkheid van
de meetgegevensaggregatie uit ME-10.

Alleen daadwerkelijk gebruikte indicatoren worden opgezocht. De waarden
worden eenmaal per evaluatie gelezen en niet gewijzigd. Niet-gebruikte
indicatoren mogen ontbreken. Een gebruikte waarde die ontbreekt of
`None` is, leidt altijd tot een fout, ook als zij met nul zou worden
vermenigvuldigd.

### Validatie en foutafhandeling

Alle verwachte fouten erven van `FormulaError` (en daarmee van
`ValueError`), zodat een toekomstige controller ze gericht kan opvangen.
Er wordt nooit een vervangende score van nul teruggegeven bij een fout.

| Fouttype | Wanneer |
| --- | --- |
| `FormulaValidationError` | Lege/ongeldige formule, verboden teken of operator, onbekende indicator/functie, verkeerd aantal argumenten, te complexe formule of een vooraf aantoonbare rekenfout (bijvoorbeeld `km_total / 0`). |
| `FormulaEvaluationError` | Ongeldige indicatorvector, niet-numerieke of niet-eindige gebruikte waarde, rekenkundige overflow, delen door nul of ongeldige functiegrenzen die pas met meetwaarden blijken. |
| `MissingIndicatorError` | Gebruikte indicator ontbreekt of is `None`; bevat ook de betrokken indicator-ID in `indicator`. |

Validatie zonder meetgegevens kan bijvoorbeeld vaststellen dat
`scale(km_total, 1, 1)` onmogelijk is. Validatie van `1 / km_total`
kan daarentegen slagen, terwijl berekening met een gemeten nul kilometer
alsnog een fout geeft.

### Veiligheidsgrenzen

| Limiet | Maximum |
| --- | ---: |
| Formulelengte inclusief witruimte | 512 tekens |
| Tokens exclusief witruimte | 256 |
| Expressieboomknopen | 128 |
| Expressie- en syntactische nestingsdiepte | 32 |
| Argumenten per functie | 16 (scale en clamp exact 3) |

Dit zijn gekozen, aanpasbare ontwikkelaarslimieten, geen
gebruikersinstellingen. Ze beperken de hoeveelheid werk per formule.
De tokenizer, parser en evaluator verwerken een vaste grammatica met
expliciete dispatch; er wordt geen `eval()`, `exec()` of andere
generieke Python-code-uitvoering gebruikt. Alle getallen en
tussenresultaten zijn eindig. Een overflow wordt niet door
eindbegrenzing verstopt. Bij een scale-berekening met zeer grote,
tegengestelde eindige grenzen wordt het bereik zo nodig herschaald om
onnodige overflow te voorkomen.

De engine is bedoeld voor vertrouwde, door de backend gedeserialiseerde
numerieke indicatorvectoren en onbetrouwbare formuletekst. Een
toekomstige controller moet aanvullend grenzen op de totale grootte
van een verzoek en het aantal criteria per verzoek handhaven.

## ME-11.6 — Testen

Gerichte tests vanuit de repository-root:

```powershell
python -m unittest backend.tests.test_formula_engine -v
python -m pytest backend/tests/test_formula_engine.py -v
```

De tests behandelen rekenvolgorde, alle vier functies, beide
scale-richtingen, eindbegrenzing, determinisme, ontbrekende waarden,
catalogusvalidatie, niet-eindige waarden, rekenfouten, alle
complexiteitslimieten en pogingen om Python-expressies uit te voeren.
Ook wordt een IndicatorSet geserialiseerd en opnieuw gebruikt, en wordt
gecontroleerd dat de uitvoeringsfuncties van Python niet worden aangeroepen.

Regressiecontrole voor de bestaande ScoreCalculator en de
stakeholderdatamodellen:

```powershell
python -m unittest backend.tests.test_formula_engine backend.tests.test_score_calculator backend.tests.test_stakeholder_catalogue backend.tests.test_stakeholder_definitions backend.tests.test_stakeholder_indicator_set backend.tests.test_stakeholder_results -v
```

Draai vóór het mergen ook de volledige backendtestsuite met de normale
projectafhankelijkheden en Python-versie:

```powershell
python -m pytest backend/tests -v
```

Er zijn geen wijzigingen aan de frontend, het simulatiemodel of de
bestaande ScoreCalculator nodig voor deze story. De volgende story kan
deze functies gebruiken voor het berekenen van criteriumscores en
stakeholderscores.
