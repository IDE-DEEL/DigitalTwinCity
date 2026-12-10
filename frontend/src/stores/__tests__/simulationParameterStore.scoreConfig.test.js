import { beforeEach, describe, expect, it } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { useSimulationParameterStore } from '../simulationParameterStore';
import { DEFAULT_SCORE_WEIGHTS } from '../../constants/scoreConfig.js';

beforeEach(() => setActivePinia(createPinia()));

describe('simulation score settings', () => {
    it('initializes with default weights', () => {
        expect(useSimulationParameterStore().scoreWeights).toEqual(DEFAULT_SCORE_WEIGHTS);
    });
    it('saves an independent copy of valid weights', () => {
        const store = useSimulationParameterStore();
        const weights = { ...DEFAULT_SCORE_WEIGHTS, energy: 20 };
        expect(store.setScoreWeights(weights)).toBe(true);
        weights.energy = 1;
        expect(store.scoreWeights.energy).toBe(20);
        expect(DEFAULT_SCORE_WEIGHTS.energy).toBe(15);
    });
    it('rejects invalid weights without changing saved settings', () => {
        const store = useSimulationParameterStore();
        store.setScoreWeights({ ...DEFAULT_SCORE_WEIGHTS, energy: 20 });
        expect(store.setScoreWeights({ ...DEFAULT_SCORE_WEIGHTS, energy: -1 })).toBe(false);
        expect(store.scoreWeights.energy).toBe(20);
    });
    it('keeps separate Pinia instances independent', () => {
        const first = useSimulationParameterStore();
        first.setScoreWeights({ ...DEFAULT_SCORE_WEIGHTS, energy: 20 });
        const second = useSimulationParameterStore(createPinia());
        expect(second.scoreWeights).toEqual(DEFAULT_SCORE_WEIGHTS);
        expect(first.scoreWeights.energy).toBe(20);
    });
});


it('includes an independent snapshot of saved weights in the start payload', () => {
    const store = useSimulationParameterStore();
    const weights = { ...DEFAULT_SCORE_WEIGHTS, energy: 20 };
    expect(store.setScoreWeights(weights)).toBe(true);
    const payload = store.simulationStartPayload;
    expect(payload.scoreConfig.weights).toEqual(weights);
    expect(payload.scoreConfig.weights).not.toBe(store.scoreWeights);
    store.setScoreWeights({ ...DEFAULT_SCORE_WEIGHTS });
    expect(payload.scoreConfig.weights.energy).toBe(20);
    expect(store.simulationStartPayload.scoreConfig.weights).toEqual(DEFAULT_SCORE_WEIGHTS);
});
