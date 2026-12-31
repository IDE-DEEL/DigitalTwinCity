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
