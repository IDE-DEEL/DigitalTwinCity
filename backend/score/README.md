# ScoreCalculator

## Doel

De ScoreCalculator berekent een gewogen totaalscore voor autonome voertuigen binnen het Digital Twin City-project. De score bestaat uit zes categorieën:

- Environment
- Economic
- Social
- Energy
- Safety
- Maintenance

Iedere categorie wordt beoordeeld op een schaal van 0 tot 100. De totaalscore wordt berekend op basis van het relatieve gewicht van iedere categorie.

## Bestandsstructuur

| Bestand | Verantwoordelijkheid |
|---|---|
| `scoreCalculator.py` | Berekenen van de afzonderlijke scores en de gewogen totaalscore. |
| `models.py` | Definiëren van de datamodellen TripData en Weights. |
| `constants.py` | Beheren van vaste rekenfactoren, grenswaarden en strafpunten. |
| `config.py` | Beheren van standaardinvoer en categoriegewichten. |

## Doorgevoerde verbeteringen

Tijdens ME-03 is de scorecalculator gerefactord om de onderhoudbaarheid, testbaarheid en uitbreidbaarheid te verbeteren.

De ongebruikte MQTT-functionaliteit is verwijderd, waardoor de scorecalculator zich uitsluitend bezighoudt met scoreberekeningen. De datamodellen en vaste rekenparameters zijn ondergebracht in afzonderlijke bestanden.

Daarnaast zijn dubbele berekeningen voor routestraffen samengevoegd tot één herbruikbare functie.

Binnen de digitale simulatie zijn twee functionele problemen opgelost:

- De CO₂-uitstoot wordt doorgegeven in gram per kilometer in plaats van de totale uitstoot.
- Onnodige stilstandtijd wordt afzonderlijk geregistreerd en niet langer gebaseerd op de bezorgtijd.

## Testen

Er zijn 38 unit tests toegevoegd voor de scorecalculator en twee regressietests voor de verwerking van simulatiegegevens.

De volledige backendtestsuite is succesvol uitgevoerd:

- 103 geslaagde tests.
- 54 geslaagde subtests.
- 0 gefaalde tests.
- Uitvoeringstijd: 2,49 seconden.

De exacte testcoverage is niet gemeten.

## Toekomstige uitbreidingen

De aangepaste structuur vormt de basis voor ME-04, waarin wordt onderzocht hoe gebruikers zelf de scoreconfiguratie kunnen aanpassen.

Hierbij wordt gekeken naar configureerbare gewichten, strafpunten, rekenfactoren en grenswaarden, inclusief de validatie van gebruikersinvoer.

Dynamische PID-statistieken en het verwerken van actuele voertuiggegevens vanuit de fysieke Digital Twin vallen buiten de scope van ME-03.