import { describe, it, expect } from 'vitest';
import { DEFAULT_SCORE_ADVANCED, isValidScoreAdvanced } from '../scoreConfig.js';
describe('advanced score settings', () => {
    it('accepts defaults', () => expect(isValidScoreAdvanced(DEFAULT_SCORE_ADVANCED)).toBe(true));
    it('rejects invalid factors and weights', () => {
        for (const patch of [{co2EmissionDivisor:0},{idleTimeReferenceSec:0},{wrongWayPenalty:101},{speedWearFactor:-1},{profitWeight:0.9},{speedWeight:NaN},{extra:1}]) {
            expect(isValidScoreAdvanced({...DEFAULT_SCORE_ADVANCED,...patch})).toBe(false);
        }
    });
});
