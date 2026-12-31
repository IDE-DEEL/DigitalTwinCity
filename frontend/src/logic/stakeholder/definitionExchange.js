// The exported definition is the canonical StakeholderRole JSON, not a draft
// wrapper or a browser-specific data model.
export const MAX_DEFINITION_BYTES = 64 * 1024;
export const DEFINITION_SCHEMA_VERSION = 1;

const fields = ['schemaVersion', 'catalogueVersion', 'stakeholder', 'description',
    'author', 'cohort', 'criteria', 'aggregation'];
const criterionFields = ['criterion', 'value', 'formula', 'weight', 'why'];
const record = value => Boolean(value && typeof value === 'object' && !Array.isArray(value));
const text = value => typeof value === 'string';
const nonEmpty = value => text(value) && value.trim().length > 0;
const exactFields = (value, names) => record(value) && Object.keys(value).length === names.length
    && names.every(key => Object.hasOwn(value, key));

export function definitionDocument(definition) {
    if (!exactFields(definition, fields) || definition.schemaVersion !== DEFINITION_SCHEMA_VERSION
        || !Number.isInteger(definition.catalogueVersion) || definition.catalogueVersion < 1
        || !nonEmpty(definition.stakeholder) || !text(definition.description)
        || !text(definition.author) || !text(definition.cohort)
        || definition.aggregation !== 'weighted_sum' || !Array.isArray(definition.criteria)
        || !definition.criteria.length || !definition.criteria.every(item =>
            exactFields(item, criterionFields) && nonEmpty(item.criterion) && nonEmpty(item.value)
            && nonEmpty(item.formula) && nonEmpty(item.why) && Number.isFinite(item.weight) && item.weight >= 0)) {
        throw new Error('Invalid or unsupported stakeholder definition.');
    }
    const ids = new Set(definition.criteria.map(item => item.criterion));
    const total = definition.criteria.reduce((sum, item) => sum + item.weight, 0);
    if (ids.size !== definition.criteria.length || !Number.isFinite(total) || total <= 0) {
        throw new Error('Invalid stakeholder criteria or weights.');
    }
    return JSON.parse(JSON.stringify(definition));
}

export function serializeDefinition(definition) {
    const document = definitionDocument(definition);
    const encoder = new TextEncoder();
    let json = JSON.stringify(document, null, 2) + '\n';
    if (encoder.encode(json).length > MAX_DEFINITION_BYTES) json = JSON.stringify(document);
    if (encoder.encode(json).length > MAX_DEFINITION_BYTES) {
        throw new Error('Definition file exceeds 64 KiB.');
    }
    return json;
}

export function downloadJson(json, filename) {
    const blob = new Blob([json], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    try {
        document.body.appendChild(anchor);
        anchor.click();
    } finally {
        anchor.remove();
        // Keep the URL alive until the browser has started the download.
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
}

export function jsonFilename(prefix, identifier) {
    const safe = String(identifier ?? '').replace(/[^a-zA-Z0-9_-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 100);
    return prefix + (safe ? '-' + safe : '') + '.json';
}
