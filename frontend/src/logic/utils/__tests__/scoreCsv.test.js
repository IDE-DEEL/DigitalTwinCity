import { describe, expect, it } from 'vitest';
import { buildTripScoreCsv } from '../scoreCsv.js';

const label = key => key.slice('tripStats.'.length);
const scores = { environment: 99.3, economic: 80, social: 100, energy: 90, safety: 70, maintenance: 80, total: 85.25 };
const config = {
    weights: { environment: 0, economic: 10, social: 1, energy: 15, safety: 20, maintenance: 2 },
    advanced: { co2EmissionDivisor: 3, profitWeight: 0.6, budgetWeight: 0.4,
        wrongWayPenalty: 70, idleTimeReferenceSec: 120, maxIdleTimePenalty: 20,
        speedWearFactor: 0.123456789, speedWeight: 0.5, pidWearWeight: 0.5 },
    fixed: { rushPenalty: 0, routeReferenceKm: 50 },
};

describe('trip score CSV', () => {
    it('preserves the original score export when no configuration is available', () => {
        expect(buildTripScoreCsv(scores, label)).toBe([
            'category,score', 'surroundings,99.3', 'economy,80.0', 'social,100.0',
            'energy,90.0', 'safety,70.0', 'maintenance,80.0', 'total,85.3',
        ].join('\n'));
    });

    it('appends all provided configuration values without rounding or dropping zeros', () => {
        const csv = buildTripScoreCsv(scores, label, config);
        expect(csv.startsWith(buildTripScoreCsv(scores, label) + '\n')).toBe(true);
        expect(csv.split('\n')).toHaveLength(8 + 6 + 9 + 2);
        expect(csv).toContain('score_weight_environment,0');
        expect(csv).toContain('score_weight_safety,20');
        expect(csv).toContain('score_advanced_wrongWayPenalty,70');
        expect(csv).toContain('score_advanced_speedWearFactor,0.123456789');
        expect(csv).toContain('score_fixed_rushPenalty,0');
    });

    it('does not make up values for missing or invalid settings', () => {
        expect(buildTripScoreCsv(scores, label, { weights: { safety: null }, advanced: {} }))
            .toBe(buildTripScoreCsv(scores, label));
    });

    it('escapes translated labels containing commas and quotes', () => {
        const csv = buildTripScoreCsv(scores, key => key === 'tripStats.category' ? 'Category, "name"' : label(key));
        expect(csv.startsWith('"Category, ""name""",score\n')).toBe(true);
    });
});
