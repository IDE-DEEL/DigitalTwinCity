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
