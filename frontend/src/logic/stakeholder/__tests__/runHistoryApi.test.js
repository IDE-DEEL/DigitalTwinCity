import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchSavedRuns, fetchSavedRun, reassessSavedRun } from '../runHistoryApi.js';

const runId = 'c3ad961fa894489bbcf8adce3dabb975';
const definition = { schemaVersion: 1, stakeholder: 'Mobility', criteria: [] };
const result = {
    schemaVersion: 1, assessmentId: 'assessment-1', runId, definition,
    result: { runId, total: 70, criteria: [] },
};

afterEach(() => vi.unstubAllGlobals());

describe('saved simulation API', () => {
    it('uses the cookie-authenticated history endpoints and sends only the definition', async () => {
        const run = { schemaVersion: 1, runId, indicatorSet: { runId }, assessments: [] };
        const fetch = vi.fn()
            .mockResolvedValueOnce({ ok: true, json: async () => ({ schemaVersion: 1, runs: [run] }) })
            .mockResolvedValueOnce({ ok: true, json: async () => run })
            .mockResolvedValueOnce({ ok: true, json: async () => result });
        vi.stubGlobal('fetch', fetch);

        expect(await fetchSavedRuns()).toEqual([run]);
        expect(await fetchSavedRun(runId)).toEqual(run);
        expect(await reassessSavedRun(runId, definition)).toEqual(result);
        expect(fetch.mock.calls[0][0]).toMatch(/\/api\/v1\/simulation-runs$/);
        expect(fetch.mock.calls[1][0]).toContain('/simulation-runs/' + runId);
        expect(fetch.mock.calls[2][0]).toContain('/' + runId + '/assessments');
        expect(fetch.mock.calls[2][1]).toEqual({
            credentials: 'include', cache: 'no-store', method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(definition),
        });
    });

    it('rejects stale mismatched results and forwards backend errors', async () => {
        const fetch = vi.fn()
            .mockResolvedValueOnce({ ok: false, status: 401, json: async () => ({ detail: 'Sessie is verlopen' }) })
            .mockResolvedValueOnce({ ok: true, json: async () => ({ ...result, runId: 'different-run' }) })
            .mockResolvedValueOnce({ ok: false, status: 422, json: async () => ({
                detail: { message: 'Missing indicator: km_residential' },
            }) });
        vi.stubGlobal('fetch', fetch);
        await expect(fetchSavedRuns()).rejects.toThrow('Sessie is verlopen');
        await expect(reassessSavedRun(runId, definition)).rejects.toThrow('Invalid assessment response');
        await expect(reassessSavedRun(runId, definition)).rejects.toThrow('Missing indicator');
    });
});
