// Validation and normalization mirror the existing StakeholderRole contract.
export const isValidWeight = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;

export function relativeWeights(criteria) {
    if (!criteria.length || criteria.some(item => !isValidWeight(item.weight))) return {};
    const total = criteria.reduce((sum, item) => sum + item.weight, 0);
    if (!Number.isFinite(total) || total <= 0) return {};
    return Object.fromEntries(criteria.map(item => [item.criterion, item.weight / total]));
}

export function validateStakeholderDraft(draft, catalogue) {
    const global = [];
    const rows = {};
    const criteria = draft?.criteria ?? [];
    const definitions = new Map(catalogue.map(item => [item.id, item]));
    const ids = new Set();

    for (const item of criteria) {
        const errors = {};
        const definition = definitions.get(item.criterion);
        if (!definition || ids.has(item.criterion) || definition.value !== item.value) {
            global.push('invalidSelection');
        }
        ids.add(item.criterion);
        if (!isValidWeight(item.weight)) errors.weight = 'invalidWeight';
        if (typeof item.why !== 'string' || !item.why.trim()) errors.why = 'missingWhy';
        if (typeof item.formula !== 'string' || !item.formula.trim()) errors.formula = 'invalidFormula';
        if (Object.keys(errors).length) rows[item.criterion] = errors;
    }

    if (!criteria.some(item => isValidWeight(item.weight) && item.weight > 0)) {
        global.push('positiveWeight');
    }
    if (criteria.every(item => isValidWeight(item.weight))
        && !Number.isFinite(criteria.reduce((sum, item) => sum + item.weight, 0))) {
        global.push('invalidTotal');
    }
    return {
        valid: global.length === 0 && Object.keys(rows).length === 0,
        global: [...new Set(global)],
        rows,
    };
}
