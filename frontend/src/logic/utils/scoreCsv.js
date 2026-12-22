// Keep the existing two-column concerns export and append stable configuration keys.
const SCORE_ROWS = [
    ['environment', 'tripStats.surroundings'],
    ['economic', 'tripStats.economy'],
    ['social', 'tripStats.social'],
    ['energy', 'tripStats.energy'],
    ['safety', 'tripStats.safety'],
    ['maintenance', 'tripStats.maintenance'],
    ['total', 'tripStats.total'],
];

const CONFIG_GROUPS = [
    ['weights', 'score_weight'],
    ['advanced', 'score_advanced'],
    ['fixed', 'score_fixed'],
];

function csvCell(value) {
    const text = String(value);
    return /[",\r\n]/.test(text) ? '"' + text.replaceAll('"', '""') + '"' : text;
}

export function buildTripScoreCsv(scores, getLabel, config = null) {
    const rows = [
        [getLabel('tripStats.category'), getLabel('tripStats.score')],
        ...SCORE_ROWS.map(([key, label]) => [
            getLabel(label), Number(scores[key] || 0).toFixed(1),
        ]),
    ];

    for (const [group, prefix] of CONFIG_GROUPS) {
        for (const [key, value] of Object.entries(config?.[group] ?? {})) {
            if (Number.isFinite(value)) {
                rows.push([`${prefix}_${key}`, value]);
            }
        }
    }

    return rows.map(row => row.map(csvCell).join(',')).join('\n');
}
