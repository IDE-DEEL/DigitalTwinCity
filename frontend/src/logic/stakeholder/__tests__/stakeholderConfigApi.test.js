import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchStakeholderCatalogue, validateStakeholderConfiguration, validateCriterionFormula, previewCriterionFormula } from '../stakeholderConfigApi.js';
import { makeCatalogue } from './fixtures/catalogue.js';

afterEach(() => vi.unstubAllGlobals());

describe('stakeholder configuration API', () => {
    it('loads the backend-owned catalogue', async () => {
        const catalogue = makeCatalogue();
        const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => catalogue });
        vi.stubGlobal('fetch', fetch);
        expect(await fetchStakeholderCatalogue()).toEqual(catalogue);
        expect(fetch).toHaveBeenCalledWith(expect.stringMatching(/\/api\/v1\/stakeholders\/catalogue$/), {
            credentials: 'include',
        });
    });

    it('sends the versioned definition without changing it', async () => {
        const definition = makeCatalogue().roles[0].definition;
        const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ valid: true, definition }) });
        vi.stubGlobal('fetch', fetch);
        expect(await validateStakeholderConfiguration(definition)).toEqual(definition);
        expect(fetch).toHaveBeenCalledWith(expect.stringMatching(/\/api\/v1\/stakeholders\/validate$/), {
            credentials: 'include', method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(definition),
        });
    });

    it('surfaces the backend validation message and rejects an invalid acknowledgement', async () => {
        const definition = makeCatalogue().roles[0].definition;
        const fetch = vi.fn()
            .mockResolvedValueOnce({ ok: false, status: 422, json: async () => ({ detail: { message: 'Weight is invalid.' } }) })
            .mockResolvedValueOnce({ ok: true, json: async () => ({ valid: false }) });
        vi.stubGlobal('fetch', fetch);
        await expect(validateStakeholderConfiguration(definition)).rejects.toThrow('Weight is invalid.');
        await expect(validateStakeholderConfiguration(definition)).rejects.toThrow('did not confirm');
    });
});


describe('formula API', () => {
    it('validates a formula and posts only the explicit test values', async () => {
        const formula = 'scale(km_total, 20, 0)';
        const response = { source: 'test', score: 75, indicatorValues: { km_total: 5 } };
        const fetch = vi.fn()
            .mockResolvedValueOnce({ ok: true, json: async () => ({ valid: true, indicators: ['km_total'] }) })
            .mockResolvedValueOnce({ ok: true, json: async () => response });
        vi.stubGlobal('fetch', fetch);
        expect(await validateCriterionFormula(formula)).toEqual(['km_total']);
        expect(await previewCriterionFormula(formula, { km_total: 5 })).toEqual(response);
        expect(fetch.mock.calls[0][0]).toMatch(/\/formulas\/validate$/);
        expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ formula });
        expect(fetch.mock.calls[1][0]).toMatch(/\/formulas\/preview$/);
        expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({ formula, indicatorValues: { km_total: 5 } });
    });

    it('rejects invalid preview acknowledgements and preserves backend error context', async () => {
        const fetch = vi.fn()
            .mockResolvedValueOnce({ ok: true, json: async () => ({ source: 'simulation', score: 100, indicatorValues: {} }) })
            .mockResolvedValueOnce({ ok: true, json: async () => ({ source: 'test', score: 101, indicatorValues: {} }) })
            .mockResolvedValueOnce({ ok: false, status: 422, json: async () => ({
                detail: { code: 'invalid_formula', criterion: 'road_safety', message: 'Unknown indicator.' },
            }) });
        vi.stubGlobal('fetch', fetch);
        await expect(previewCriterionFormula('100', {})).rejects.toThrow('Invalid formula preview');
        await expect(previewCriterionFormula('100', {})).rejects.toThrow('Invalid formula preview');
        await expect(validateStakeholderConfiguration({})).rejects.toMatchObject({
            code: 'invalid_formula', criterion: 'road_safety', message: 'Unknown indicator.',
        });
    });
});
