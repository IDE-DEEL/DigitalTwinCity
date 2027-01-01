# DigitalTwinCity | Testrapport stakeholderbeoordeling

**1 januari 2027 · [ME-18 #1129](https://github.com/IDE-DEEL/DigitalTwinCity/issues/1129) · Voorlopig oordeel**

De belangrijkste gebruikersflows werkten in de [live simulatie](https://digitaltwin.duckdns.org/simulation). De resultaten geven voldoende basis voor een demonstratie. Volledige regressiedekking en formele acceptatie staan nog open.

## Proefopzet en herleidbaarheid

Eén actieve auto, scenario calm, twee volledig uitgevoerde routes. Onderstaande ID’s zijn de eerste acht tekens van de opgeslagen records. De beoordelingen staan bij het gebruikte account. De lokale projectkopieën en de live deployment zijn afzonderlijk getest. Gelijkheid van hun broncode is niet vastgesteld.

| Route en run | Afstand | Pakketten | Rol en beoordeling | Score / 100 |
|---|---:|---:|---|---:|
| Kort 1 · 2e8de360 | 6,748 km | 10 | Mobiliteit A · 8bf6b7bf | 94 |
| Kort 1 · 2e8de360 | 6,748 km | 10 | Gezonde leefomgeving · d937c01d | 89,58 |
| Kort 1 · 2e8de360 | 6,748 km | 10 | Mobiliteit B · c9def687 | 64 |
| Lang 1 · 7160f8c2 | 58,80 km | 31 | Mobiliteit B · 9df8b6e1 | 100 |

## Onafhankelijke rekencontrole

Volgorde van de criteria is congestie, verkeersveiligheid en dienstverlening. De eerste twee scoorden telkens 100. De formule `scale(packages_delivered, 0, 25)` geeft 40 voor 10 pakketten en begrenst 31 pakketten op 100.

| Proef | Verwachte gewogen bijdragen | Verwacht | Getoond |
|---|---|---:|---:|
| Kort A, gewichten 60/30/10 | 60 + 30 + 4 | 94 | 94 |
| Kort B, gewichten 10/30/60 | 10 + 30 + 24 | 64 | 64 |
| Lang B, gewichten 10/30/60 | 10 + 30 + 60 | 100 | 100 |

Bij de vergelijking stond Lang links en Kort rechts. Het scherm berekende rechts min links, dus 64 − 100 = −36. Het verschil in dienstverlening was −60 en woog voor 60% mee. De daling van 94 naar 64 op dezelfde korte run komt uitsluitend door de andere weging. Voor Gezonde leefomgeving is alleen de getoonde score vastgelegd.

## Controle per story

| Story | Waarneming | Nog te bewijzen |
|---|---|---|
| ME-09 | De catalogi bevatten 13 indicatoren en 8 criteria. | Controleer per definitie de aansluiting op de onderwijsafspraken. |
| ME-10 | Vlootwaarden zichtbaar. Afstand en leveringen verschillen per route. | Vergelijk alle waarden met bronmetingen, ook na verplaatsing van school en woningen. |
| ME-11 | De preview gaf 50 bij bezetting 3 en grenzen 5 en 1. De editor wees `km_total.__class__` af. | Herhaal grensgevallen op de actuele release. |
| ME-12 | Drie handberekeningen kloppen. Twee rollen beoordeelden dezelfde run afzonderlijk. | Herhaal met ontbrekende waarden en een fout in één rol. |
| ME-13 | Zeven rollen zichtbaar. Toevoegen, verwijderen, negatieve gewichten en verplichte motivatie gecontroleerd. | Bevestig alle zeven rollen afzonderlijk. |
| ME-14 | Formule aangepast, getest en gebruikt. | Vergelijk preview en eindscore bij exact dezelfde invoer voor elk functietype. |
| ME-15 | Eerdere beoordelingen waren na heropenen beschikbaar. Herbeoordeling behield de score 94. | Controleer volledige opgeslagen gegevens vóór en na, eigenaarschap en vroegtijdige stop. |
| ME-16 | De drie vergelijkingen werkten. Gewichtsverschillen en verschillende perspectieven kregen context. | Controleer ontbrekende en vertraagde resultaten op de release. |
| ME-17 | Definitie gedownload, geïmporteerd, bekeken en bevestigd. Beoordelingsdownload geslaagd. | Vergelijk alle velden van de live export met de opgeslagen beoordeling. |

## Regressie en bewijskracht

- Lokale backendkopie ME-17 via unittest discovery, 251 resultaten. 227 geslaagd, 22 overgeslagen en 2 laadfouten door ontbrekende Mesa in test_simulation_reporting en test_simulation_score_config_integration. De 103 gerichte tests slaagden en mogen niet bij dit totaal worden opgeteld.
- Lokale Vue-controles op ME-16 en ME-17. Overzicht, vergelijking, foutweergave, behoud van eerdere beoordelingen, annuleren en toepassen van import, bestandsgrootte en historische export slaagden. 19 Vue-componenten compileerden. De volledige Vitest-suite en lokale productiebuild bleven geblokkeerd door ontbrekende Vitest en de Linux-versie van Rollup.
- [GitHub Actions 53052011346](https://github.com/IDE-DEEL/DigitalTwinCity/actions/runs/53052011346) bouwde beide Docker-images en voltooide de deployment voor ME-17. De workflow had geen aparte volledige testjob. Lokale Docker-start is niet uitgevoerd.
- Legacy score 92,5 zichtbaar op Kort 1. Twee CSV-downloads gestart en ontvangen. Inhoud en exacte legacyberekening nog te vergelijken met een referentie. De fysieke auto's zijn niet aangestuurd.

## Vrijgave

Registreer per open controle de commit, testomgeving, verwachte en werkelijke uitkomst, bewijslink en verantwoordelijke. Voeg de volledige testlogs, een fysieke proef, feedback van een onderwijsdemonstratie en de peerreview toe voordat #1129 wordt afgesloten. Dit rapport vervangt de afzonderlijke acceptatiecriteria van ME-09 t/m ME-17 niet.
