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
