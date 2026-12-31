import { isScore, sameCriterion, sameDefinition } from './assessmentComparison.js';

const isText = value => typeof value === 'string' && value.trim().length > 0;
const isRecord = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const isWeight = value => Number.isFinite(value) && value >= 0;
const close = (a, b) => Math.abs(a - b) <= 1e-8;

// Check snapshot integrity, not the formula output. The backend remains the
// sole source of scores, and absent measurements must never become zero.
export function validAssessment(selection) {
    const run = selection?.run;
    const a = selection?.assessment;
    const definition = a?.definition;
    const result = a?.result;
    const indicatorSet = run?.indicatorSet;
    if (run?.schemaVersion !== 1 || a?.schemaVersion !== 1 || result?.schemaVersion !== 1
        || definition?.schemaVersion !== 1 || indicatorSet?.schemaVersion !== 1
        || !isText(run.runId) || !isText(a.assessmentId)
        || a.runId !== run.runId || result.runId !== run.runId || indicatorSet.runId !== run.runId
        || !Number.isInteger(definition.catalogueVersion) || definition.catalogueVersion < 1
        || definition.catalogueVersion !== indicatorSet.catalogueVersion
        || !isText(definition.stakeholder) || definition.aggregation !== 'weighted_sum'
        || !Array.isArray(definition.criteria) || !definition.criteria.length
        || !Array.isArray(result.criteria) || definition.criteria.length !== result.criteria.length
        || !Array.isArray(result.role?.criteria)
        || !isRecord(indicatorSet.fleet) || !isScore(result.total)) return false;
    const criteria = definition.criteria;
    if (!criteria.every(item => isRecord(item) && isText(item.criterion) && isText(item.value)
        && isText(item.formula) && isText(item.why) && isWeight(item.weight))
        || !result.role.criteria.every(isRecord) || !result.criteria.every(isRecord)
        || !sameDefinition(definition, result.role)) return false;
    const weight = criteria.reduce((sum, item) => sum + item.weight, 0);
    if (!Number.isFinite(weight) || weight <= 0) return false;
    const ids = new Set();
    for (const item of result.criteria) {
        const original = criteria.find(criterion => criterion.criterion === item.criterion);
        if (!sameCriterion(original, item) || ids.has(item.criterion)
            || !isScore(item.score) || !isScore(item.contribution)
            || !isWeight(item.normalizedWeight) || item.normalizedWeight > 1
            || !close(item.normalizedWeight, original.weight / weight)
            || !close(item.contribution, item.normalizedWeight * item.score)
            || !isRecord(item.indicatorValues)) return false;
        ids.add(item.criterion);
        for (const [id, value] of Object.entries(item.indicatorValues)) {
            if (!Number.isFinite(value) || !Object.hasOwn(indicatorSet.fleet, id)
                || value !== indicatorSet.fleet[id]) return false;
        }
    }
    return close(result.total, result.criteria.reduce((sum, item) => sum + item.contribution, 0));
}
