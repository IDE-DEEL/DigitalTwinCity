# Zelf criteriumformules schrijven en testen (ME-14)

## Gebruik in het simulatiedashboard

Open de stakeholderinstellingen en selecteer een rol. Bij elk gekozen
criterium verschijnt een formule-editor. De standaardformule is een
startvoorstel; de student bepaalt zelf hoe de meting in een score wordt
omgezet. Met **Herstel standaardformule** wordt alleen de formule van
het criterium hersteld naar het voorstel van de gekozen rol (of het
standaardvoorstel van het criterium als het later is toegevoegd).
Andere criteria en swinggewichten veranderen niet. Na iedere wijziging
van een formule moet de student opnieuw een eigen onderbouwing invullen,
inclusief de keuze van de grenswaarden.

De indicatorcatalogus toont de identifier, betekenis, eenheid, databron
en eventuele beperkingen van de meting. De editor haalt deze informatie
uit de bestaande centrale backendcatalogus. Alleen indicatoren met
een fleet-scope zijn bruikbaar in criteriumformules. De Nederlandse
interface gebruikt de bestaande Engelstalige technische catalogusdata;
de namen en identifiers veranderen niet.

Zoeken en invoegen kan vanuit de catalogus. Typ een identifier of
functienaam in de formule en kies een suggestie met de muis of met de
pijltjestoetsen en Enter/Tab. Met Ctrl+Spatie kunnen suggesties worden
opgevraagd. De suggesties vervangen het huidige token, niet de volledige
formule; de editor voert zelf geen formules uit.

### Formuletaal

De toegestane syntaxis blijft die van ME-11: getallen, indicatornamen,
haakjes, de operatoren `+`, `-`, `*`, `/` en de functies
`scale(value, worst, best)`, `clamp(value, min, max)`, `min(...)`
en `max(...)`.

Bijvoorbeeld:

- `scale(km_total, 20, 0)`: 20 km of meer geeft 0; 0 km geeft
  100; 5 km geeft 75.
- `scale(km_total, 0, 20)`: 0 km geeft 0; 20 km of meer geeft 100.
- `min(scale(km_total, 20, 0), 80)`: bovenstaande dalende score
  heeft een maximum van 80.
- `clamp(km_total * 10, 0, 100)`: begrenst de berekening tussen 0
  en 100.

De gekozen slechtste en beste grenswaarden moeten verschillend zijn.
De formule-engine begrenst de uiteindelijke criteriumscore altijd tussen
0 en 100 en weigert onbekende namen, niet-toegestane code, ongeldige
operatoren, onjuiste functieargumenten en niet-eindige resultaten.

## Preview met testwaarden

1. Klik op **Valideer formule**. De backend controleert de formule en
   retourneert de benodigde indicator-ID's.
2. Vul voor alle gebruikte indicatoren zelf een testwaarde in. Een leeg
   veld is niet hetzelfde als 0. Tellingen vereisen gehele getallen;
   alle meetwaarden moeten eindig en niet-negatief zijn. Een constante
   formule heeft geen testwaarden nodig.
3. Klik op **Bereken testscore**. De backend berekent de score met de
   bestaande ME-11-formule-engine. De frontend toont het resultaat
   (maximaal twee decimalen) of een foutmelding.
4. Wijzig de formule of een testwaarde om een andere situatie te testen.
   Een oude score wordt onmiddellijk verwijderd. Na formulewijzigingen
   moet de formule opnieuw worden gevalideerd; eerder ingevulde waarden
   voor opnieuw gebruikte indicatoren mogen als testwaarden worden
   hergebruikt. Een vertraagde reactie wordt genegeerd na een wijziging,
   rolwissel, sluiten of vergrendelen van het venster.
5. Onderbouw de definitieve formule, grenswaarden, het criterium en het
   gewicht en bevestig de stakeholderconfiguratie.

Een preview is **geen gemeten simulatieresultaat**. Testwaarden worden
niet uit een run gehaald en worden niet opgeslagen in een
stakeholderdefinitie, echte IndicatorSet of legacy scoreconfiguratie.
De preview is optioneel: de backend controleert bij bevestiging altijd
opnieuw alle formules en verplichte onderbouwingen. Een syntactisch
geldige formule kan nog een rekenfout opleveren bij bepaalde
indicatorwaarden, bijvoorbeeld delen door een gemeten nul. Die fout
wordt tijdens preview of latere scoreberekening afgehandeld door de
formule-engine; er wordt geen vervangende score verzonnen.

## Technische integratie

De bestaande API-prefix `/api/v1/stakeholders` blijft behouden.

| Endpoint | Invoer | Resultaat |
| --- | --- | --- |
| `GET /catalogue` | Geen | Centrale indicatoren, criteria en rolkaarten |
| `POST /formulas/validate` | `{"formula":"scale(km_total,20,0)"}` | `{"valid":true,"indicators":["km_total"]}` |
| `POST /formulas/preview` | `{"formula":"scale(km_total,20,0)","indicatorValues":{"km_total":5}}` | `{"source":"test","score":75.0,"indicatorValues":{"km_total":5.0}}` |
| `POST /validate` | Bestaande stakeholderdefinitie | Bevestiging van de volledige configuratie |

De preview maakt een tijdelijke, onafhankelijke IndicatorSet met
`source="test"`. Alleen indicatoren waarnaar de formule verwijst mogen
worden meegestuurd. De backend gebruikt de bestaande catalogus en
validatieregels voor meetwaarden, niet een tweede parser of
scoreberekening. Ongeldige aanvragen leveren HTTP 422 met een duidelijke
foutbeschrijving (`detail.code`, `detail.message`, waar van toepassing
`detail.indicator` of `detail.criterion`).

Het Pinia-concept per rol bevat de gewijzigde formule in het bestaande
`formula`-veld en de schriftelijke onderbouwing in `why`. Wijzigingen
trekken een eerdere bevestiging in. Bij bevestiging valideert de
StakeholderCalculator alle formules via ME-11. De bestaande
`getConfirmedDefinitions()` levert onafhankelijke snapshots inclusief de
bevestigde formules aan volgende stories.

Testinvoer en previewresultaten behoren alleen tot de huidige editor.
Wisselen tussen rollen bewaart de configuratie, maar niet het tijdelijke
previewresultaat. Er zijn geen database- of legacy scorewijzigingen.
Permanente opslag, historische herberekening en een block-based editor
vallen buiten ME-14.

## Testen

Gericht vanuit de repository-root:

```powershell
python -m pytest backend/tests/test_stakeholder_formula_api.py backend/tests/test_formula_engine.py backend/tests/test_stakeholder_config_api.py backend/tests/test_stakeholder_calculator.py -v
cd frontend
npm test -- src/components/stakeholder/__tests__/StakeholderConfigModal.test.js src/stores/__tests__/stakeholderConfigStore.test.js src/logic/stakeholder/__tests__/stakeholderConfigApi.test.js src/logic/stakeholder/__tests__/formulaPreview.test.js
cd ..
```

Volledige regressie en build:

```powershell
python -m pytest backend/tests -v
cd frontend
npm test
npm run build
cd ..
```

Handmatig:

- Selecteer Schoolbestuur en wijzig een formule naar
  `scale(km_total, 20, 0)`. Valideer, vul 5 km in en verwacht 75/100.
  Vul 20 km in en verwacht 0/100; 0 km geeft 100/100. Controleer dat
  de oude score verdwijnt voordat de nieuwe preview wordt aangevraagd.
- Probeer `scale(km_total, 0, 20)`, 5 km geeft 25/100.
- Probeer `scale(km_total, 10, 10)`, `unknown_indicator`,
  `1 / km_total` met 0 en `pow(2, 3)`. Controleer de foutmelding en
  afwezigheid van een onjuiste testscore.
- Controleer de catalogus, zoekfunctie, autocomplete, toetsenbord en
  legenda voor indicatoren en functies. Test NL/EN.
- Onderbouw alle criteria; bevestig een geldige gewijzigde formule.
  Controleer dat een foutieve formule met volledig ingevulde
  onderbouwing niet kan worden bevestigd.
- Herstel één standaardformule. Controleer dat het gewicht en andere
  criteria behouden blijven en de onderbouwing opnieuw vereist is.
- Wissel tussen rollen en sluit/heropen het venster. Formules blijven
  per rol onafhankelijk; testwaarden en testscore zijn niet bevestigd.
- Controleer vergrendeling tijdens een actieve/gepauzeerde simulatie
  en voer een bestaande simulatie met legacy score-instellingen uit.
