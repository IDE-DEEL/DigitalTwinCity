import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { computed } from 'vue';
import { useStakeholderConfigStore } from '../stakeholderConfigStore.js';
import { makeCatalogue } from '../../logic/stakeholder/__tests__/fixtures/catalogue.js';

let store;
let catalogue;
const justify = () => store.selectedDraft.criteria.forEach(item => store.updateCriterion(item.criterion, 'why', 'My own reasoning.'));

beforeEach(() => {
    setActivePinia(createPinia());
    store = useStakeholderConfigStore();
    catalogue = makeCatalogue();
    store.initialize(catalogue);
});

describe('stakeholder configuration store', () => {
    it('does not silently use starter explanations as learner justifications', () => {
        expect(store.selectRole('school_board')).toBe(true);
        expect(store.selectedDraft.criteria.map(item => item.why)).toEqual(['', '']);
        expect(store.currentValidation.valid).toBe(false);
        expect(store.currentExamples.road_safety.nl).toBe('Voorbeeld veiligheid');
        expect(store.currentShares).toEqual({ road_safety: .6, liveability: .4 });
        expect(store.selectRole('nonexistent')).toBe(false);
    });

    it('retains independent drafts, including after switching back', () => {
        store.selectRole('school_board');
        store.updateCriterion('road_safety', 'weight', 90);
        store.updateCriterion('road_safety', 'why', 'Safe school route');
        store.selectRole('mobility');
        expect(store.selectedDraft.criteria[0].weight).toBe(60);
        expect(store.selectedDraft.criteria[0].why).toBe('');
        store.selectRole('school_board');
        expect(store.selectedDraft.criteria[0].weight).toBe(90);
        expect(store.selectedDraft.criteria[0].why).toBe('Safe school route');
        expect(catalogue.roles.at(-1).definition.criteria[0].weight).toBe(60);
    });

    it('adds only available criteria, removes them and restores the role-specific formula on re-add', () => {
        store.selectRole('school_board');
        expect(store.addCriterion('road_safety')).toBe(false);
        expect(store.addCriterion('unknown')).toBe(false);
        expect(store.addCriterion('energy_grid')).toBe(true);
        expect(store.selectedDraft.criteria.at(-1).why).toBe('');
        store.removeCriterion('road_safety');
        expect(store.addCriterion('road_safety')).toBe(true);
        expect(store.selectedDraft.criteria.at(-1).formula).toBe('scale(lane_departures_school_zone, 3, 0)');
        expect(store.selectedDraft.criteria.at(-1).why).toBe('');
        expect(store.removeCriterion('unknown')).toBe(false);
    });

    it('computes relative weights without modifying the original points', () => {
        store.selectRole('mobility');
        store.updateCriterion('road_safety', 'weight', 120);
        expect(store.currentShares).toEqual({ road_safety: .75, liveability: .25 });
        expect(store.selectedDraft.criteria[0].weight).toBe(120);
        justify();
        store.updateCriterion('road_safety', 'weight', 0);
        expect(store.currentValidation.valid).toBe(true);
        expect(store.currentShares).toEqual({ road_safety: 0, liveability: 1 });
        store.updateCriterion('liveability', 'weight', 0);
        expect(store.currentValidation.valid).toBe(false);
        expect(store.currentValidation.global).toContain('positiveWeight');
    });

    it.each([-1, '', NaN, Infinity, '20', true])('rejects invalid weight %s', invalid => {
        store.selectRole('school_board');
        justify();
        store.updateCriterion('road_safety', 'weight', invalid);
        expect(store.currentValidation.rows.road_safety.weight).toBe('invalidWeight');
        expect(store.currentValidation.valid).toBe(false);
    });

    it('rejects an overflowing total and a blank justification even for zero weight', () => {
        store.selectRole('school_board');
        justify();
        store.updateCriterion('road_safety', 'weight', Number.MAX_VALUE);
        store.updateCriterion('liveability', 'weight', Number.MAX_VALUE);
        expect(store.currentValidation.global).toContain('invalidTotal');
        store.updateCriterion('road_safety', 'weight', 0);
        store.updateCriterion('road_safety', 'why', '   ');
        expect(store.currentValidation.rows.road_safety.why).toBe('missingWhy');
        expect(store.currentValidation.valid).toBe(false);
    });

    it('allows removing all criteria but blocks confirmation', async () => {
        store.selectRole('school_board');
        store.removeCriterion('road_safety');
        store.removeCriterion('liveability');
        const validate = vi.fn();
        expect(await store.confirmRole(validate)).toBe(false);
        expect(validate).not.toHaveBeenCalled();
    });

    it('confirms only after backend acceptance and returns independent snapshots', async () => {
        store.selectRole('school_board');
        justify();
        const validate = vi.fn().mockResolvedValue({});
        expect(await store.confirmRole(validate)).toBe(true);
        expect(validate).toHaveBeenCalledWith(store.selectedDraft);
        expect(store.confirmedIds).toEqual(['school_board']);
        const definitions = store.getConfirmedDefinitions();
        definitions[0].criteria[0].weight = 0;
        expect(store.getConfirmedDefinitions()[0].criteria[0].weight).toBe(60);
        store.updateCriterion('road_safety', 'weight', 75);
        expect(store.getConfirmedDefinitions()).toEqual([]);
    });

    it('updates computed assessment options after confirming and editing roles', async () => {
        // SimulationPage reads this computed value when opening saved runs.
        const definitions = computed(() => store.getConfirmedDefinitions());
        expect(definitions.value).toEqual([]);

        store.selectRole('mobility');
        justify();
        expect(await store.confirmRole(async () => {})).toBe(true);
        expect(definitions.value.map(item => item.stakeholder)).toEqual(['Mobiliteit']);

        store.selectRole('school_board');
        justify();
        expect(await store.confirmRole(async () => {})).toBe(true);
        expect(definitions.value.map(item => item.stakeholder)).toEqual(['Mobiliteit', 'Schoolbestuur']);

        store.updateCriterion('road_safety', 'weight', 75);
        expect(definitions.value.map(item => item.stakeholder)).toEqual(['Mobiliteit']);
        expect(await store.confirmRole(async () => {})).toBe(true);
        expect(definitions.value.map(item => item.stakeholder)).toEqual(['Mobiliteit', 'Schoolbestuur']);
        expect(definitions.value[1].criteria[0].weight).toBe(75);

        store.clearSession();
        expect(definitions.value).toEqual([]);
    });

    it('does not confirm rejected or unreachable backend configurations', async () => {
        store.selectRole('mobility');
        justify();
        expect(await store.confirmRole(vi.fn().mockRejectedValue(new Error('Invalid formula')))).toBe(false);
        expect(store.currentError).toBe('Invalid formula');
        expect(store.confirmedIds).toEqual([]);
        expect(store.currentPending).toBe(false);
    });

    it('cannot confirm a newer draft with an older response', async () => {
        store.selectRole('school_board');
        justify();
        let finish;
        const request = store.confirmRole(() => new Promise(resolve => { finish = resolve; }));
        expect(store.currentPending).toBe(true);
        store.updateCriterion('road_safety', 'weight', 99);
        finish();
        expect(await request).toBe(false);
        expect(store.confirmedIds).toEqual([]);
    });

    it('keeps confirmations isolated even when switching while a request is pending', async () => {
        store.selectRole('school_board');
        justify();
        let finish;
        const request = store.confirmRole(() => new Promise(resolve => { finish = resolve; }));
        store.selectRole('mobility');
        justify();
        await store.confirmRole(async () => {});
        finish();
        expect(await request).toBe(true);
        expect(store.getConfirmedDefinitions().map(item => item.stakeholder)).toEqual(['Mobiliteit', 'Schoolbestuur']);
        store.resetRole();
        expect(store.selectedDraft.criteria[0].why).toBe('');
        expect(store.confirmedIds).toEqual(['school_board']);
    });

    it('resets only the selected role and requires a new justification', () => {
        store.selectRole('school_board');
        store.updateCriterion('road_safety', 'weight', 5);
        store.addCriterion('energy_grid');
        store.selectRole('mobility');
        store.updateCriterion('road_safety', 'weight', 12);
        store.selectRole('school_board');
        store.resetRole();
        expect(store.selectedDraft.criteria.map(item => item.weight)).toEqual([60, 40]);
        expect(store.selectedDraft.criteria.map(item => item.why)).toEqual(['', '']);
        store.selectRole('mobility');
        expect(store.selectedDraft.criteria[0].weight).toBe(12);
    });

    it('clears the page session and ignores an in-flight catalogue response', async () => {
        store.clearSession();
        let finish;
        const request = store.loadCatalogue(() => new Promise(resolve => { finish = resolve; }));
        store.clearSession();
        finish(catalogue);
        await request;
        expect(store.catalogue).toBeNull();
        expect(store.selectedDraft).toBeNull();
        expect(store.getConfirmedDefinitions()).toEqual([]);
    });
});


describe('criterion formula configuration', () => {
    it('preserves weights and other criteria when restoring a role-specific formula', () => {
        store.selectRole('school_board');
        justify();
        store.updateCriterion('road_safety', 'weight', 72);
        store.updateCriterion('road_safety', 'formula', 'scale(km_total, 10, 0)');
        expect(store.selectedDraft.criteria[0].why).toBe('');
        expect(store.selectedDraft.criteria[1].why).toBe('My own reasoning.');
        expect(store.resetFormula('road_safety')).toBe(true);
        expect(store.selectedDraft.criteria[0].formula).toBe('scale(lane_departures_school_zone, 3, 0)');
        expect(store.selectedDraft.criteria[0].weight).toBe(72);
    });

    it('invalidates an in-flight confirmation on formula edits and requires a new reason', async () => {
        store.selectRole('school_board');
        justify();
        let finish;
        const request = store.confirmRole(() => new Promise(resolve => { finish = resolve; }));
        store.updateCriterion('road_safety', 'formula', '42');
        finish();
        expect(await request).toBe(false);
        expect(store.currentValidation.valid).toBe(false);
        expect(store.confirmedIds).toEqual([]);
    });
});
