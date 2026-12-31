const labels = {
    nl: {
        title: 'Criteriumformule',
        reset: 'Herstel standaardformule',
        catalogue: 'Indicatorcatalogus',
        search: 'Zoek een indicator',
        noIndicators: 'Geen indicatoren gevonden.',
        insert: 'Invoegen',
        source: 'Databron',
    },
    en: {
        title: 'Criterion formula',
        reset: 'Restore default formula',
        catalogue: 'Indicator catalogue',
        search: 'Search for an indicator',
        noIndicators: 'No matching indicators.',
        insert: 'Insert',
        source: 'Data source',
    },
};

export function formulaLabels(language) {
    return labels[language] ?? labels.en;
}
