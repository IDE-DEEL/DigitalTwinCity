# DigitalTwinCity | Welke route past bij jouw stakeholder?

**Practicum voor studenten en docenten · 30 minuten**

Na afloop kun je uitleggen hoe dezelfde rit twee verschillende scores krijgt. Je levert een stakeholderdefinitie, twee beoordelingen en een korte reflectie in.

## 1. Kies een perspectief · 5 minuten

Open **Simulatie → Stakeholderrollen**. Kies voor de oefening Mobiliteit. Een tweede groep kiest een ander belang.

| Rol | Onderzoeksvraag |
|---|---|
| Mobiliteit | Hoe belangrijk is doorstroming ten opzichte van tijdige levering? |
| Gezonde leefomgeving | Hoeveel verkeer is wenselijk in een woonwijk? |
| Openbare ruimte & groen | Welke straten wil je zo veel mogelijk ontzien? |
| Energie | Hoeveel acculading kost de dienstverlening? |
| Logistiek bedrijf | Hoe wegen bezorgingen en kosten tegen elkaar op? |
| Bewoners | Hoe verdeel je de verkeershinder over woningen? |
| Schoolbestuur | Hoe beperk je passages en onveilige situaties bij een school? |

De rolkaart geeft een startpunt. Leg vóór het rekenen vast welk belang je het zwaarst laat wegen. Afstand kan bijvoorbeeld iets zeggen over verkeersdrukte. Voor een uitspraak over luchtkwaliteit moet je uitleggen hoe afstand daarmee samenhangt en welke metingen ontbreken.

## 2. Ontwerp en test · 8 minuten

Voeg ontbrekende criteria toe of verwijder overbodige criteria. Gebruik onderstaande voorbeeldinstellingen voor een controleerbare eerste beoordeling.

| Criterium | Formule | Gewicht A | Gewicht B |
|---|---|---:|---:|
| Verkeer & congestie | `scale(max_cars_same_tile, 5, 1)` | 60 | 10 |
| Verkeersveiligheid | `scale(lane_departures / max(km_total, 0.1) * 100, 5, 0)` | 30 | 30 |
| Dienstverleningsniveau | `scale(packages_delivered, 0, 25)` | 10 | 60 |

1. Open de indicatorcatalogus en bekijk bron en eenheid. Typ een naam of gebruik **Invoegen**.
2. Klik op **Valideer formule**. Test de eerste formule met 5, 3 en 1 auto. Verwacht respectievelijk 0, 50 en 100 punten. De preview verandert de meetgegevens niet.
3. De tweede formule berekent afwijkingen per 100 km. De ondergrens van 0,1 km voorkomt delen door nul en beïnvloedt heel korte ritten. Bespreek of dat voor jouw opdracht aanvaardbaar is.
4. Gebruik swing weighting. Vergelijk per criterium de waarde van een verbetering van 0 naar 100. Geef de waardevolste verbetering het meeste gewicht. De toepassing rekent de verhoudingen uit. Minimaal één gewicht moet positief zijn.
5. Vul per criterium een eigen onderbouwing in, ook voor ongewijzigde voorstellen. Beschrijf je belang, de gekozen indicator, beide grenswaarden en de reden voor het gewicht. Bevestig A en exporteer de definitie als JSON.

## 3. Beoordeel dezelfde rit opnieuw · 10 minuten

1. Kies **Rustig**, één actieve auto en **Kort 1**. Start de simulatie en wacht op het eindscherm. Noteer afstand en leveringen.
2. Open **Opgeslagen simulaties**, selecteer de run op tijdstip en ID en kies de bevestigde definitie. Klik op **Bereken en sla beoordeling op**. Een lege keuzelijst vraagt eerst om een bevestigde rol of een eerdere beoordeling.
3. Wijzig alleen de gewichten naar B, motiveer de wijziging en bevestig opnieuw. Beoordeel dezelfde run met de nieuwe configuratie. Controleer of A selecteerbaar blijft.
4. Open **Statistieken → Stakeholderresultaten → Vergelijken**. Kies links A en rechts B. Welke criteriumscores bleven gelijk? Welke bijdragen veranderden?
5. Herhaal met **Lang 1** en definitie B. Vergelijk beide runs met B. Vergelijk daarna twee rollen op dezelfde run. Een verschil tussen rollen laat zien hoe hun belangen uiteenlopen.

## 4. Bewaar en bespreek · 7 minuten

Exporteer beide beoordelingen als JSON. Deel alleen daarvoor bedoelde gegevens en controleer auteur en cohort. Importeer de eerder bewaarde definitie via **Importeer definitie (JSON)** in het rollenvenster. Kies een definitiebestand van maximaal 64 KiB. Controleer de preview. **Annuleren** behoudt je huidige configuratie. **Bevestig en pas toe** vervangt de betreffende rol. Een beoordelingsbestand dient als verslag en is geen importeerbare definitie.

**Reflectie:** welke meetwaarde verklaart het grootste verschil? Welk belang krijgt daardoor minder aandacht? Verander één grenswaarde en voorspel eerst het effect. Onderbouw daarna of de uitkomst bij de rol past.

## Docentenblad en demonstratie

Laat studenten voorspellen wat er bij 10 en 31 leveringen gebeurt. Bij congestie en veiligheid van elk 100 geeft de korte voorbeeldrit 94 met A en 64 met B. De lange voorbeeldrit geeft 100 met B. Nieuwe ritten kunnen andere meetwaarden opleveren. Beoordeel de berekening met de werkelijk gemeten waarden.

Geef per onderdeel 0 punten bij ontbreken, 1 bij gedeeltelijke uitleg en 2 bij een controleerbare uitleg. Beoordeel de koppeling tussen rol en indicator, de grenswaarden, de relatieve gewichten en de interpretatie van het verschil. Maximaal 8 punten voor de uitleg, onafhankelijk van de behaalde stakeholderscore.

**Demonstratie voor overdracht:** toon de preview, open een opgeslagen run, herweeg één rol, controleer de oude beoordeling en laat een deelnemer de definitie opnieuw importeren. Vraag welke stap onduidelijk was en hoe de deelnemer een hogere score verklaart.

| Datum en doelgroep | Taak | Waarneming of feedback | Actie en eigenaar | Hertest |
|---|---|---|---|---|
| Nog in te vullen | | | | |

Leg de demonstratie en peerreview pas als uitgevoerd vast na ontvangst van de feedback.
