# ME-10 – Meetgegevens en zonegebonden indicatoren

## ME-10.1 – Bestaande meetgegevens

ME-09 introduceert een vaste indicatorcatalogus en de brononafhankelijke
datastructuur `IndicatorSet`. ME-10 bouwt daarop voort door meetgegevens
uit de simulatie te verzamelen zonder een stakeholder- of categoriescore
te berekenen.

De adapter
[SimulationIndicatorSource](../backend/digital_sim/service/simulation_indicator_source.py)
leest de bestaande gegevens van het `CarModel` en zijn auto's en huizen.
De adapter volgt het contract `IndicatorSource` uit ME-09. De bestaande
`calculate_simulation_scores`, de Mesa DataCollector en de
WebSocket-respons worden in dit eerste onderdeel niet gewijzigd.

### Gebruikte meetgegevens

| Indicator | Bron per auto | Aggregatie vloot |
| --- | --- | --- |
| `km_total` | `CarAgent.distance_travelled_km` | Som |
| `idle_sec` | `CarAgent.time_idle_seconds` | Som |
| `soc_used_pct` | `initial_state_of_charge - state_of_charge` (procentpunt) | Gemiddelde |
| `packages_delivered` | `CarAgent.packages_delivered` | Som |
| `revenue_eur` | Bezorgde pakketten × tarief per pakket | Som |
| `cost_eur` | Afstand × tarief per kilometer | Som |

Voor huizen wordt het aantal daadwerkelijk bezorgde pakketten bepaald
aan de hand van `PackageStatus.DELIVERED` in `House.packages`. Pakketten
in het depot of in de auto tellen niet mee. De vlootwaarde voor
`packages_delivered` wordt uit de autotellers bepaald; huiswaarden
worden niet nogmaals opgeteld.

De huidige autotellers zijn cumulatief gedurende een run. Ze worden
rechtstreeks uit de agent gelezen, niet uit de afgeronde
`get_simulation_state()`-respons of de bestaande statistiekexport.
Zo blijven de oorspronkelijke meetwaarden behouden. Alleen de later te
bouwen gebruikersinterface moet bepalen hoe waarden worden afgerond.

De acculading betreft een verschil in procentpunten, geen meting in kWh.
Bij een hoger eindpercentage dan startpercentage of een ongeldige
accumeting wordt het verbruik als onbekend geregistreerd. De huidige
simulatie kent geen tussentijds opladen; een netto-afname zou bij
tussentijds opladen onvoldoende zijn om het werkelijke verbruik vast te
stellen.

Kosten en opbrengsten zijn modelschattingen, geen werkelijke financiële
metingen. De adapter neemt bij het aanmaken een onafhankelijke kopie
van de bestaande tarieven in `TRIP.cost_per_km` en
`TRIP.revenue_per_package`. Er wordt geen scoreformule uit het oude
model aangeroepen. Bij de latere koppeling aan de simulatielifecycle
moet de adapter bij de start van iedere run worden aangemaakt, zodat de
tarieven gedurende die run gelijk blijven.

### Gebruik van de meetbron

```python
from backend.digital_sim.service.simulation_indicator_source import (
    SimulationIndicatorSource,
)

# model is het CarModel van de huidige simulatierun.
source = SimulationIndicatorSource(model)
indicators = source.collect_indicators("run-001")

fleet_distance = indicators.fleet["km_total"]
payload = indicators.to_dict()
```

De aanroep leest de meetwaarden zonder de simulatie te laten voortbewegen,
tellers te wijzigen of een score te berekenen. Herhaald lezen van dezelfde
modeltoestand levert dezelfde meetgegevens op. Een eerder aangemaakt
`IndicatorSet` wijzigt niet als de auto vervolgens verder rijdt.

### Onbekende waarden

Een werkelijke gemeten nul is een geldige waarde. Ontbrekende,
niet-eindige, negatieve of anderszins ongeldige metingen worden
daarentegen als `None` (`null` in JSON) weergegeven. Een ontbrekende
waarde voor één auto maakt de bijbehorende vlootaggregatie onbekend:
een gedeeltelijke som of gemiddelde wordt niet voorgesteld als de
complete vlootwaarde.

Bij een model zonder auto's zijn de vlootmetingen onbekend. Als de
pakketlijst van een huis ontbreekt of een pakket een onbekende status
heeft, is het aantal bezorgde pakketten voor dat huis onbekend. Een
geldige lege pakketlijst betekent wel nul pakketten.

De passage-, rijstrookafwijkings- en zone-indicatoren uit de catalogus
krijgen in ME-10.1 nog geen metingen. Ook de bestaande boolean
`went_out_of_lane` wordt niet omgezet naar een fictieve gebeurtenisteller.

### Testen

De unit-tests gebruiken deterministische testauto's met dezelfde
meetvelden als het actuele CarAgent en echte Package-domeinobjecten.
Ze controleren de zes indicatoren, vlootaggregatie, huisgegevens, de
meetprecisie, onbekende waarden, nulwaarden, tarieven per run,
onafhankelijke snapshots en het ongewijzigd functioneren van de legacy
scorecalculator.

Voer uit vanaf de hoofdmap van DigitalTwinCity:

```powershell
python -m unittest backend.tests.test_simulation_indicator_source -v
```

De bestaande ME-09-tests kunnen samen met de nieuwe testset worden
uitgevoerd:

```powershell
python -m unittest backend.tests.test_stakeholder_catalogue backend.tests.test_stakeholder_indicator_set backend.tests.test_stakeholder_definitions backend.tests.test_stakeholder_results backend.tests.test_simulation_indicator_source -v
```

### Afbakening en vervolg

ME-10.1 levert een concrete, rechtstreeks aanroepbare meetbron voor de
zes bestaande of afleidbare indicatoren. De automatische koppeling van
deze bron aan start, pauze, hervatten, stoppen en simulatieresultaten
volgt in ME-10.5. De meetbron maakt daarvoor nog geen eigen run-ID aan.
De echte gebeurtenistellers en zones worden in ME-10.2 tot en met
ME-10.4 toegevoegd. De integratietests volgen in ME-10.6.

## ME-10.2 – Gebeurtenisteller voor rijstrookafwijkingen

De bestaande `MovementController` bepaalt of een auto buiten de rijstrook
rijdt aan de hand van de afstand tot de geplande route. De huidige
booleans `is_out_of_lane` en `went_out_of_lane` blijven ongewijzigd
beschikbaar voor de bestaande simulatie en ScoreCalculator.

De nieuwe
[LaneDepartureTracker](../backend/digital_sim/domain/lane_departure_tracker.py)
registreert afzonderlijke gebeurtenissen:

| Waargenomen toestand | Teller |
| --- | ---: |
| Binnen de rijstrook | 0 |
| Buiten de rijstrook | 1 |
| Buiten de rijstrook | 1 |
| Buiten de rijstrook | 1 |
| Terug binnen de rijstrook | 1 |
| Opnieuw buiten de rijstrook | 2 |

De tracker wordt aangeroepen bij de bestaande afstandscontrole, vóór de
positiewijziging van iedere bewegingsstap. Dezelfde bestaande
`out_of_lane_threshold` en strikte vergelijking worden gebruikt. Het is
dus een telling van waargenomen gebeurtenissen op simulatieticks en
geen continue detectie van exacte grensoverschrijdingen tussen twee
ticks. De detectie zelf of het rijgedrag wordt niet aangepast.

Wanneer de auto stilstaat of de simulatie gepauzeerd is en er geen
nieuwe bewegingsmeting plaatsvindt, blijft de toestand van de tracker
ongewijzigd. Een nieuwe bezorgronde beëindigt de lopende afwijking maar
behoudt het cumulatieve aantal gebeurtenissen. Bij een demo-routewissel
wordt dezelfde tracker overgedragen aan de nieuwe MovementController.
Een nieuw automodel heeft een eigen tracker die op nul begint.

### Locatie van een gebeurtenis

Elke nieuwe afwijking krijgt een volgnummer en de ongeronde
mathematische x- en y-coördinaten van de eerste waarneming buiten de
rijstrook. De laatst geregistreerde gebeurtenis blijft beschikbaar via
`CarAgent.last_lane_departure`, ook wanneer de route wordt gereset.
Het volgnummer neemt alleen toe bij een nieuwe afwijking. Daardoor kan
de zonetracker in ME-10.4 de op die stap geregistreerde afwijking
precies één keer verwerken en toetsen of het meetpunt in de schoolzone
ligt.

Er wordt maximaal één nieuwe afwijking per bewegingsstap vastgelegd.
De tracker bewaart alleen de laatste gebeurtenis en de teller, niet een
onbegrensde lijst met historische afwijkingen. De toekomstige
zonetracker moet daarom de volgnummerwijzigingen gedurende de run na
iedere simulatiestap verwerken. Permanente historie valt buiten ME-10.

### Indicatorverwerking

De bestaande meetbron uit ME-10.1 leest `CarAgent.lane_departures` als
geheel getal en bepaalt de vlootwaarde volgens de som-aggregatie uit
de catalogus. Een ontbrekende teller wordt niet afgeleid uit de
oude boolean. `lane_departures_school_zone` blijft onbekend totdat de
zoneverwerking beschikbaar is. Er zijn nu zeven meetbare of
afleidbare indicatoren via de adapter.

### Testen

```powershell
python -m unittest backend.tests.test_lane_departure_tracker backend.tests.test_simulation_indicator_source backend.tests.test_movement_controller -v
```

De tests controleren de overgang tussen binnen en buiten de rijstrook,
de bestaande detectiedrempel, de ongeronde meetlocatie, stilstand, nieuwe
bezorgrondes, vervanging van de MovementController, onafhankelijkheid
van tellers en aggregatie. Daarnaast is een integratietest opgenomen
voor de demo-routewissel van de echte CarAgent via Mesa. Deze test
vereist de reguliere Mesa-afhankelijkheid van de backend.

De resterende gebeurtenistellers voor passages en zonegebonden
afwijkingen worden in ME-10.3 en ME-10.4 toegevoegd. De opslag en
blootstelling van de complete IndicatorSet via de simulatielifecycle
volgen in ME-10.5.
