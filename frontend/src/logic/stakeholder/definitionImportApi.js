import { apiUrl } from '../../config/api.js';
import { definitionDocument, MAX_DEFINITION_BYTES } from './definitionExchange.js';

export async function validateDefinitionFile(file, signal) {
    if (!file || !Number.isInteger(file.size) || file.size < 0) {
        throw new Error('Choose a JSON file.');
    }
    if (file.size > MAX_DEFINITION_BYTES) {
        const error = new Error('Definition file exceeds 64 KiB.');
        error.code = 'file_too_large';
        throw error;
    }
    // Send the original bytes, so the server can reject duplicate keys and
    // invalid encoding instead of receiving browser-normalized JSON.
    const response = await fetch(apiUrl('/api/v1/stakeholders/imports/validate'), {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: file,
        signal,
    });
    let payload;
    try {
        payload = await response.json();
    } catch {
        throw new Error('Invalid response from the stakeholder import API.');
    }
    if (!response.ok) {
        const detail = payload?.detail;
        const error = new Error(typeof detail?.message === 'string' ? detail.message
            : typeof detail === 'string' ? detail : 'Import validation failed (' + response.status + ').');
        error.code = detail?.code;
        throw error;
    }
    if (payload?.valid !== true) throw new Error('The backend did not confirm the definition file.');
    return definitionDocument(payload.definition);
}
