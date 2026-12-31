// Compare persisted definitions, never the editable stakeholder store.
const metadataFields = ['schemaVersion', 'catalogueVersion', 'stakeholder', 'description',
    'author', 'cohort', 'aggregation'];
const criterionFields = ['criterion', 'value', 'formula', 'weight', 'why'];

export function sameCriterion(a, b) {
    return Boolean(a && b && criterionFields.every(field => a[field] === b[field]));
}

export function sameMetadata(a, b) {
    return Boolean(a && b && metadataFields.every(field => a[field] === b[field]));
}

export function sameDefinition(a, b) {
    return sameMetadata(a, b) && Array.isArray(a.criteria) && Array.isArray(b.criteria)
        && a.criteria.length === b.criteria.length
        && new Set(a.criteria.map(item => item.criterion)).size === a.criteria.length
        && new Set(b.criteria.map(item => item.criterion)).size === b.criteria.length
        && a.criteria.every(item => sameCriterion(item, b.criteria.find(other => other.criterion === item.criterion)));
}

export const isScore = value => Number.isFinite(value) && value >= 0 && value <= 100;
const delta = (a, b) => isScore(a) && isScore(b) ? b - a : null;
const changes = [
    ['formula', 'formulaChange'], ['weight', 'weightChange'], ['normalizedWeight', 'relativeChange'],
    ['value', 'valueChange'], ['why', 'whyChange'],
];

export function compareAssessments(left, right) {
    if (!left || !right || left.assessment.assessmentId === right.assessment.assessmentId) return null;
    const a = left.assessment;
    const b = right.assessment;
    const sameRun = left.run.runId === right.run.runId;
    const sameRole = a.definition.stakeholder === b.definition.stakeholder;
    const equalDefinition = sameDefinition(a.definition, b.definition);
    const kind = sameRun
        ? !sameRole ? 'sameRunDifferentRole' : equalDefinition ? 'sameRunSameDefinition' : 'sameRunDifferentDefinition'
        : equalDefinition ? 'differentRunsSameDefinition' : 'differentRunsDifferentDefinition';
    const aCriteria = new Map(a.result.criteria.map(item => [item.criterion, item]));
    const bCriteria = new Map(b.result.criteria.map(item => [item.criterion, item]));
    const ids = [...new Set([...aCriteria.keys(), ...bCriteria.keys()])];
    const compatibleCatalogue = a.definition.catalogueVersion === b.definition.catalogueVersion
        && a.definition.schemaVersion === b.definition.schemaVersion
        && left.run.indicatorSet?.schemaVersion === right.run.indicatorSet?.schemaVersion;
    return {
        kind,
        equalDefinition,
        metadataChanged: !sameMetadata(a.definition, b.definition),
        incomplete: left.run.status !== 'completed' || right.run.status !== 'completed',
        totalDelta: equalDefinition && compatibleCatalogue ? delta(a.result.total, b.result.total) : null,
        criteria: ids.map(id => {
            const first = aCriteria.get(id);
            const second = bCriteria.get(id);
            const comparable = compatibleCatalogue && first && second
                && first.formula === second.formula && first.value === second.value;
            return {
                id,
                left: first ?? null,
                right: second ?? null,
                delta: comparable ? delta(first.score, second.score) : null,
                changes: !first ? ['onlyB'] : !second ? ['onlyA']
                    : changes.filter(([field]) => first[field] !== second[field]).map(([, label]) => label),
            };
        }),
    };
}
