// A small contract fixture; the backend tests cover the actual role cards.
const criteria = [
    { id: 'road_safety', label: 'Road safety', value: 'safety', description: 'Safe roads.' },
    { id: 'liveability', label: 'Liveability', value: 'health', description: 'Pleasant surroundings.' },
    { id: 'energy_grid', label: 'Energy & grid', value: 'sustainability', description: 'Efficient battery use.' },
];
const starters = {
    road_safety: { criterion: 'road_safety', value: 'safety', weight: 10, formula: 'scale(lane_departures, 5, 0)', why: 'Example safety reason' },
    liveability: { criterion: 'liveability', value: 'health', weight: 10, formula: 'scale(km_residential, 20, 0)', why: 'Example liveability reason' },
    energy_grid: { criterion: 'energy_grid', value: 'sustainability', weight: 10, formula: 'scale(soc_used_pct, 20, 0)', why: 'Example energy reason' },
};
const roles = [
    ['mobility', 'Mobiliteit', 'Mobility'],
    ['healthy_environment', 'Gezonde leefomgeving', 'Healthy environment'],
    ['public_space_green', 'Openbare ruimte & groen', 'Public space & greenery'],
    ['energy', 'Energie', 'Energy'],
    ['logistics_company', 'Logistiek bedrijf', 'Logistics company'],
    ['residents', 'Bewoners', 'Residents'],
    ['school_board', 'Schoolbestuur', 'School board'],
];

export function makeCatalogue() {
    return {
        schemaVersion: 1,
        catalogueVersion: 1,
        criteria: criteria.map(item => ({ ...item })),
        indicators: [],
        criterionDefaults: Object.fromEntries(Object.entries(starters).map(([id, definition]) => [
            id, { definition: { ...definition }, exampleWhy: { nl: definition.why, en: definition.why } },
        ])),
        roles: roles.map(([id, nl, en]) => ({
            id, labels: { nl, en }, descriptions: { nl: 'Rolbeschrijving', en: 'Role description' },
            interests: { nl: 'Belangen van de rol', en: 'Role interests' },
            definition: {
                schemaVersion: 1, catalogueVersion: 1, stakeholder: nl, description: 'Rolbeschrijving',
                author: '', cohort: '', aggregation: 'weighted_sum',
                criteria: [
                    { ...starters.road_safety, weight: 60, ...(id === 'school_board' ? { formula: 'scale(lane_departures_school_zone, 3, 0)' } : {}) },
                    { ...starters.liveability, weight: 40 },
                ],
            },
            examples: {
                road_safety: { nl: 'Voorbeeld veiligheid', en: 'Safety example' },
                liveability: { nl: 'Voorbeeld leefbaarheid', en: 'Liveability example' },
            },
        })),
    };
}
