import { afterEach, describe, expect, it, vi } from 'vitest';
import { validateDefinitionFile } from '../definitionImportApi.js';
import { MAX_DEFINITION_BYTES } from '../definitionExchange.js';
import { makeCatalogue } from './fixtures/catalogue.js';

afterEach(() => vi.unstubAllGlobals());

describe('definition import API', () => {
    it('sends the original bytes with credentials and returns the canonical validated snapshot', async () => {
        const definition = makeCatalogue().roles[0].definition;
        const file = new Blob([JSON.stringify(definition)]);
        const signal = new AbortController().signal;
        const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ valid: true, definition }) });
        vi.stubGlobal('fetch', fetch);
        expect(await validateDefinitionFile(file, signal)).toEqual(definition);
        expect(fetch).toHaveBeenCalledWith(expect.stringContaining('/api/v1/stakeholders/imports/validate'), {
            method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' },
            body: file, signal,
        });
    });

    it('rejects oversized files before issuing requests', async () => {
        const fetch = vi.fn();
        vi.stubGlobal('fetch', fetch);
        await expect(validateDefinitionFile(new Blob(['x'.repeat(MAX_DEFINITION_BYTES + 1)])))
            .rejects.toMatchObject({ code: 'file_too_large' });
        expect(fetch).not.toHaveBeenCalled();
    });

    it('rejects errors, invalid response JSON and unconfirmed responses', async () => {
        const fetch = vi.fn()
            .mockResolvedValueOnce({ ok: false, status: 422, json: async () => ({
                detail: { code: 'invalid_formula', message: 'Unknown fleet indicator' },
            }) })
            .mockResolvedValueOnce({ ok: true, json: async () => ({ valid: false }) })
            .mockResolvedValueOnce({ ok: true, json: async () => ({ valid: true, definition: {} }) })
            .mockResolvedValueOnce({ ok: false, json: async () => { throw new Error('not JSON'); } });
        vi.stubGlobal('fetch', fetch);
        const file = new Blob(['{}']);
        await expect(validateDefinitionFile(file)).rejects.toMatchObject({ code: 'invalid_formula', message: 'Unknown fleet indicator' });
        await expect(validateDefinitionFile(file)).rejects.toThrow('did not confirm');
        await expect(validateDefinitionFile(file)).rejects.toThrow('Invalid or unsupported');
        await expect(validateDefinitionFile(file)).rejects.toThrow('Invalid response');
    });
});
