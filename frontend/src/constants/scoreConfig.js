// Keep these defaults aligned with backend/score/config.py.
export const DEFAULT_SCORE_WEIGHTS = Object.freeze({
    environment: 2, economic: 10, social: 1,
    energy: 15, safety: 3, maintenance: 2,
});
export const SCORE_CATEGORIES = Object.freeze(Object.keys(DEFAULT_SCORE_WEIGHTS));
export function isValidScoreWeights(weights) {
    return !!weights && typeof weights === 'object'
        && Object.keys(weights).length === SCORE_CATEGORIES.length
        && SCORE_CATEGORIES.every(key => Object.hasOwn(weights, key)
            && Number.isFinite(weights[key]) && weights[key] >= 0 && weights[key] <= 20)
        && SCORE_CATEGORIES.some(key => weights[key] > 0);
}


export const DEFAULT_SCORE_ADVANCED = Object.freeze({
    co2EmissionDivisor: 3, profitWeight: 0.6, budgetWeight: 0.4,
    wrongWayPenalty: 30, idleTimeReferenceSec: 120, maxIdleTimePenalty: 20,
    speedWearFactor: 0.6, speedWeight: 0.5, pidWearWeight: 0.5,
});
export function isValidScoreAdvanced(value) {
    const keys = Object.keys(DEFAULT_SCORE_ADVANCED);
    if (!value || Object.keys(value).length !== keys.length ||
        !keys.every(key => Number.isFinite(value[key]) && value[key] >= 0)) return false;
    return value.co2EmissionDivisor > 0 && value.idleTimeReferenceSec > 0 &&
        value.wrongWayPenalty <= 100 && value.maxIdleTimePenalty <= 100 &&
        ['profitWeight', 'budgetWeight', 'speedWeight', 'pidWearWeight'].every(key => value[key] <= 1) &&
        Math.abs(value.profitWeight + value.budgetWeight - 1) <= 1e-9 &&
        Math.abs(value.speedWeight + value.pidWearWeight - 1) <= 1e-9;
}
