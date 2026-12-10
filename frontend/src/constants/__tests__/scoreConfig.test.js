import { describe, expect, it } from 'vitest';
import { DEFAULT_SCORE_WEIGHTS, SCORE_CATEGORIES, isValidScoreWeights } from '../scoreConfig.js';

describe('score configuration', () => {
    it('provides the six backend defaults', () => {
        expect(DEFAULT_SCORE_WEIGHTS).toEqual({ environment: 2, economic: 10, social: 1, energy: 15, safety: 3, maintenance: 2 });
        expect(SCORE_CATEGORIES).toHaveLength(6);
        expect(Object.isFrozen(DEFAULT_SCORE_WEIGHTS)).toBe(true);
    });
    it('accepts defaults and boundary values', () => {
        expect(isValidScoreWeights(DEFAULT_SCORE_WEIGHTS)).toBe(true);
        expect(isValidScoreWeights({ ...DEFAULT_SCORE_WEIGHTS, environment: 0, energy: 20 })).toBe(true);
    });
    it.each([-1, 21, NaN, Infinity, '2', null, true])('rejects invalid weight %s', value => {
        expect(isValidScoreWeights({ ...DEFAULT_SCORE_WEIGHTS, energy: value })).toBe(false);
    });
    it('rejects all zero weights', () => {
        expect(isValidScoreWeights(Object.fromEntries(SCORE_CATEGORIES.map(key => [key, 0])))).toBe(false);
    });
    it('rejects missing and unknown categories', () => {
        const { energy, ...missing } = DEFAULT_SCORE_WEIGHTS;
        expect(isValidScoreWeights(missing)).toBe(false);
        expect(isValidScoreWeights({ ...DEFAULT_SCORE_WEIGHTS, unknown: 1 })).toBe(false);
        expect(isValidScoreWeights(null)).toBe(false);
    });
});
