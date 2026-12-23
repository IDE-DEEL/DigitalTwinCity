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

## ME-10.3 – Dynamische zones

De zones worden afgeleid van de bestaande fysieke bordonderdelen.
De frontend levert bij het startverzoek een momentopname van het
actuele bord aan de backend via het optionele veld `boardTiles`.
Een bordonderdeel bevat de volgende informatie:

| Veld | Betekenis |
| --- | --- |
| `variant` | Identiteit van het fysieke bordonderdeel |
| `type` | Type wegdeel volgens de bestaande tegelcatalogus |
| `x`, `y` | Actuele positie op het SVG-raster |
| `rotation` | Actuele rotatie in stappen van 90 graden |
| `connections` | Kardinale wegaansluitingen na rotatie |
| `houseIds` | Identiteiten van alle fysieke woningen op de tegel |

De variant verwijst naar de oorspronkelijke tegel, niet naar de
actuele positie. De bestaande `HOUSE_INSTANCES`-catalogus koppelt
woningen via het oorspronkelijke positievoorvoegsel van een variant
aan de fysieke tegel. Varianten met hetzelfde oorspronkelijke
voorvoegsel worden beschouwd als alternatieven voor hetzelfde
woningdragende bordonderdeel. De standaardkaart bevat volgens deze
catalogus 31 woningidentiteiten op 27 tegels. Ook woningen die niet
in het geselecteerde bezorgscenario voorkomen worden meegenomen.

### Afbakening van de zones

| Zone | Definitie |
| --- | --- |
| Schooltegels | De fysieke varianten `4.3-straight` en `4.4-curve`. |
| Schoolzone | De schooltegels en direct aangrenzende wegtegels met wederzijds aansluitende wegverbindingen. |
| Woongebied | Iedere wegtegel met minstens één woning uit de bestaande catalogus. |
| Kruispunt | Iedere tegel van type `t_split`, `cross_split`, `roundabout`, `t_split_in` of `t_split_out`, inclusief de depotvertakkingen. |

Deze zones kunnen overlappen. Een schooltegel kan bijvoorbeeld ook
tot een woongebied behoren. De zones gebruiken de volledige
tegeloppervlakken, niet afzonderlijke rijstrookpolygonen of een
wettelijke schoolzoneafstand. Dit is een expliciete benadering voor
de huidige schaal van het bord. Een passage langs de school wordt
later bepaald op basis van de schooltegels; de ruimere schoolzone is
bedoeld voor het toewijzen van onder meer rijbaanafwijkingen.

De frontend gebruikt de bestaande wegdefinities uit `TILE_LANES` en
de bestaande rotatiefuncties. De backend controleert de structuur,
posities, richtingwaarden en unieke tegel- en woningidentiteiten.
`BoardZones` slaat de gevalideerde zones onveranderlijk op in het
`CarModel`. De backend gebruikt de door de frontend aangeleverde
bordidentiteiten, woningkoppelingen en aansluitingen; het is geen
onafhankelijke fysieke borddetectie.

Tijdens de simulatie kunnen ongeronde mathematische posities via
`BoardZones.tile_at(x, y)` worden gekoppeld aan een tegel. Hierbij
wordt de y-as eenmaal omgezet met `svg_y = map_rows - y`.
De tegelgrenzen zijn halfopen: bij een gedeelde grens wordt één
tegel gekozen. Een positie buiten het bord of op een lege plaats
levert geen tegel op.

Wanneer het bord wordt verplaatst of gedraaid, worden de zones
opnieuw opgebouwd bij de volgende start. Tijdens een actieve of
gepauzeerde run blijft de momentopname onveranderd. De huidige
simulatie gebruikt een vierkant raster van 7 bij 7 tegels.
Oudere clients zonder bordmetadata blijven werken; hun zonegegevens
zijn onbekend, niet automatisch nul. Ook een onbeschikbare of
onvolledige kaart wordt in de frontend niet als gemeten lege stad
gepresenteerd. Een ongeldige meegestuurde lay-out wordt geweigerd
voordat een bestaande simulatie wordt vervangen.

Deze wijziging past de bestaande routeplanning, bezorglocaties en
scoreberekening niet aan. De bestaande woningpositiegegevens voor
bezorging worden niet herschreven; uitsluitend de ruimtelijke
indicatorzones volgen de fysieke tegelidentiteiten. Het daadwerkelijk
tellen van zonepassages, afstand in woongebieden en afwijkingen in
de schoolzone wordt in ME-10.4 geïmplementeerd.

### Testen

```powershell
python -m unittest backend.tests.test_board_zones -v
cd frontend
npm test -- src/logic/domain/__tests__/boardZoneBuilder.test.js src/stores/__tests__/simulationParameterStore.test.js
```

De tests controleren de verplaatsing en rotatie van bordonderdelen,
wederzijdse wegaansluitingen, tegelgrenzen en coördinatenconversie,
ontbrekende of dubbele gegevens en onafhankelijkheid van
momentopnamen. De integratietest controleert de bordmomentopname
bij het starten van meerdere simulatieruns en vereist Mesa.

## ME-10.4 – Zonegebonden indicatoren verzamelen

Iedere auto krijgt een eigen `CarZoneTracker` als de gevalideerde
bordmomentopname beschikbaar is. De tracker kent alleen de bordzones
en meetgegevens; hij berekent geen scores. De bestaande
`MovementController` geeft na elke bewegingsstap de twee ongeronde
eindpunten van het werkelijk afgelegde lijnstuk door via
`last_movement`. De `CarAgent` verwerkt die beweging direct. Dit geldt
zowel voor reguliere bezorgroutes als voor demo-routes.

De afstandsmeter deelt een lijnstuk op bij de horizontale en verticale
rastergrenzen. Per deelstuk wordt het middelpunt gebruikt om de
bijbehorende tegel te bepalen. De lengte van het deelstuk wordt
omgerekend met de bestaande schaal van 100 meter per tegel. Alleen de
lengte binnen een woningdragende tegel telt mee voor
`km_residential`. Een lijnstuk dat meerdere tegels doorkruist telt dus
niet volledig mee voor ieder gebied. Een tegel die slechts in een
hoekpunt wordt geraakt telt niet als bezocht tussenliggend deelstuk.
De bestaande globale afstandsteller blijft ongewijzigd.

### Beschikbare metingen

| Indicator | Meetwijze | Bron |
| --- | --- | --- |
| `km_residential` | Som van daadwerkelijk gereden deelafstanden binnen woningdragende tegels (km). | `CarAgent.zone_tracker.km_residential` |
| `passes_school_tiles` | Iedere afzonderlijke binnenkomst op een fysieke schooltegel. | `CarAgent.zone_tracker.passes_school_tiles` |
| `junction_passes` | Iedere afzonderlijke binnenkomst op een kruispunt- of rotondetegel. | `CarAgent.zone_tracker.junction_passes` |
| `lane_departures_school_zone` | Iedere nieuwe rijbaanafwijking waarvan de oorspronkelijke meetpositie in de ruimere schoolzone ligt. | `CarAgent.zone_tracker.lane_departures_school_zone` |
| `passes_per_house` | Som van woningbezoeken; per fysieke woning is een afzonderlijke teller beschikbaar via `house_passes`. | `CarAgent.zone_tracker.passes_per_house` |
| `max_cars_same_tile` | Hoogste gelijktijdige bezetting van één wegtegel tijdens de run. | `CarModel.tile_occupancy.max_cars_same_tile` |

### Gebeurtenissen en afstand

Een passage is een binnenkomst op een tegel, niet het aantal
simulatiestappen binnen die tegel. Zolang een auto binnen dezelfde
tegel rijdt of stilstaat ontstaat geen volgende passage. Bij het
verlaten en opnieuw binnengaan ontstaat wel een nieuw bezoek.
Een auto die op een tegel wordt geplaatst heeft daar nog geen
passage gemaakt. Een eindpositie exact op een tegelgrens wordt
toegewezen volgens dezelfde halfopen grenzen als in ME-10.3.

Een routeherstart of demo-routewissel kan een auto naar een andere
positie verplaatsen zonder dat de auto die afstand daadwerkelijk rijdt.
Dat wordt niet geregistreerd als beweging. Ook de bestaande
eindpuntcorrectie (het plaatsen van de auto op het laatste waypoint
binnen de doeltolerantie) wordt niet als afgelegde afstand of
passage gemeten. Daarmee blijft de afstandmeting consistent met de
bestaande globale afstandsteller, die deze correctie eveneens
uitsluit.

De rijbaanafwijking wordt toegewezen aan de tegel waar het evenement
begon. Daarvoor gebruikt de tracker het oorspronkelijke meetpunt en
volgnummer uit ME-10.2, niet de latere positie van de auto.
Herhaald aanbieden van hetzelfde evenement telt niet opnieuw mee.
Bij ontbrekende volgnummers is de volledige telling onbekend.

Voor woningen geldt in deze eerste implementatie de tegelbenadering:
een bezoek aan een tegel met twee fysieke woningen telt voor beide
woningen mee. De afgelegde afstand op die tegel wordt voor
`km_residential` daarentegen slechts eenmaal opgeteld. De meting is
een benadering van verkeersblootstelling en geen meting van
geluidsoverlast of afzonderlijke rijstroken langs gevels.

### Bezetting en levensduur

`TileOccupancyTracker` meet de gelijktijdige bezetting van alle
wegtegels bij aanvang van de run en na iedere volledige modelstap,
nadat alle auto's zijn bijgewerkt. Ook geparkeerde en stilstaande
auto's tellen mee voor deze indicator. Dit meet de piek van de
waargenomen simulatieticks en is geen continue meting tussen
twee ticks of directe vaststelling van filevorming.

De trackers bewaren cumulatieve tellers per auto en per tegel.
Read-only momentopnamen van tegelafstanden, bezoeken,
schoolafwijkingen, woningbezoeken en piekbezettingen maken de
volgende aggregatiestap mogelijk zonder historische trajecten
op te slaan. Een ontbrekende bordindeling betekent dat er geen
zonetrackers beschikbaar zijn. Ongeldige bewegingen, een
onderbroken gebeurtenisvolgorde of een onvolledige
bezettingsmeting worden niet als volledige meting gepubliceerd.
Een geldige meting zonder passages heeft wel waarde nul.

Pauzeren voert geen modelstappen uit en verandert de tellers niet.
Een volgende bezorgronde of demo-route behoudt de tellers van de
lopende run. Een nieuw model krijgt nieuwe trackers; de metingen
van eerdere runs worden niet hergebruikt.

De metingen zijn nu beschikbaar in het simulatiemodel. In ME-10.5
worden ze via de bestaande meetbron geaggregeerd tot een volledige
`IndicatorSet` (vloot, auto's, woningen en zones), gekoppeld aan
de simulatielifecycle en beschikbaar gemaakt voor de afnemers.
Deze stap wijzigt geen WebSocket-resultaten, exports,
frontendonderdelen of bestaande scoreformules.

### Testen

```powershell
python -m unittest backend.tests.test_zone_tracker -v
python -m pytest backend/tests -q
```

Unit tests controleren onder andere deelafstanden op tegelgrenzen,
meerdere opeenvolgende tegelbezoeken, hoekpunten, stilstand, nieuwe
bezoeken, toewijzing van afwijkingen aan hun beginpositie, herhaalde
gebeurtenissen, ontbrekende meetgegevens, onafhankelijkheid van
trackers, gelijktijdige bezetting en het uitsluiten van
eindpuntcorrecties. Integratietests met Mesa controleren de
daadwerkelijke modelstappen, herstart van demo-routes, geparkeerde
auto's en afzonderlijke runs.
