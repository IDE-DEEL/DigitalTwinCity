# ME-15 – Simulatieruns opslaan en opnieuw beoordelen

## Doel

Een student beoordeelt dezelfde gemeten simulatierun meerdere keren zonder
de simulatie opnieuw uit te voeren. De bestaande ScoreCalculator blijft
ongewijzigd. De opgeslagen indicatoren zijn geen formulepreview-waarden.

## Datamodel en opslag

De bestaande PostgreSQL-database wordt gebruikt via SQLAlchemy. Bij de start
van de backend maakt de bestaande `Base.metadata.create_all` de twee nieuwe
tabellen aan als deze nog niet bestaan. Bestaande tabellen, de bestaande
export en de databasevolumes worden niet gewijzigd.

| Tabel | Identificatie | Inhoud |
| --- | --- | --- |
| `simulation_runs` | `run_id` (UUID, hexadecimale notatie) | Eigenaar, eindtijd en onveranderlijke JSON-snapshot |
| `stakeholder_assessments` | `assessment_id` (UUID) | Verwijzing naar run, aanmaaktijd en JSON-snapshot van een beoordeling |

Elke run bevat `schemaVersion: 1`, de run-ID van de IndicatorSet, de naam
van het scenario, start- en einddatum (UTC), de demomodus en de eindstatus.
De volledige IndicatorSet bevat vloot-, auto-, huis- en zonegegevens,
inclusief de versie van de indicatorcatalogus. Een ontbrekende
indicator blijft `null`; deze wordt nooit vervangen door een verzonnen waarde.

De beoordeling bevat een eigen ID en tijdstip, de run-ID, de gebruikte
stakeholderdefinitie (inclusief formule, criterium, gewicht en
onderbouwing) en het bestaande `StakeholderScore`-resultaat met alle
gebruikte indicatorwaarden, genormaliseerde gewichten, criteriumscores
en gewogen bijdragen. Een scoreberekening wijzigt geen metingen.

De repository biedt uitsluitend toevoegen en ophalen aan. De primaire
sleutels, vreemde sleutel en controle op de eigenaar voorkomen dat een
beoordeling aan een verkeerde run wordt gekoppeld. Het herhaald aanbieden
van exact dezelfde runsnapshot aan dezelfde eigenaar is idempotent.
Iedere nieuwe succesvolle beoordeling krijgt een nieuwe ID, ook als
de gebruikte definitie identiek is en de score daarom hetzelfde is.

## Levenscyclus van een run

De WebSocket-controller legt bij het starten de geauthenticeerde eigenaar,
scenarionaam, demostatus en starttijd vast. Bij een terminale gebeurtenis
haalt de RunRecorder de laatste IndicatorSet op vóór het model wordt
vervangen of verwijderd. De eerste terminale gebeurtenis bepaalt de
status. Pauzeren of hervatten leidt niet tot opslag.

| Status | Betekenis |
| --- | --- |
| `completed` | De simulatie is volledig uitgevoerd |
| `stopped` | De gebruiker heeft de simulatie gestopt |
| `deadlocked` | De simulatie is voortijdig beëindigd door een deadlock |
| `disconnected` | De WebSocket-verbinding is verbroken |
| `replaced` | Een nieuwe run vervangt een actieve run |
| `failed` | De simulatie is voortijdig beëindigd door een fout |

De databasebewerking wordt buiten de asyncio-eventloop uitgevoerd.
Een stop- of herstartverzoek dat arriveert tijdens het opslaan van een
eindresultaat kan niet tot een tweede snapshot voor dezelfde run leiden.
Bij een opslagfout blijft de initiële snapshot beschikbaar voor een
volgende opslagpoging zolang de recorder bestaat. In een bereikbaar
eindbericht staat `runStorage.status` (saved, error of not_authorized).
De frontend meldt een fout of ontbrekende autorisatie.

Een geforceerde beëindiging van het backendproces of een onbereikbare
database kan verlies van nog niet vastgelegde gegevens veroorzaken.
ME-15 is geen herstelmechanisme voor een gecrasht proces. Er worden
geen oude runs met terugwerkende kracht aangemaakt.

## Autorisatie

De toepassing kent toegangscodes met sessiecookies, niet afzonderlijke
studentaccounts. Eigenaarschap wordt dan ook gekoppeld aan de interne
ID van de gevalideerde toegangscode (`code_<id>`) of de bestaande
beheerderidentiteit (`admin`). De code zelf en het sessietoken worden
niet opgeslagen in de nieuwe tabellen. De eigenaar wordt nooit uit
een gebruikerspayload overgenomen.

- De backend controleert de handtekening en vervaldatum van de cookie.
- Een toegangscode moet nog bestaan, niet ingetrokken zijn en niet
  verlopen zijn.
- Bij WebSocket-start wordt ook de herkomst gecontroleerd: dezelfde
  host of een frontend-origin in `CORS_ALLOW_ORIGINS`.
- Historieverzoeken vragen bij iedere aanvraag opnieuw om autorisatie.
- Lijst, detail en nieuwe beoordeling zijn beperkt tot de eigen runs.
  Een ID van een vreemde run geeft dezelfde 404 als een onbekende ID.
- Ook een beheerder heeft in deze functionaliteit alleen toegang tot
  de runs van de eigen identiteit. Er is geen beheerdersoverzicht.
- Een anonieme legacy-client kan nog simuleren, maar slaat geen
  historie op. Bij een aanwezige frontend verschijnt een melding
  wanneer het eindbericht geen opgeslagen run kan bevestigen.

Studenten die dezelfde toegangscode gebruiken, delen dezelfde historie.
Een nieuwe toegangscode geeft geen toegang tot de historie van een oude
code. Dit volgt uit het bestaande autorisatiemodel en introduceert geen
multi-useraccounts. Een verlopen of ingetrokken code heeft geen toegang
meer tot opgeslagen resultaten. Zorg in ontwikkeling dat de bestaande
sessiecookies bij zowel HTTP- als WebSocket-verzoeken worden verzonden
en configureer de werkelijke frontend-origin in `CORS_ALLOW_ORIGINS`
bij verschillende frontend- en backend-hosts of poorten.

## Backend-API

De routes gebruiken de bestaande sessieauthenticatie en sturen geen
cacheerbare privéresultaten terug.

| Methode | Route | Resultaat |
| --- | --- | --- |
| GET | `/api/v1/simulation-runs` | Overzicht van eigen runs, zonder meetgegevens |
| GET | `/api/v1/simulation-runs/{runId}` | Run met IndicatorSet en eerdere beoordelingen |
| POST | `/api/v1/simulation-runs/{runId}/assessments` | Nieuwe beoordeling (201) |

De POST-body is de bestaande versioned StakeholderRole-definitie, zonder
extra testwaarden of eigenaarvelden. De backend gebruikt de opgeslagen
IndicatorSet en de bestaande StakeholderCalculator met formule-engine.
Ongeldige definities, ontbrekende meetwaarden en rekenfouten geven
een 422 met een duidelijke foutmelding; er wordt dan geen beoordeling
opgeslagen. Ongeldige sessies geven 401, vreemde/ontbrekende runs 404,
en databasefouten 503. Schrijvende verzoeken vereisen JSON en een
toegestane herkomst.

## Frontend

1. Log in met een geldige toegangscode.
2. Start en beëindig een simulatie. Een handmatig gestopte run wordt
   onderscheiden van een volledig uitgevoerde run.
3. Open **Opgeslagen simulaties** in het simulatiedashboard.
4. Selecteer een run. De metadata en opgeslagen vlootindicatoren
   zijn zichtbaar. De overige detailindicatoren staan in de IndicatorSet.
5. Kies **Stakeholderrollen configureren**. Pas criteria, formule en
   gewicht aan, voeg onderbouwingen toe en bevestig de configuratie
   via de bestaande ME-13/ME-14-editor.
6. Sluit de editor. De geselecteerde opgeslagen run wordt opnieuw geopend.
7. Kies de bevestigde definitie en klik **Bereken en sla beoordeling op**.
8. Bekijk de score en volledige uitsplitsing. Herhaal met een andere
   stakeholder of een gewijzigde definitie.
9. Kies een oudere beoordeling om de oorspronkelijke score, definitie,
   formules en onderbouwingen te bekijken. Ook de daarin opgeslagen
   definitie kan opnieuw worden gebruikt.

Na het herladen van de pagina blijven de runs en beoordelingen
beschikbaar voor dezelfde geldige toegangscode. Niet-bevestigde en
losse frontendconcepten worden niet permanent opgeslagen. De
resultaatvergelijking naast elkaar volgt in ME-16, import/export van
definities in ME-17. De bestaande CSV-export blijft ongewijzigd.

## Testen

Voer vanaf de projectroot met de bestaande backend-omgeving uit:

```powershell
python -m pytest backend/tests/test_run_history.py backend/tests/test_run_history_api.py backend/tests/test_run_history_websocket.py -v
python -m pytest backend/tests -q
cd frontend
npm test
npm run build
```

De database-integratietests gebruiken een afzonderlijk tijdelijk
SQLite-bestand via SQLAlchemy; ze schrijven niet naar de projectdatabase.
Ze testen ook echte ondertekende sessiecookies, toegangscodes en
eigenaarisolatie. De WebSocket-integratietests gebruiken de werkelijke
simulatie met een gecontroleerde opslaglaag.

Test daarnaast met de bestaande PostgreSQL-database en applicatie:

- Voltooi een simulatie en stop een tweede voortijdig.
- Herlaad de pagina en controleer voor beide de eindstatus en originele waarden.
- Maak twee beoordelingen met een andere formule of ander gewicht; controleer
  dat beide blijven bestaan en dat de eerste score en zijn definitie niet wijzigen.
- Herbeoordeel met exact dezelfde definitie; de score blijft gelijk, de
  beoordeling heeft een nieuwe ID.
- Gebruik een geldig formulier met een ontbrekende indicator en controleer
  de duidelijke foutmelding en het onveranderde aantal beoordelingen.
- Wissel naar een andere geldige toegangscode in een aparte browsersessie.
  Deze mag geen run van de eerste toegangscode kunnen ophalen of beoordelen,
  ook niet rechtstreeks met de run-ID in de API.
- Herstart de backend en controleer dat de resultaten nog aanwezig zijn.
- Controleer de bestaande score-instellingen, statistieken en CSV-export.

Gebruik geen `docker compose down -v`: dit verwijdert de databasevolumes
en daarmee mogelijk de bestaande en nieuwe gegevens.
