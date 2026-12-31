import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchStakeholderCatalogue, validateStakeholderConfiguration } from '../stakeholderConfigApi.js';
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
