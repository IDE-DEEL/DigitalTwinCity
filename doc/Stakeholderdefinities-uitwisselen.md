# Stakeholderdefinities importeren en exporteren (ME-17)

## JSON-contract

Een definitiebestand gebruikt rechtstreeks het versieerbare JSON-contract van
`StakeholderRole.to_dict()`. Er wordt geen tweede representatie van de
configuratie ingevoerd. Voorbeeld:

```json
{
  "schemaVersion": 1,
  "catalogueVersion": 1,
  "stakeholder": "Mobiliteit",
  "description": "Gemeentelijk mobiliteitsperspectief",
  "author": "Voorbeeldstudent",
  "cohort": "2026",
  "criteria": [
    {
      "criterion": "traffic_congestion",
      "value": "accessibility",
      "formula": "scale(max_cars_same_tile, 5, 1)",
      "weight": 100,
      "why": "Een lage piekbezetting beperkt congestie."
    }
  ],
  "aggregation": "weighted_sum"
}
```

Alle velden zijn verplicht in dit uitwisselingsformaat. Auteur, cohort en
beschrijving zijn tekstvelden en mogen leeg zijn. De rolnaam is de canonieke
Nederlandstalige naam uit de bestaande rolcatalogus, onafhankelijk van de
weergavetaal. De gewichten zijn de oorspronkelijke swinggewichten, niet de
afgeronde percentages. Alleen ondersteunde schema- en catalogusversies worden
geaccepteerd. Er vindt geen automatische conversie plaats.

De maximale bestandsgrootte van een definitie is 64 KiB (65.536 bytes).
Bestanden worden als UTF-8 JSON gelezen; een UTF-8 BOM wordt geaccepteerd.
Dubbele JSON-sleutels en niet-eindige getallen worden afgewezen.

Een volledige beoordeling wordt geëxporteerd in een afzonderlijk document met
`kind: "stakeholder-assessment"`, `schemaVersion: 1`, een `run`-object met
runmetadata en een `assessment`-object met de oorspronkelijke beoordeling.
Dit formaat is bedoeld voor verslaglegging, niet voor het importeren van runs
of beoordelingen. Alleen de gebruikte indicatorwaarden worden meegenomen; de
volledige IndicatorSet en gebruikersidentiteit uit de database worden niet
geëxporteerd.

## Definitie exporteren

1. Open **Stakeholderrollen** in het simulatiedashboard en selecteer een rol.
2. Vul desgewenst auteur, cohort en beschrijving in. Dit zijn door de student
   gekozen gegevens, niet de accountgegevens uit de database.
3. Pas de criteria, formules, gewichten en onderbouwingen aan en bevestig de
   configuratie via de backend.
4. Kies **Exporteer definitie (JSON)**. Alleen een bevestigde configuratie kan
   worden geëxporteerd. De browser downloadt een JSON-bestand.

Na een wijziging moet de configuratie opnieuw worden bevestigd.

## Definitie importeren

1. Kies bij **Importeer definitie (JSON)** een eerder geëxporteerd bestand.
2. De backend controleert de oorspronkelijke bytes via
   `POST /api/v1/stakeholders/imports/validate`. De backend controleert de
   structuur, rol, schema- en catalogusversie, value tags, formules, gewichten
   en onderbouwingen met de bestaande datamodellen en formule-engine.
3. Bekijk de importpreview met de metadata, criteria, oorspronkelijke en
   relatieve gewichten, formules en redenen.
4. Kies **Bevestig en pas toe** of **Annuleren**. Pas na bevestiging wordt de
   bijbehorende rol vervangen en als gevalideerde configuratie beschikbaar
   gesteld voor een nieuwe beoordeling. Andere rollen blijven ongewijzigd.

Een ongeldige, te grote of niet-ondersteunde definitie wordt afgewezen.
Annuleren, een mislukte import en een verouderde validatierespons veranderen
geen bestaande configuratie. Tijdens een actieve of gepauzeerde simulatie
kan de configuratie niet worden geïmporteerd of gewijzigd.

De definities blijven beschikbaar binnen de bestaande sessie. Er wordt geen
centrale bibliotheek aangelegd; bewaar het JSON-bestand om de definitie later
opnieuw te gebruiken. Deel het bestand alleen met personen voor wie ook de
ingevulde auteur, cohort en onderbouwingen bestemd zijn.

## Beoordeling exporteren

Open **Opgeslagen simulaties** of het onderdeel stakeholderresultaten in
**Simulatie Statistieken**. Selecteer een opgeslagen beoordeling en kies
**Exporteer beoordeling (JSON)**. Ook in de vergelijkingsweergave is voor elke
beoordeling een aparte exportknop beschikbaar.

Het resultaat bevat de run-ID, scenario, uitvoeringsdata en status; de
beoordelings-ID, datum, oorspronkelijke definitie en het volledige
scoreoverzicht (gebruikte indicatorwaarden, criteriumscores, gewichten,
genormaliseerde gewichten, bijdragen en totaalscore voor deze stakeholder).
De export gebruikt uitsluitend de opgeslagen snapshot. Gewichten en scores
worden niet opnieuw berekend of afgerond. Een ongeldige of onvolledige
beoordeling kan niet worden geëxporteerd. De bestaande CSV-export blijft
ongewijzigd.

## Tests

Voer vanaf de hoofdmap `python -m pytest backend/tests` uit. Voer vanuit
`frontend` de opdrachten `npm test` en `npm run build` uit.

De nieuwe tests controleren onder meer de JSON-roundtrip van de zeven
rolkaarten, afwijzing van ongeldige bestanden, de groottebegrenzing in bytes,
annuleren en bevestigen van imports, het onafhankelijk bewaren van rollen,
en export van historische beoordelingen.
