# Stakeholderrollen selecteren en configureren (ME-13)

## Doel

De student kiest een perspectief op de stad en bepaalt welke criteria
relevant zijn. ME-13 maakt de zeven afgesproken rolkaarten beschikbaar in
het simulatiedashboard en laat studenten criteria, swinggewichten en
onderbouwingen aanpassen. De bestaande ScoreCalculator met zes
categorieën en het bijbehorende instellingenvenster blijven beschikbaar.

De onderliggende meetgegevens komen uit ME-09 en ME-10, de formulesyntax
uit ME-11 en de validatie en weighted sum-berekening uit ME-12. De
rolconfiguratie kan door die calculator worden gebruikt, maar wordt nog
niet automatisch toegepast op simulatieresultaten. Die koppeling volgt
in een latere story.

## Rolkaarten

De kaartdefinities worden centraal beheerd in
`backend/score/stakeholder/role_cards.py`. De backend levert voor iedere
rol een stabiele identifier, Nederlandse en Engelse naam, beschrijving,
belangen, voorbeelddefinitie en voorbeeldredeneringen.

| Rol | Belangen | Voorgestelde criteria en swingpunten |
| --- | --- | --- |
| Mobiliteit | Doorstroming, veiligheid, bereikbaarheid | Verkeer & congestie 45, verkeersveiligheid 35, dienstverlening 20 |
| Gezonde leefomgeving | Uitstoot, verkeersblootstelling en veiligheid | Luchtkwaliteit 45, leefbaarheid 40, verkeersveiligheid 15 |
| Openbare ruimte & groen | Hinder en gebruik van openbare ruimte | Verkeer & congestie 50, leefbaarheid 50 |
| Energie | Accugebruik, laadbehoefte en levering | Energie & elektriciteitsnet 80, dienstverlening 20 |
| Logistiek bedrijf | Opbrengsten, kosten, levering en voertuiggebruik | Kosteneffectiviteit 45, dienstverlening 35, voertuigconditie 20 |
| Bewoners | Prettige straten, pakketbezorging, veiligheid | Leefbaarheid 40, dienstverlening 40, verkeersveiligheid 20 |
| Schoolbestuur | Veilige schoolomgeving en verkeershinder | Verkeersveiligheid 60, leefbaarheid 40 |

De kaarten vormen één mogelijke interpretatie uit het ontwerp
*Learner-defined stakeholder scoring in DigitalTwinCity*. De getallen,
grenswaarden en formules zijn didactische voorbeelden, geen gemeten
normen of beleidsdoelstellingen. Ze zijn geen nieuwe verplichte
criteria of gewichten. De schoolbestuurkaart gebruikt het rekenvoorbeeld
uit het ontwerpdocument.

### Voorbeeldformules en meetbeperkingen

De vaste criteriacatalogus blijft ongewijzigd. Voor elk van de acht
criteria bestaat een algemene startformule, zodat ook een criterium
dat nog niet op een kaart staat kan worden toegevoegd.

| Criterium-ID | Startformule |
| --- | --- |
| air_quality | `scale(km_total, 50, 0)` |
| traffic_congestion | `scale(max_cars_same_tile, 5, 1)` |
| road_safety | `scale(lane_departures, 5, 0)` |
| liveability | `scale(km_residential, 20, 0)` |
| energy_grid | `scale(soc_used_pct, 20, 0)` |
| cost_effectiveness | `scale(revenue_eur - cost_eur, -20, 100)` |
| service_level | `scale(packages_delivered, 0, 25)` |
| vehicle_condition | `scale(km_total, 50, 0)` |

Een aantal kaarten gebruikt een specifieker perspectief:

- Mobiliteit: `scale(lane_departures / max(km_total, 0.1) * 100, 5, 0)`.
  De ondergrens van 0,1 km voorkomt delen door nul.
- Openbare ruimte & groen: `scale(idle_sec, 120, 0)` als indicatie van
  onnodige stilstand (geen meting van alle bezette openbare ruimte).
- Bewoners: `scale(passes_per_house, 60, 0)` als indicatie van verkeer
  nabij woningen.
- Schoolbestuur: `scale(lane_departures_school_zone, 3, 0)` en
  `scale(passes_school_tiles, 20, 0)`.

Er worden uitsluitend indicatoren uit de afgesproken ME-09-catalogus
gebruikt. Afstand is een benadering van uitstoot of slijtage,
accuverbruik is geen gemeten kWh of netbelasting, en pakketbezorging
zegt niets over stiptheid of gelijkheid tussen ontvangers. De
voorbeeldredeneringen benoemen deze beperkingen. Ontbrekende
meetwaarden worden later door de formule-engine en StakeholderCalculator
afgewezen; deze story verzint hiervoor geen waarden.

## Gebruikersflow

1. Open het simulatiedashboard en klik op **Stakeholderrollen**
   (Engels: **Stakeholder roles**). De bestaande knop **Score settings**
   blijft aanwezig.
2. Selecteer een rolkaart. De naam, beschrijving en belangen zijn
   zichtbaar. De kaart is een voorstel, geen vaststaand oordeel.
3. Bekijk de geselecteerde criteria, hun betekenis, vaste value tag en
   voorgestelde formule. Voeg zo nodig criteria uit de catalogus toe of
   verwijder geselecteerde criteria. Eenzelfde criterium kan niet dubbel
   worden toegevoegd.
4. Bepaal de waarde van de verbetering van het slechtste naar het beste
   resultaat (0 naar 100) per criterium. Kies bijvoorbeeld 100
   swingpunten voor de waardevolste verbetering, en vergelijk de overige
   verbeteringen daarmee. Een gewicht mag nul zijn en decimalen zijn
   toegestaan.
5. Bij ieder criterium wordt het relatieve gewicht getoond. De som van
   de swingpunten hoeft niet 100 te zijn. Bij punten 60 en 40 zijn de
   aandelen 60% en 40%; bij punten 120 en 40 zijn ze 75% en 25%.
6. Schrijf bij ieder geselecteerd criterium een eigen onderbouwing van
   het criterium, de gekozen formule en het swinggewicht. De
   voorbeeldredenering is apart zichtbaar en wordt niet automatisch
   ingevuld. Dit geldt ook bij een gewicht van nul of een behouden
   standaardinstelling.
7. Klik op **Bevestig configuratie**. Dit kan alleen bij een lokaal
   geldige configuratie. De backend moet vervolgens de definitie
   succesvol valideren voordat deze als bevestigd wordt aangeduid.
8. Wissel van rol om een ander perspectief te configureren. Het concept
   en de bevestigde definitie van de andere rollen blijven behouden.
9. Met **Herstel standaardwaarden** worden alleen de criteria, formules
   en gewichten van de geselecteerde rol hersteld. De eigen
   onderbouwingen worden leeggemaakt en opnieuw bevestigen is nodig.

Het venster ondersteunt de bestaande Nederlandse/Engelse taalkeuze en
hergebruikt de BaseButton van het project. Tijdens een actieve,
startende, gepauzeerde of demo-simulatie is het venster alleen-lezen,
net als de legacy score-instellingen.

## Technische werking

| Onderdeel | Verantwoordelijkheid |
| --- | --- |
| `role_cards.py` | Onwijzigbare startdefinities en voorbeelden, afgeleid van de bestaande catalogus en datamodellen |
| `stakeholder_api.py` | Ophalen van catalogus/kaarten en stateloze backendvalidatie |
| `stakeholderConfigApi.js` | HTTP-verzoeken met de bestaande API-URL-configuratie |
| `configuration.js` | Frontendvalidatie, berekening van relatieve gewichten |
| `stakeholderConfigStore.js` | Afzonderlijke rolconcepten en bevestigde kopieën in Pinia |
| `StakeholderRoleSelector.vue` | Selectie van de zeven kaarten |
| `StakeholderCriteriaEditor.vue` | Criteriaselectie, gewichten, onderbouwingen en foutmeldingen |
| `StakeholderConfigModal.vue` | Samenstellen van het instellingenvenster en afhandeling van de bevestiging |

```mermaid
flowchart TD
    A["Simulatiedashboard"] --> B["StakeholderConfigModal"]
    B --> C["Pinia: zelfstandige concepten per rol"]
    B --> D["GET /api/v1/stakeholders/catalogue"]
    D --> E["Backend: criteriacatalogus en startkaarten"]
    C --> F["Frontendvalidatie"]
    F --> G["POST /api/v1/stakeholders/validate"]
    G --> H["StakeholderRole.from_dict"]
    H --> I["StakeholderCalculator.validate_role"]
    I --> J{"Geldig?"}
    J -->|Ja| K["Bevestigde definitie per rol"]
    J -->|Nee| L["Foutmelding, geen nieuwe bevestiging"]
    K -.-> M["Toekomstige scoreberekening met IndicatorSet"]
```

### API-contract

- `GET /api/v1/stakeholders/catalogue` levert `schemaVersion`,
  `catalogueVersion`, `criteria`, `indicators`, `roles` en
  `criterionDefaults`. Iedere rol bevat een volledige
  `StakeholderRole.to_dict()`-definitie en gelokaliseerde kaartinformatie.
- `POST /api/v1/stakeholders/validate` ontvangt exact het bestaande
  ME-09-formaat van een stakeholderdefinitie en gebruikt
  `StakeholderRole.from_dict` plus `StakeholderCalculator.validate_role`.
  Er vindt geen evaluatie met fictieve meetgegevens plaats.

Voorbeeld van een bevestigingsverzoek:

```json
{
  "schemaVersion": 1,
  "catalogueVersion": 1,
  "stakeholder": "Schoolbestuur",
  "description": "Perspectief van de school",
  "author": "",
  "cohort": "",
  "criteria": [
    {
      "criterion": "road_safety",
      "value": "safety",
      "weight": 60,
      "formula": "scale(lane_departures_school_zone, 3, 0)",
      "why": "Leerlingen moeten veilig over straat naar school kunnen."
    },
    {
      "criterion": "liveability",
      "value": "health",
      "weight": 40,
      "formula": "scale(passes_school_tiles, 20, 0)",
      "why": "Ik wil hinder bij de ingang beperken."
    }
  ],
  "aggregation": "weighted_sum"
}
```

Bij succes antwoordt de backend met HTTP 200,
`{"valid": true, "definition": ...}`. Ongeldige definities krijgen
HTTP 422 en een foutbericht met code `invalid_stakeholder_definition`
of `invalid_formula` (inclusief criterium bij een formulefout).
De endpoints zijn stateloos: ze leveren openbare metadata of
valideren alleen de meegestuurde definitie; ze wijzigen geen
simulatiestatus, databank of legacy scoreconfiguratie. Er is geen
nieuwe authenticatie- of opslagvoorziening toegevoegd.

### Validatie en concepten

De frontend valideert een unieke selectie uit de vaste catalogus,
de juiste value tags, een aanwezige formule, eindige niet-negatieve
numerieke gewichten, een eindige som, minimaal één positief gewicht
en een niet-lege onderbouwing per geselecteerd criterium. De backend
controleert deze voorwaarden onafhankelijk, plus schemaversies,
aggregatie en de ME-11-formulesyntax. Een syntaxvalidatie garandeert
nog niet dat een toekomstige run alle benodigde meetwaarden bevat.

De Pinia-store bewaart concepten en bevestigde definities afzonderlijk
per stabiele rol-ID. Een verandering trekt de bevestiging van die rol
in. Een vertraagde API-reactie voor een gewijzigd of gereset concept
kan de nieuwe configuratie niet bevestigen. Bij het sluiten van het
venster blijven de concepten en eerdere bevestigingen behouden;
reacties van nog lopende validaties worden genegeerd. Bij het verlaten van de
simulatiepagina of herladen van de applicatie vervallen de gegevens.
Er is geen lokale of permanente opslag en geen server-side gedeelde
stakeholderconfiguratie.

`getConfirmedDefinitions()` levert onafhankelijke kopieën van uitsluitend
bevestigde definitieobjecten, in catalogusvolgorde. Deze vormen het
aansluitpunt voor toekomstige stories die stakeholderberekeningen aan
resultaten koppelen.

## Testen

Gerichte backendtests:

```powershell
python -m pytest backend/tests/test_stakeholder_role_cards.py backend/tests/test_stakeholder_config_api.py -v
```

Gerichte frontendtests (in de frontendmap):

```powershell
npm test -- src/stores/__tests__/stakeholderConfigStore.test.js src/components/stakeholder/__tests__/StakeholderConfigModal.test.js src/logic/stakeholder/__tests__/stakeholderConfigApi.test.js
```

Voer daarna de volledige regressietests en de frontendbuild uit:

```powershell
python -m pytest backend/tests -v
cd frontend
npm test
npm run build
cd ..
```

Handmatige controle in het dashboard:

- Selecteer Schoolbestuur, wijzig 60 naar 120 en controleer aandelen
  van 75% en 25%. Bevestigen moet zonder eigen onderbouwingen onmogelijk
  blijven.
- Vul beide onderbouwingen in en bevestig. Controleer in DevTools dat
  de validatieaanvraag HTTP 200 oplevert.
- Selecteer Mobiliteit, wijzig een gewicht, en keer terug naar
  Schoolbestuur. De instellingen en bevestigingen blijven onafhankelijk.
- Voeg een criterium toe en verwijder het weer. Nooit mag een duplicaat
  ontstaan.
- Test ongeldige invoer, een gewichtssom van nul en een lege
  onderbouwing. Herstel daarna de standaardwaarden.
- Verbreek de backendverbinding en probeer te bevestigen: er moet
  een foutmelding komen en geen nieuwe bevestigde definitie ontstaan.
- Controleer de taalwissel, het sluiten/heropenen van het venster en
  de vergrendeling tijdens een simulatie.
- Open het legacy score-instellingenvenster en start een simulatie
  op de bestaande manier. De bestaande scoreberekeningen mogen niet
  veranderen.

Permanente opslag, het wijzigen van de formule zelf (ME-14),
resultaatvergelijking, import/export en het meenemen van de nieuwe
definities in de simulatieresultaten vallen buiten ME-13.

Het gebruik van de formule-editor en testpreview is gedocumenteerd in [Zelf criteriumformules schrijven en testen (ME-14)](Stakeholder-formules-schrijven.md).
