# ME-10 – Meetgegevens en zonegebonden indicatoren

Dit document beschrijft de implementatie in volgorde van de subtaken.
De actuele eindstand, de koppeling met de acceptatiecriteria en de
volledige regressietestprocedure staan in ME-10.6.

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

## ME-10.5 – Aggregatie en IndicatorSet

De meetbron `SimulationIndicatorSource` voegt de bestaande
simulatiestatistieken en de ruimtelijke trackers uit ME-10.4 samen
tot één onveranderlijke, versieerbare `IndicatorSet`. Daarmee zijn
alle dertien indicatoren uit de afgesproken catalogus beschikbaar
als de bijbehorende meetgegevens aanwezig zijn. Er worden geen
stakeholder- of categoriescores berekend en de bestaande
ScoreCalculator blijft ongewijzigd.

### Aggregatieregels

| Niveau | Inhoud |
| --- | --- |
| `fleet` | Alle dertien indicatoren, geaggregeerd volgens de catalogus. |
| `cars` | Twaalf indicatoren per oorspronkelijke auto-ID; piekbezetting is geen individuele auto-indicator. |
| `houses` | Bezorgde pakketten en passages per fysieke woning-ID. |
| `zones` | De toepasselijke bijdragen en piekbezetting per fysieke wegtegel, geïdentificeerd door de tegelvariant. |

De meeste vlootindicatoren gebruiken de som van de individuele
autometingen. Voor `soc_used_pct` wordt het rekenkundig gemiddelde
van het batterijverbruik in procentpunten gebruikt. Berekeningen
gebruiken ongeronde waarden. De vlootwaarde van
`max_cars_same_tile` is daarentegen het maximum van de
piekbezettingen van de afzonderlijke tegels, niet de som van
piekbezettingen die op verschillende tijdstippen kunnen zijn gemeten.

De waarden op zoneniveau zijn bijdragen per unieke fysieke tegel.
Hierdoor worden overlappende zonegroepen niet als dubbele
observaties opgeslagen. Een bekende tegel buiten het toepasselijke
gebied heeft een structurele nulbijdrage voor die indicator.
Bijvoorbeeld: een niet-woongebied draagt precies nul bij aan
`km_residential`. Een toepasselijke tegel zonder beschikbare
meetgegevens krijgt `null`, net als tegels waarvoor de piekbezetting
niet bekend is. Zonder auto's zijn er geen vloot- of zonemetingen.
De bestaande tegelbenadering uit ME-10.3 en ME-10.4 blijft behouden.

De woningstructuur omvat zowel woningen uit het bezorgscenario
als alle fysieke woningen op de aangeleverde kaart. Een woning
buiten het bezorgscenario kan gemeten verkeerspassages hebben,
maar krijgt geen fictief bezorgresultaat: `packages_delivered`
blijft `null`. Omgekeerd kan een woning uit het scenario waarvan
geen fysieke tegel bekend is een bezorgresultaat hebben, terwijl
het aantal passages onbekend blijft.

Ontbrekende, niet-eindige en ongeldige meetwaarden blijven
`null`. Wanneer een deel van de noodzakelijke individuele
metingen ontbreekt wordt geen onvolledige som of gemiddelde als
vlootwaarde gepubliceerd. Een tracker die niet bij de actuele
bordmomentopname hoort wordt eveneens als onbeschikbaar beschouwd.
De catalogus behoudt de bestaande identifiers, eenheden,
aggregatieregels en versies; de verwijzingen naar databronnen zijn
bijgewerkt. De catalogusclassificatie `requires_tracking` geeft aan
dat een aparte gebeurtenis- of ruimtelijke tracker nodig is, niet
dat de indicator altijd ontbreekt.

### Simulatielifecycle

Bij het succesvol starten van een model maakt `SimulationService`
een nieuwe `SimulationIndicatorSource` en een unieke run-ID aan.
De economische tarieven worden bij die start vastgelegd in de
meetbron. Dezelfde bron en run-ID worden gebruikt tijdens rijden,
pauzeren, hervatten, stoppen, normale voltooiing en deadlock.

De methode `get_current_indicators()` retourneert op aanvraag een
nieuwe onveranderlijke `IndicatorSet` van de huidige of gestopte run.
Een leesactie voert geen modelstap uit en roept de ScoreCalculator
niet aan. Tijdens een pauze is ook een rechtstreeks step-verzoek via
de service geblokkeerd. Bij een gestopte of voltooide run blijft het
laatste model beschikbaar, zodat dezelfde metingen kunnen worden
opgevraagd totdat een volgende run wordt gestart of de verbinding
wordt gesloten. Een eerder opgehaalde momentopname verandert niet
wanneer de huidige run verdergaat of een nieuwe run begint.

Een nieuw model krijgt een eigen meetbron en ID; het oude model
wordt niet als historie bewaard en na disposal is er geen huidige
momentopname meer beschikbaar. Permanente opslag en het opvragen
van oude runs na een herstart vallen buiten deze story.

### WebSocket-contract

Om afnemers toegang te geven zonder de bestaande frontend of
reguliere simulatie-updates uit te breiden, is een afzonderlijk
leescommando toegevoegd aan dezelfde simulatie-WebSocket:

```json
{"command": "get_indicators"}
```

Bij succes antwoordt de backend met `command: get_indicators`,
`status: success` en `data: IndicatorSet.to_dict()`. De data bevat
de bestaande velden `schemaVersion`, `catalogueVersion`, `runId`,
`source`, `fleet`, `cars`, `houses` en `zones`. Ontbrekende
waarden worden als JSON `null` verstuurd. De run-ID kan door
afnemers worden gebruikt om metingen bij dezelfde run te groeperen.

Zonder geldig model volgt een antwoord met het statusveld
`error` en een duidelijke melding. Een fout tijdens het
lezen van indicatoren wordt gelogd en geweigerd zonder een verder
geldige simulatie te stoppen. De aanvraag is alleen beschikbaar
via de WebSocket-verbinding van de betreffende simulatie; een
nieuwe verbinding heeft geen toegang tot het vorige model.

De bestaande berichten `simulation_started`, `simulation_update`,
`get_stats`, stopberichten en CSV-export behouden hun huidige
inhoud. Er wordt niet bij elke beweging een volledige bordstructuur
geserialiseerd. Een frontend voor de nieuwe indicatoren en
stakeholderberekeningen volgt in latere stories.

### Testen

```powershell
python -m pytest backend/tests/test_spatial_indicator_source.py backend/tests/test_simulation_indicator_integration.py -v
python -m pytest backend/tests -q
```

De nieuwe unit tests controleren de dertien vlootindicatoren, de
juiste scopes, consistente sommen, het gemiddelde batterijverbruik,
maximumbezetting, fysieke woningen buiten het bezorgscenario,
ontbrekende gegevens, onafhankelijkheid van bronnen, nulwaarden en
JSON-serialisatie. Integratietests controleren de run-ID en
tariefmomentopname, pauze/hervatten, natuurlijke voltooiing,
deadlock, stoppen, een nieuwe run en het aparte WebSocket-commando
met behoud van de bestaande statistiekrespons.

## ME-10.6 – Integratietests, regressie en eindstand

ME-10 levert een meetlaag voor het toekomstige stakeholder
scoringssysteem. De bestaande ScoreCalculator blijft verantwoordelijk
voor de huidige categorie- en totaalscores. De nieuwe meetlaag levert
uitsluitend de gegevens waarop stakeholders later eigen formules
kunnen toepassen.

### Samenwerking van de onderdelen

```mermaid
flowchart TD
    Map["Actuele bordindeling (frontend)"] --> Builder["buildBoardTiles"]
    Builder --> Start["WebSocket start + validatie"]
    Start --> Board["BoardZones per run"]
    Board --> Model["CarModel"]
    Start --> Model
    Model --> Controller["MovementController"]
    Controller --> Departure["LaneDepartureTracker"]
    Controller --> Tracker["CarZoneTracker"]
    Departure --> Tracker
    Board --> Tracker
    Model --> Occupancy["TileOccupancyTracker"]
    Tracker --> Source["SimulationIndicatorSource"]
    Occupancy --> Source
    Model --> Source
    Source --> Snapshot["IndicatorSet"]
    Snapshot --> Consumer["get_current_indicators / get_indicators"]
    Model --> Legacy["Bestaande statistieken en ScoreCalculator"]
```

De meetlaag is onafhankelijk van stakeholderformules en de
gebruikersinterface voor scores. Een toekomstige live-twinbron
kan dezelfde `IndicatorSource`-interface implementeren en dezelfde
`IndicatorSet` produceren. Er zijn geen wijzigingen aan de firmware,
de fysieke bordonderdelen of de database nodig.

### Overzicht van de volledige indicatorcatalogus

| Indicator (ID) | Eenheid | Vlootaggregatie | Detailniveau |
| --- | --- | --- | --- |
| `km_total` | km | Som | Auto |
| `km_residential` | km | Som | Auto, wegtegel |
| `idle_sec` | s | Som | Auto |
| `soc_used_pct` | procentpunt | Gemiddelde | Auto |
| `packages_delivered` | pakketten | Som | Auto, woning |
| `revenue_eur` | EUR | Som | Auto |
| `cost_eur` | EUR | Som | Auto |
| `lane_departures` | gebeurtenissen | Som | Auto |
| `lane_departures_school_zone` | gebeurtenissen | Som | Auto, wegtegel |
| `passes_school_tiles` | passages | Som | Auto, wegtegel |
| `junction_passes` | passages | Som | Auto, wegtegel |
| `passes_per_house` | passages | Som | Auto, woning |
| `max_cars_same_tile` | auto's | Maximum | Wegtegel |

Alle indicatoren hebben een vlootwaarde in `fleet`.
De bezettingspiek is een gemeenschappelijke meting en heeft
daarom geen individuele autowaarde. De detailmetingen zijn
optioneel wanneer de relevante bron ontbreekt.

### Gedeeld contract tussen frontend en backend

De vaste testfixture
[`me10_board_layout.json`](../backend/tests/fixtures/me10_board_layout.json)
bevat twee momentopnamen van de bestaande kaart
`frontend/public/data/test-map4.json`:

- `original`: de standaardkaart met 49 wegtegels, 31
  woningidentiteiten op 27 tegels, 21 kruispunttegels en twee
  schooltegels.
- `rearranged`: dezelfde fysieke onderdelen, waarbij de
  schooltegel `4.3-straight` en de woningtegel `2.2-straight`
  van plaats zijn gewisseld. De schooltegel is ook naar
  90 graden gedraaid.

Frontendtests vergelijken de werkelijke uitvoer van
`buildBoardTiles` voor beide kaarten met deze vaste fixture.
De backendtests voeren dezelfde gegevens door de echte
`SimulationStartPayload`-validatie en `BoardZones`-constructie.
Daarmee wordt een afwijking tussen de twee implementaties zichtbaar.
De fixture is een regressiereferentie en geen nieuwe fysieke kaart
of productieconfiguratie. Bij een bewuste wijziging aan de
kaartcatalogus moet de fixture opnieuw worden opgebouwd en
inhoudelijk worden gecontroleerd.

Het nieuwe regressiescenario doorloopt twee deterministische,
rechte bezorgroutes vanuit verschillende startposities op de
standaardkaart en de herschikte kaart. De routes en bezorgpolygonen
zijn vaste, vereenvoudigde testinvoer: dit is geen test van de
automatische routeplanning of de exacte rijstrookgeometrie.
Er wordt met echte CarAgents, bewegingen, pakketten,
bezorgtellers, zonetrackers en een SimulationService gewerkt;
de integratietest vereist Mesa.

Bij gelijke routes en bezorgopdrachten moeten onder andere
de volgende eigenschappen behouden blijven:

- Twee pakketten worden bezorgd en de reguliere simulatie eindigt.
- De totale afgelegde afstand, legacy-statistieken en scores zijn
  gelijk tussen de twee kaarten.
- Op de oorspronkelijke locatie wordt na de omwisseling niet meer
  een passage langs de verplaatste schooltegel geteld.
- Het voormalige schoolwegdeel wordt nu als woningdragende
  tegel gemeten, zodat de woonafstand en woningpassages toenemen.
- De maximale bezetting is gebaseerd op gemeenschappelijke
  waarnemingen, niet op het totaal van alle bezoeken.
- Nieuwe meetmomentopnamen krijgen een eigen run-ID. Eerdere
  momentopnamen blijven onveranderd.
- Opvragen van indicatoren wijzigt de bestaande score of CSV-export
  niet.

Daarnaast controleert een deterministische contracttest zonder Mesa
de afzonderlijke zonebijdragen op beide kaarten, inclusief een
rijbaanafwijking op de voormalige schoolzonebuur en een passage
over de nieuwe schoolpositie, en de JSON-roundtrip van de
`IndicatorSet`.

### Traceerbaarheid van de acceptatiecriteria

| Acceptatiecriterium | Implementatie en testbewijs |
| --- | --- |
| Meetgegevens onafhankelijk van scores; bestaande gegevens hergebruiken | `SimulationIndicatorSource`, `test_simulation_indicator_source.py` |
| De afgesproken indicatoren kennen meetwaarden | `test_spatial_indicator_source.py`, volledige catalogus |
| Afzonderlijke rijbaanafwijkingen registreren | `LaneDepartureTracker`, `test_lane_departure_tracker.py` |
| Afwijkingen in de schoolzone afzonderlijk tellen | `CarZoneTracker.observe_departure`, `test_zone_tracker.py` |
| Schoolpassages, woonafstand en kruispuntpassages registreren | `CarZoneTracker`, `test_zone_tracker.py` |
| Zones baseren op bestaande bordonderdelen en actuele posities | `buildBoardTiles`, `BoardZones`, frontend- en backendcontracttests |
| Zones volgen verplaatste onderdelen; geen nieuwe fysieke onderdelen | `me10_board_layout.json`, `test_me10_board_contract.py` |
| Geen onterechte dubbele gebeurtenissen bij meerdere stappen | `test_lane_departure_tracker.py`, `test_zone_tracker.py` |
| Meetgegevens per auto en run beschikbaar; correcte aggregatie | `test_spatial_indicator_source.py`, `test_simulation_indicator_integration.py` |
| Onbekende waarden niet als fictieve meetwaarden weergeven | `test_simulation_indicator_source.py`, `test_spatial_indicator_source.py` |
| Reset bij nieuwe run; pauze en hervatten behouden metingen | `test_simulation_indicator_integration.py`, `test_me10_board_contract.py` |
| Brononafhankelijke IndicatorSet beschikbaar | `IndicatorSet`, `IndicatorSource`, JSON-roundtriptests en `get_indicators` |
| Bestaande simulatie en ScoreCalculator blijven functioneren | Volledige backendregressie, `test_me10_board_contract.py`; bestaande score-, statistiek- en exporttests |
| Alle bestaande en nieuwe tests slagen | Uitvoering van de volledige backend- en frontendsuites in de reguliere ontwikkelomgeving |

Deze tabel koppelt alle acceptatiecriteria aan implementatie
en verificatie. De uitvoer van de volledige testsuite en de
peerreview moeten bij de afronding van de pull request nog
worden bevestigd; de tabel is geen verklaring dat daarmee
automatisch aan de Definition of Done is voldaan.

### Regressie uitvoeren

Gebruik de normale backendomgeving en voer vanaf de hoofdmap uit:

```powershell
python -m pytest backend/tests/test_me10_board_contract.py -v
python -m pytest backend/tests -q
```

Voor de frontend:

```powershell
cd frontend
npm test -- src/logic/domain/__tests__/boardZoneBuilder.test.js src/stores/__tests__/simulationParameterStore.test.js
npm test
npm run build
cd ..
```

De volledige backendtests vereisen de projectafhankelijkheden,
waaronder Mesa. Een overgeslagen integratietest is geen bevestiging
van een geslaagde integratie. De echte testsuite moet daarom in de
normale projectomgeving worden uitgevoerd.

### Handmatige controle via de WebSocket

De nieuwe metingen kunnen via een testclient op dezelfde
simulatieverbinding gecontroleerd worden. Start daarvoor een
simulatie met een geldig startpayload inclusief `boardTiles`.
Een nieuwe losse WebSocket-verbinding deelt geen bestaand
simulatiemodel met de dashboardverbinding.

1. Vraag `get_indicators` op zodra de run gestart is en controleer
   de `runId`, dertien vlootvelden en de detailstructuren.
2. Laat auto's rijden en vraag de indicatoren opnieuw op.
3. Pauzeer en lees tweemaal: de run-ID en waarden blijven gelijk.
4. Hervat, laat verder rijden en stop. De laatste meetgegevens
   blijven op dezelfde verbinding opvraagbaar.
5. Start een andere run met de schooltegel op een nieuwe positie.
   De run-ID verandert en de tellers starten opnieuw. Controleer
   dat de relevante indicatoren bij de actuele indeling horen.
6. Start desgewenst zonder `boardTiles`: de bestaande statistieken
   blijven beschikbaar, maar de zonegebonden indicatoren zijn
   `null` en `zones` is leeg.

### Grenzen van de huidige implementatie

De meeste zone-indicatoren gebruiken volledige tegels als
benadering van verkeersblootstelling. Er worden geen gemeten
geluids-, emissie-, letsel- of verkeersopstoppingswaarden
voorgesteld. Bezetting en afwijkingen zijn metingen op
simulatieticks en geen continue metingen tussen ticks.
Batterijverbruik is een netto-afname in procentpunten; kosten
en opbrengsten worden berekend met modelschattingen.
Nieuwe bordindelingen worden verwerkt bij de volgende run;
de geometrie blijft tijdens de actieve run onveranderd.

De fysieke Digital Twin als tweede meetbron, stakeholderformules,
rolspecifieke scores, presentatie in het dashboard en permanente
opslag van simulatieruns behoren niet tot ME-10.
