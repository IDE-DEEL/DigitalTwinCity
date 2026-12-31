# Stakeholderresultaten bekijken en vergelijken (ME-16)

## Gebruik

1. Meld je aan en voer een simulatie uit. Laat de simulatie eindigen of stop deze.
2. Open **Opgeslagen simulaties**. Selecteer de run, kies een bevestigde
   stakeholderdefinitie of eerdere definitie en bereken en bewaar een beoordeling.
   Herhaal dit eventueel voor een tweede rol, definitie of run.
3. Open **Statistieken** op de simulatiepagina en kies **Stakeholderresultaten**.
   Kies onder **Overzicht** een run en een bijbehorende opgeslagen beoordeling.
4. Bekijk de stakeholderscore (0–100), de scenario- en rungegevens en de
   beoordeling-ID. De criteriumdetails tonen de oorspronkelijke formule,
   gebruikte indicatoren met eenheden, swinggewicht, genormaliseerd gewicht,
   criteriumscore, gewogen bijdrage en schriftelijke onderbouwing.
5. Kies **Vergelijken** en selecteer twee afzonderlijke beoordelingen (A en B).
   B kan dezelfde run of een andere run gebruiken. De tabel toont gedeelde
   en unieke criteria, gewijzigde instellingen en waar mogelijk verschillen in
   scorepunten. Onder de tabel staan beide volledige uitsplitsingen.

De bestaande tab **Statistieken & legacy scores** bevat nog steeds de bestaande
ScoreCalculator-resultaten, statistieken en export. De Digital Twin-pagina
krijgt geen extra tab.

## Interpretatie van vergelijkingen

| Selectie | Interpretatie |
| --- | --- |
| Verschillende rollen, dezelfde run | De metingen zijn gelijk; perspectieven en beoordelingsregels kunnen verschillen. Bekijk belangen en verschillen per criterium. |
| Verschillende runs, identieke definitie | De beoordelingsregels zijn gelijk. Het verschil in totaalscore is B min A, uitgedrukt in scorepunten. |
| Dezelfde rol en run, gewijzigde definitie | De metingen zijn gelijk; het verschil kan door de gewijzigde criteria, formules of gewichten komen. Er is geen rechtstreeks verschil in totaalscore. |
| Verschillende runs én definities | Contextuele vergelijking; geen rechtstreeks verschil in totaalscore. |
| Dezelfde beoordeling tweemaal | Vraag om twee afzonderlijke beoordelingen; geen vergelijking. |

Identieke definities hebben dezelfde rol, versies, aggregatie, metadata,
criteria, formules, oorspronkelijke gewichten en onderbouwingen. De volgorde
van de criteria is niet van belang. De vergelijking is conservatief: ook een
gewijzigde onderbouwing of tekstueel gewijzigde (mogelijk wiskundig equivalente)
formule geldt als een verschillende definitie. Bij gedeelde criteria is een
criteriumscoreverschil mogelijk wanneer de formule, value tag en versies gelijk
zijn, ook als het gewicht verschilt. Gewichten en gewogen bijdragen blijven
afzonderlijk zichtbaar. Vergelijkingen tonen de waarden neutraal; ze wijzen geen
winnaar aan en berekenen geen algemene stadsscore. Een onvolledige run wordt
expliciet aangegeven omdat de verzamelde meetperiode kan verschillen.

## Gegevens en architectuur

ME-16 hergebruikt de geautoriseerde ME-15-endpoints:

- `GET /api/v1/simulation-runs`: beschikbare eigen runs.
- `GET /api/v1/simulation-runs/{runId}`: IndicatorSet, runmetadata en
  opgeslagen beoordelingen.
- `GET /api/v1/stakeholders/catalogue`: criteriumnamen en indicatoreenheden.

Onafhankelijke selecties laden details pas wanneer een run wordt gekozen.
De UI gebruikt uitsluitend de opgeslagen `definition`- en `result`-snapshots.
Ze leest geen actuele conceptconfiguratie en voert geen criteriumformules
uit. De backend blijft de bron van waarheid voor scores en gewichten.
Er worden geen schrijfacties, databasewijzigingen of nieuwe API's toegevoegd.
Criteria worden op identifier uitgelijnd. De huidige catalogus wordt alleen
voor namen en eenheden gebruikt als de versie overeenkomt met de snapshot.
Bij een andere of niet-beschikbare versie blijft de historische identifier
zichtbaar en worden geen eenheden verzonnen.

Een score wordt alleen getoond wanneer de run-identifiers, definitie,
scorecomponenten en bijbehorende opgeslagen gebruikte indicatorwaarden
consistent zijn. Er worden geen ontbrekende waarden vervangen door nul.
De UI herberekent geen scores; de consistentiecontrole controleert uitsluitend
de relaties tussen opgeslagen gewichten, bijdragen, score en meetwaarden.
Een echte nul blijft beschikbaar. Scorepunten en percentages worden voor
weergave afgerond op maximaal twee decimalen; indicatorwaarden en oorspronkelijke
gewichten behouden hun representatie. Fouten bij laden worden afzonderlijk
getoond; verouderde async reacties worden genegeerd.

## Testen

Voer vanaf de frontendmap uit:

```powershell
npm test -- --run
npm run build
```

Gerichte tests:

```powershell
npx vitest run src/logic/stakeholder/__tests__/assessmentComparison.test.js src/components/stakeholder/__tests__/StakeholderResultsPanel.test.js src/components/advanced/__tests__/StatisticsModal.test.js
```

Controleer ook de volledige backendregressieset vanuit de projectroot:

```powershell
python -m pytest backend/tests
```

Handmatige controle in Docker/localhost:

- Sla beoordelingen voor twee rollen bij één run op. Controleer de twee
  perspectieven en de waarschuwing dat totaalscores niet rechtstreeks
  vergelijkbaar zijn.
- Beoordeel twee runs met exact dezelfde definitie. Controleer B − A.
- Wijzig een formule en gewicht, voeg een criterium toe of verwijder er
  één, en beoordeel dezelfde run opnieuw. Vergelijk oud en nieuw.
- Wijzig daarna de huidige stakeholderconfiguratie. Heropen de statistieken
  en controleer dat bestaande beoordelingen ongewijzigd zijn.
- Controleer een voortijdig gestopte run, een run zonder beoordelingen en
  een tijdelijk verbroken API-verbinding. Een ontbrekende uitslag is geen nul.
- Schakel terug naar legacy scores en controleer de statistieken en CSV-export.
