import { test } from 'vitest';
import assert from 'node:assert/strict';
import { compareAssessments, sameDefinition } from '../assessmentComparison.js';
import { validAssessment } from '../assessmentValidation.js';
import { selection } from './assessmentFixtures.js';

test('same rules on different runs use backend totals and report neutral point differences', () => {
    const a = selection();
    const b = selection({ runId: 'run-2', assessmentId: 'a-2', km: 9 });
    assert.ok(validAssessment(a));
    assert.ok(validAssessment(b));
    const result = compareAssessments(a, b);
    assert.equal(result.kind, 'differentRunsSameDefinition');
    assert.ok(Math.abs(result.totalDelta + 15) < 1e-9);
    assert.ok(Math.abs(result.criteria[0].delta + 20) < 1e-9);
    assert.deepEqual(result.criteria[0].changes, []);
});

test('different roles on the same run have contextual totals, not a city score', () => {
    const a = selection();
    const b = selection({ assessmentId: 'a-2', role: 'Residents', weight: 1 });
    const before = JSON.stringify([a, b]);
    const result = compareAssessments(a, b);
    assert.equal(result.kind, 'sameRunDifferentRole');
    assert.equal(result.totalDelta, null);
    assert.equal(result.criteria[0].delta, 0);
    assert.ok(result.criteria[0].changes.includes('weightChange'));
    assert.ok(result.criteria[0].changes.includes('relativeChange'));
    assert.equal(JSON.stringify([a, b]), before);
});

test('changed formulas and removed criteria are distinguished', () => {
    const a = selection();
    const b = selection({ assessmentId: 'a-2', second: false, formula: 'scale(km_total, 30, 0)' });
    const result = compareAssessments(a, b);
    assert.equal(result.kind, 'sameRunDifferentDefinition');
    assert.equal(result.totalDelta, null);
    assert.equal(result.criteria[0].delta, null);
    assert.ok(result.criteria[0].changes.includes('formulaChange'));
    assert.deepEqual(result.criteria[1].changes, ['onlyA']);
    assert.deepEqual(compareAssessments(b, a).criteria[1].changes, ['onlyB']);
});

test('different runs with different definitions never produce a total delta', () => {
    const result = compareAssessments(selection(), selection({
        runId: 'run-2', assessmentId: 'a-2', why: 'New reasoning', status: 'stopped',
    }));
    assert.equal(result.kind, 'differentRunsDifferentDefinition');
    assert.equal(result.totalDelta, null);
    assert.ok(result.incomplete);
    assert.ok(result.criteria[0].changes.includes('whyChange'));
});

test('version differences suppress criterion and total deltas', () => {
    const result = compareAssessments(selection(), selection({ assessmentId: 'a-2', version: 2 }));
    assert.equal(result.totalDelta, null);
    assert.equal(result.criteria[0].delta, null);
    assert.ok(result.metadataChanged);
});

test('duplicate selection does not compare; ordering is not a definition change', () => {
    const a = selection();
    assert.equal(compareAssessments(a, a), null);
    const b = selection({ assessmentId: 'a-2' });
    b.assessment.definition.criteria.reverse();
    b.assessment.result.role.criteria.reverse();
    b.assessment.result.criteria.reverse();
    assert.ok(validAssessment(b));
    assert.ok(sameDefinition(a.assessment.definition, b.assessment.definition));
    assert.equal(compareAssessments(a, b).totalDelta, 0);
});

test('real zero values remain valid', () => {
    const a = selection({ km: 0 });
    assert.ok(validAssessment(a));
    assert.equal(a.assessment.result.criteria[0].indicatorValues.km_total, 0);
    assert.ok(validAssessment(selection({ km: 20, second: false })));
});

test('rejects missing or inconsistent measurements, broken scores and foreign run links', () => {
    for (const corrupt of [
        a => { a.assessment.result.criteria[0].indicatorValues.km_total = null; },
        a => { delete a.run.indicatorSet.fleet.km_total; },
        a => { a.run.indicatorSet.fleet.km_total = 10; },
        a => { a.assessment.result.total = null; },
        a => { a.assessment.result.total = 101; },
        a => { a.assessment.result.total = 0; },
        a => { a.assessment.result.criteria[0].normalizedWeight = 0; },
        a => { a.assessment.result.criteria[0].contribution = 0; },
        a => { a.assessment.runId = 'other-run'; },
        a => { a.assessment.result.role.criteria[0] = null; },
        a => { a.assessment.definition.criteria[0].why = ''; },
        a => { a.assessment.result.criteria[0].formula = 'unrelated'; },
        a => { a.assessment.result.criteria = undefined; },
        a => { a.assessment.result = null; },
    ]) {
        const a = selection();
        corrupt(a);
        assert.equal(validAssessment(a), false);
    }
});
