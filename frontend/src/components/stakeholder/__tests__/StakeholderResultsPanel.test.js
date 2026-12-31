// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import StakeholderResultsPanel from '../StakeholderResultsPanel.vue';
import { fetchSavedRuns, fetchSavedRun } from '../../../logic/stakeholder/runHistoryApi.js';
import { fetchStakeholderCatalogue } from '../../../logic/stakeholder/stakeholderConfigApi.js';
import { catalogue, selection } from '../../../logic/stakeholder/__tests__/assessmentFixtures.js';

vi.mock('../../../logic/stakeholder/runHistoryApi.js', () => ({ fetchSavedRuns: vi.fn(), fetchSavedRun: vi.fn() }));
vi.mock('../../../logic/stakeholder/stakeholderConfigApi.js', () => ({ fetchStakeholderCatalogue: vi.fn() }));

let wrapper;
let first;
let second;
let otherRole;
let changed;

beforeEach(() => {
    vi.resetAllMocks();
    first = selection();
    second = selection({ runId: 'run-2', assessmentId: 'a-2', km: 9 });
    otherRole = selection({ role: 'Residents', assessmentId: 'a-3', weight: 1 });
    changed = selection({ assessmentId: 'a-4', formula: 'scale(km_total, 30, 0)', second: false });
    first.run.assessments.push(otherRole.assessment, changed.assessment);
    fetchSavedRuns.mockResolvedValue([first.run, second.run]);
    fetchSavedRun.mockImplementation(async id => id === first.run.runId ? first.run : second.run);
    fetchStakeholderCatalogue.mockResolvedValue(catalogue);
});

afterEach(() => { wrapper?.unmount(); wrapper = undefined; });

async function open() {
    wrapper = mount(StakeholderResultsPanel, { props: { language: 'nl' } });
    await flushPromises();
}

async function clickButton(text) {
    await wrapper.findAll('button').find(button => button.text() === text).trigger('click');
    await flushPromises();
}

async function compareRun(id, index = '0') {
    await clickButton('Vergelijken');
    await wrapper.get('#result-b-run').setValue(id);
    await flushPromises();
    await wrapper.get('#result-b-assessment').setValue(index);
    await flushPromises();
}

describe('stakeholder results in simulation statistics', () => {
    it('renders persisted score, role, run, formula, unit, weights and reasoning', async () => {
        await open();
        expect(wrapper.get('[data-result-total]').text()).toBe('71,25 / 100');
        for (const text of ['Mobility', 'run-1', 'a-1', 'Verkeersveiligheid', 'scale(km_total, 20, 0)',
            '5 km', '75%', 'Gewogen bijdrage', '56,25', 'Distance matters to this stakeholder.']) {
            expect(wrapper.text()).toContain(text);
        }
    });

    it('compares the same definition across runs and keeps the original scores', async () => {
        await open();
        await compareRun('run-2');
        expect(wrapper.findAll('[data-result-total]').map(item => item.text())).toEqual(['71,25 / 100', '56,25 / 100']);
        expect(wrapper.get('[data-total-delta]').text()).toBe('-15');
        expect(wrapper.text()).toContain('Verschillende runs, dezelfde definitie');
        await clickButton('Overzicht');
        expect(wrapper.find('#result-b-run').exists()).toBe(false);
        expect(wrapper.get('[data-result-total]').text()).toBe('71,25 / 100');
    });

    it('compares distinct roles for one run without ranking them', async () => {
        await open();
        await compareRun('run-1', '1');
        expect(wrapper.text()).toContain('Dezelfde run, verschillende stakeholderrollen');
        expect(wrapper.text()).toContain('Residents');
        expect(wrapper.text()).toContain('Relatief gewicht');
        expect(wrapper.find('[data-total-delta]').exists()).toBe(false);
    });

    it('highlights changed formulas and criteria on the same run', async () => {
        await open();
        await compareRun('run-1', '2');
        expect(wrapper.text()).toContain('Dezelfde run, verschillende definities');
        expect(wrapper.text()).toContain('Alleen A');
        expect(wrapper.text()).toContain('Niet rechtstreeks vergelijkbaar');
        expect(wrapper.find('[data-total-delta]').exists()).toBe(false);
    });

    it('distinguishes duplicate selection and missing values from a valid zero', async () => {
        first.assessment.result.criteria[0].indicatorValues.km_total = null;
        await open();
        expect(wrapper.get('[data-result-total]').text()).toBe('Niet beschikbaar');
        expect(wrapper.text()).toContain('onvolledig of ongeldig');
        expect(wrapper.find('progress').exists()).toBe(false);
        await compareRun('run-2');
        expect(wrapper.find('[data-total-delta]').exists()).toBe(false);
    });

    it('shows no duplicate comparison and offers an empty state for unassessed runs', async () => {
        await open();
        await compareRun('run-1');
        expect(wrapper.text()).toContain('Selecteer twee verschillende beoordelingen.');
        expect(wrapper.find('[data-total-delta]').exists()).toBe(false);
        second.run.assessments = [];
        await wrapper.get('#result-b-run').setValue('run-2');
        await flushPromises();
        expect(wrapper.text()).toContain('Geen stakeholderbeoordelingen');
        expect(wrapper.findAll('[data-result-total]')).toHaveLength(1);
    });

    it('handles empty history, list errors and retry', async () => {
        fetchSavedRuns.mockRejectedValueOnce(new Error('Unauthorized'));
        await open();
        expect(wrapper.text()).toContain('Unauthorized');
        expect(wrapper.find('[data-result-total]').exists()).toBe(false);
        fetchSavedRuns.mockResolvedValueOnce([]);
        await clickButton('Vernieuwen');
        expect(wrapper.text()).toContain('Nog geen opgeslagen runs');
    });

    it('ignores a delayed detail response after selecting another run', async () => {
        let resolve;
        fetchSavedRun.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
        await open();
        await wrapper.get('#result-a-run').setValue('run-2');
        await flushPromises();
        resolve(first.run);
        await flushPromises();
        expect(wrapper.get('[data-result-total]').text()).toBe('56,25 / 100');
    });

    it('keeps scores available when catalogue metadata cannot be loaded', async () => {
        fetchStakeholderCatalogue.mockRejectedValueOnce(new Error('Unavailable'));
        await open();
        expect(wrapper.get('[data-result-total]').text()).toBe('71,25 / 100');
        expect(wrapper.text()).toContain('Eenheid niet beschikbaar');
        await clickButton('Opnieuw proberen');
        expect(wrapper.text()).toContain('5 km');
    });
});
