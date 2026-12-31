const labels = {
    nl: {
        title: 'Criteriumformule',
        reset: 'Herstel standaardformule',
    },
    en: {
        title: 'Criterion formula',
        reset: 'Restore default formula',
    },
};

export function formulaLabels(language) {
    return labels[language] ?? labels.en;
}
