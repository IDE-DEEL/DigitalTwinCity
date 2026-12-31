export const catalogue = {
    catalogueVersion: 1,
    criteria: [
        { id: 'road_safety', label: 'Road safety', value: 'safety' },
        { id: 'traffic_congestion', label: 'Traffic & congestion', value: 'accessibility' },
    ],
    indicators: [{ id: 'km_total', label: 'Distance travelled', unit: 'km' }],
};

// Same contract as SavedSimulationRun and SavedStakeholderAssessment.to_dict().
export function selection({
    runId = 'run-1', assessmentId = 'a-1', role = 'Mobility', km = 5,
    status = 'completed', formula = 'scale(km_total, 20, 0)', weight = 3,
    second = true, why = 'Distance matters to this stakeholder.', version = 1,
} = {}) {
    const criteria = [
        { criterion: 'road_safety', value: 'safety', formula, weight, why },
    ];
    if (second) criteria.push({
        criterion: 'traffic_congestion', value: 'accessibility', formula: '60',
        weight: 1, why: 'Explain traffic priorities.',
    });
    const definition = {
        schemaVersion: 1, catalogueVersion: version, stakeholder: role, description: 'Role interests',
        author: '', cohort: '', aggregation: 'weighted_sum', criteria,
    };
    const totalWeight = criteria.reduce((sum, item) => sum + item.weight, 0);
    const scores = criteria.map((item, index) => {
        const score = index ? 60 : Math.max(0, Math.min(100, (20 - km) / 20 * 100));
        const normalizedWeight = item.weight / totalWeight;
        return { ...item, normalizedWeight, score, contribution: score * normalizedWeight,
            indicatorValues: index ? {} : { km_total: km } };
    });
    const date = '2026-12-30T12:00:00+00:00';
    const assessment = {
        schemaVersion: 1, assessmentId, runId, createdAt: date, definition,
        result: {
            schemaVersion: 1, runId, role: structuredClone(definition),
            total: scores.reduce((sum, item) => sum + item.contribution, 0), criteria: scores,
        },
    };
    const run = {
        schemaVersion: 1, runId, scenario: 'Scenario ' + runId,
        startedAt: date, endedAt: date, status, demoMode: false,
        indicatorSet: { schemaVersion: 1, catalogueVersion: version, runId, source: 'simulation', fleet: { km_total: km } },
        assessments: [assessment],
    };
    return { run, assessment };
}
