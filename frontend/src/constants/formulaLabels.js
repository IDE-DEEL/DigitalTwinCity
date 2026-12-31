const labels = {
    nl: {
        title: 'Criteriumformule',
        reset: 'Herstel standaardformule',
        catalogue: 'Indicatorcatalogus',
        search: 'Zoek een indicator',
        noIndicators: 'Geen indicatoren gevonden.',
        insert: 'Invoegen',
        source: 'Databron',
        suggestions: 'Formulesuggesties',
        completionHelp: 'Typ een indicator of functie. Kies met de pijltjestoetsen en Enter, of klik op een suggestie. Ctrl+Spatie toont suggesties.',
        syntax: 'Operatoren en functies',
        operators: 'Gebruik getallen, indicatornamen, haakjes en + (optellen), - (aftrekken), * (vermenigvuldigen), / (delen).',
        scale: 'Schaalt de slechtste waarde naar 0 en de beste naar 100. De grenzen moeten verschillen.',
        lowerBetter: 'minder afstand is beter: 20 km geeft 0, 0 km geeft 100.',
        higherBetter: 'meer afstand is beter: 0 km geeft 0, 20 km geeft 100.',
        clamp: 'Begrenst een waarde tussen een minimum en maximum.',
        minMax: 'Geeft de kleinste of grootste van de opgegeven waarden.',
        boundsHelp: 'Kies zelf passende grenswaarden en leg uit waarom die gelden voor jouw rol. De uiteindelijke score wordt begrensd op 0–100.',
    },
    en: {
        title: 'Criterion formula',
        reset: 'Restore default formula',
        catalogue: 'Indicator catalogue',
        search: 'Search for an indicator',
        noIndicators: 'No matching indicators.',
        insert: 'Insert',
        source: 'Data source',
        suggestions: 'Formula suggestions',
        completionHelp: 'Type an indicator or function. Use the arrow keys and Enter, or click a suggestion. Ctrl+Space shows suggestions.',
        syntax: 'Operators and functions',
        operators: 'Use numbers, indicator names, parentheses and + (addition), - (subtraction), * (multiplication), / (division).',
        scale: 'Maps the worst value to 0 and the best to 100. The bounds must differ.',
        lowerBetter: 'less distance is better: 20 km scores 0, 0 km scores 100.',
        higherBetter: 'more distance is better: 0 km scores 0, 20 km scores 100.',
        clamp: 'Limits a value to a minimum and maximum.',
        minMax: 'Returns the smallest or largest supplied value.',
        boundsHelp: 'Choose appropriate bounds and explain why they matter to your role. The final score is limited to 0–100.',
    },
};

export function formulaLabels(language) {
    return labels[language] ?? labels.en;
}
