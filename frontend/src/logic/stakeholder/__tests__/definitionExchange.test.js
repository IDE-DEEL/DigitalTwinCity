import { test } from 'vitest';
import assert from 'node:assert/strict';
import { definitionDocument, serializeDefinition, jsonFilename, MAX_DEFINITION_BYTES } from '../definitionExchange.js';
import { assessmentDocument, serializeAssessment } from '../assessmentExchange.js';
import { makeCatalogue } from './fixtures/catalogue.js';
import { selection } from './assessmentFixtures.js';

test('definition exchange is a lossless detached snapshot', () => {
    const source = makeCatalogue().roles[0].definition;
    source.author = 'Zoë';
    source.cohort = '2026–2027';
    const copy = JSON.parse(serializeDefinition(source));
    assert.deepEqual(copy, source);
    const exported = definitionDocument(source);
    source.criteria[0].why = 'Changed reasoning';
    assert.deepEqual(exported, copy);
    assert.equal(jsonFilename('stakeholder-definition', '../../unsafe/name'), 'stakeholder-definition-unsafe-name.json');
});

test('rejects invalid fields, version, weights, duplicate and oversized definitions', () => {
    const original = makeCatalogue().roles[0].definition;
    for (const edit of [
        d => { delete d.author; }, d => { d.schemaVersion = 2; },
        d => { d.criteria[0].weight = Infinity; }, d => { d.criteria[0].weight = -1; },
        d => { d.criteria[0].why = ' '; }, d => { d.criteria.push(d.criteria[0]); },
        d => { d.criteria.forEach(item => { item.weight = 0; }); },
    ]) {
        const d = structuredClone(original);
        edit(d);
        assert.throws(() => serializeDefinition(d));
    }
    const large = structuredClone(original);
    large.author = 'é'.repeat(MAX_DEFINITION_BYTES / 2);
    assert.throws(() => serializeDefinition(large), /64 KiB/);
});

test('uses compact JSON if indentation alone exceeds the limit', () => {
    const d = makeCatalogue().roles[0].definition;
    d.author = 'x'.repeat(MAX_DEFINITION_BYTES - new TextEncoder().encode(JSON.stringify(d)).length);
    const json = serializeDefinition(d);
    assert.equal(new TextEncoder().encode(json).length, MAX_DEFINITION_BYTES);
    assert.deepEqual(JSON.parse(json), d);
});

test('assessment exports are versioned, linked, lossless and independent of later edits', () => {
    const saved = selection();
    saved.run.ownerId = 'private';
    saved.run.accessToken = 'not for export';
    const doc = assessmentDocument(saved);
    assert.equal(doc.kind, 'stakeholder-assessment');
    assert.equal(doc.schemaVersion, 1);
    assert.equal(doc.run.runId, saved.run.runId);
    assert.equal(doc.assessment.assessmentId, saved.assessment.assessmentId);
    assert.deepEqual(doc.assessment, saved.assessment);
    assert.equal(Object.hasOwn(doc.run, 'ownerId'), false);
    assert.equal(Object.hasOwn(doc.run, 'accessToken'), false);
    assert.equal(Object.hasOwn(doc.run, 'assessments'), false);
    assert.equal(Object.hasOwn(doc.run, 'indicatorSet'), false);
    assert.deepEqual(JSON.parse(serializeAssessment(saved)), doc);
    saved.assessment.definition.criteria[0].weight = 200;
    saved.assessment.result.criteria[0].indicatorValues.km_total = 10;
    assert.equal(doc.assessment.definition.criteria[0].weight, 3);
    assert.equal(doc.assessment.result.criteria[0].indicatorValues.km_total, 5);
});

test('rejects incomplete or mismatched saved results and does not import assessments as definitions', () => {
    const saved = selection();
    assert.throws(() => definitionDocument(assessmentDocument(saved)));
    saved.assessment.result.total = null;
    assert.throws(() => serializeAssessment(saved));
    const mismatched = selection();
    mismatched.assessment.result.criteria[0].indicatorValues.km_total = 9;
    assert.throws(() => serializeAssessment(mismatched));
});
