import { apiUrl } from '../../config/api.js';

async function request(path, options = {}) {
    const response = await fetch(apiUrl('/api/v1/simulation-runs' + path), {
        credentials: 'include',
        cache: 'no-store',
        ...options,
    });
    let payload;
    try {
        payload = await response.json();
    } catch {
        throw new Error('Invalid response from the simulation history API.');
    }
    if (!response.ok) {
        const detail = payload?.detail;
        throw new Error(typeof detail?.message === 'string' ? detail.message
            : typeof detail === 'string' ? detail : 'Request failed (' + response.status + ').');
    }
    return payload;
}

export async function fetchSavedRuns() {
    const response = await request('');
    if (response?.schemaVersion !== 1 || !Array.isArray(response.runs)) {
        throw new Error('Invalid simulation history response.');
    }
    return response.runs;
}

export async function fetchSavedRun(id) {
    const response = await request('/' + encodeURIComponent(id));
    if (response?.schemaVersion !== 1 || response.runId !== id
        || response.indicatorSet?.runId !== id || !Array.isArray(response.assessments)) {
        throw new Error('Invalid saved simulation response.');
    }
    return response;
}

export async function reassessSavedRun(id, definition) {
    const response = await request('/' + encodeURIComponent(id) + '/assessments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(definition),
    });
    if (response?.schemaVersion !== 1 || response.runId !== id
        || typeof response.assessmentId !== 'string'
        || response.result?.runId !== id || !Number.isFinite(response.result?.total)
        || response.result.total < 0 || response.result.total > 100
        || !response.definition || !Array.isArray(response.result.criteria)) {
        throw new Error('Invalid assessment response.');
    }
    return response;
}
