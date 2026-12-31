import { apiUrl } from '../../config/api.js';

async function request(path, options = {}) {
    const response = await fetch(apiUrl('/api/v1/stakeholders' + path), {
        credentials: 'include',
        ...options,
    });
    let payload;
    try {
        payload = await response.json();
    } catch {
        throw new Error('Invalid response from the stakeholder API.');
    }
    if (!response.ok) {
        const detail = payload?.detail;
        throw new Error(typeof detail?.message === 'string' ? detail.message
            : typeof detail === 'string' ? detail : 'Stakeholder request failed (' + response.status + ').');
    }
    return payload;
}

export function fetchStakeholderCatalogue() {
    return request('/catalogue');
}

export async function validateStakeholderConfiguration(definition) {
    const response = await request('/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(definition),
    });
    if (response?.valid !== true || !response.definition
        || response.definition.stakeholder !== definition.stakeholder) {
        throw new Error('The backend did not confirm this stakeholder configuration.');
    }
    return response.definition;
}
