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
        const error = new Error(typeof detail?.message === 'string' ? detail.message
            : typeof detail === 'string' ? detail : 'Stakeholder request failed (' + response.status + ').');
        error.code = detail?.code;
        error.criterion = detail?.criterion;
        throw error;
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

function postFormula(path, payload) {
    return request('/formulas/' + path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    });
}

export async function validateCriterionFormula(formula) {
    const response = await postFormula('validate', { formula });
    if (response?.valid !== true || !Array.isArray(response.indicators)
        || response.indicators.some(id => typeof id !== 'string')
        || new Set(response.indicators).size !== response.indicators.length) {
        throw new Error('Invalid formula validation response.');
    }
    return response.indicators;
}

export async function previewCriterionFormula(formula, indicatorValues) {
    const response = await postFormula('preview', { formula, indicatorValues });
    if (response?.source !== 'test' || !Number.isFinite(response.score)
        || response.score < 0 || response.score > 100
        || !response.indicatorValues || Object.keys(response.indicatorValues).length !== Object.keys(indicatorValues).length
        || Object.entries(indicatorValues).some(([id, value]) => response.indicatorValues[id] !== value)) {
        throw new Error('Invalid formula preview response.');
    }
    return response;
}
