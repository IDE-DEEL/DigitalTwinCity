// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import SavedRunsModal from '../SavedRunsModal.vue';
import { fetchSavedRuns, fetchSavedRun, reassessSavedRun } from '../../../logic/stakeholder/runHistoryApi.js';

vi.mock('../../../logic/stakeholder/runHistoryApi.js', () => ({
    fetchSavedRuns: vi.fn(),
    fetchSavedRun: vi.fn(),
    reassessSavedRun: vi.fn(),
}));

const definition = {
    schemaVersion: 1, stakeholder: 'Mobility', criteria: [{
        criterion: 'road_safety', value: 'safety', formula: 'scale(km_total, 20, 0)',
        weight: 5, why: 'Use measured distance.',
    }],
};
const date = '2026-12-30T12:00:00+00:00';
const run = {
    schemaVersion: 1, runId: 'run-1', scenario: 'Scenario one',
    startedAt: date, endedAt: date, status: 'completed', demoMode: false,
    indicatorSet: { runId: 'run-1', fleet: { km_total: 5, km_residential: null } },
    assessments: [],
};
const other = {
    ...run, runId: 'run-2', scenario: 'Scenario two', status: 'stopped',
    indicatorSet: { runId: 'run-2', fleet: { km_total: 3 } },
};
function assessment(id, total = 75) {
    return {
        schemaVersion: 1, runId: run.runId, assessmentId: id,
        createdAt: date, definition,
        result: {
            runId: run.runId, total,
            criteria: [{
                ...definition.criteria[0], normalizedWeight: 1, score: total, contribution: total,
                indicatorValues: { km_total: 5 },
            }],
        },
    };
}

let wrapper;
beforeEach(() => {
    vi.resetAllMocks();
    fetchSavedRuns.mockResolvedValue([run, other]);
    fetchSavedRun.mockImplementation(async id => id === run.runId ? run : other);
});
afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
});

async function open(props = {}) {
    wrapper = mount(SavedRunsModal, {
        props: { language: 'nl', ...props },
        global: { stubs: { teleport: true } },
        attachTo: document.body,
    });
    await flushPromises();
}

describe('saved simulation history', () => {
    it('shows original data, unknown values and distinguishes terminal statuses', async () => {
        await open();
        expect(wrapper.text()).toContain('Scenario one');
        expect(wrapper.text()).toContain('Volledig uitgevoerd');
        expect(wrapper.text()).toContain('Niet beschikbaar');
        await wrapper.get('#saved-run').setValue('run-2');
        await flushPromises();
        expect(fetchSavedRun).toHaveBeenLastCalledWith('run-2');
        expect(wrapper.text()).toContain('Handmatig gestopt');
        expect(wrapper.emitted('update:selectedRunId').at(-1)).toEqual(['run-2']);
    });

    it('reloads a selected run when returning from stakeholder configuration', async () => {
        await open({ selectedRunId: 'run-2' });
        expect(fetchSavedRun).toHaveBeenCalledWith('run-2');
        expect(wrapper.get('#saved-run').element.value).toBe('run-2');
        await wrapper.findAll('button').find(button => button.text() === 'Stakeholderrollen configureren').trigger('click');
        expect(wrapper.emitted('configure')).toHaveLength(1);
    });

    it('does not present an older delayed response for a newly selected run', async () => {
        let resolveFirst;
        await open();
        fetchSavedRun.mockImplementationOnce(() => new Promise(resolve => { resolveFirst = resolve; }));
        await wrapper.get('#saved-run').setValue('run-2');
        await flushPromises();
        await wrapper.get('#saved-run').setValue('run-1');
        await flushPromises();
        resolveFirst(other);
        await flushPromises();
        expect(wrapper.get('.run-metadata').text()).toContain('Scenario one');
        expect(wrapper.get('.run-metadata').text()).not.toContain('Scenario two');
    });

    it('appends a new assessment while keeping the previous snapshot selectable', async () => {
        const old = assessment('old-id', 20);
        fetchSavedRun.mockResolvedValue({ ...run, assessments: [old] });
        reassessSavedRun.mockResolvedValue(assessment('new-id'));
        await open({ definitions: [definition] });
        await wrapper.get('[data-assess]').trigger('click');
        await flushPromises();
        expect(reassessSavedRun).toHaveBeenCalledWith(run.runId, definition);
        expect(wrapper.text()).toContain('75.00 / 100');
        expect(wrapper.text()).toContain('Nieuwe beoordeling opgeslagen');
        expect(wrapper.get('#saved-assessment').findAll('option')).toHaveLength(2);
        await wrapper.get('#saved-assessment').setValue('old-id');
        expect(wrapper.text()).toContain('20.00 / 100');
        expect(wrapper.text()).toContain('Use measured distance.');
        expect(wrapper.text()).toContain('scale(km_total, 20, 0)');
        expect(old.result.total).toBe(20);
    });

    it('permits a saved definition after a reload without any draft', async () => {
        fetchSavedRun.mockResolvedValue({ ...run, assessments: [assessment('old-id')] });
        reassessSavedRun.mockResolvedValue(assessment('new-id'));
        await open();
        expect(wrapper.get('#assessment-definition').element.value).toBe('saved-old-id');
        await wrapper.get('[data-assess]').trigger('click');
        await flushPromises();
        expect(reassessSavedRun).toHaveBeenCalledWith(run.runId, definition);
    });

    it('retains the original run on a rejected assessment and shows the reason', async () => {
        reassessSavedRun.mockRejectedValue(new Error('Missing indicator: km_residential'));
        await open({ definitions: [definition] });
        await wrapper.get('[data-assess]').trigger('click');
        await flushPromises();
        expect(wrapper.get('[role="alert"]').text()).toContain('Missing indicator');
        expect(wrapper.text()).toContain('Deze run heeft nog geen stakeholderbeoordelingen');
        expect(wrapper.get('#saved-run').element.value).toBe('run-1');
    });

    it('shows authorization failures without stale records', async () => {
        fetchSavedRuns.mockRejectedValue(new Error('Sessie is verlopen'));
        await open();
        expect(wrapper.get('[role="alert"]').text()).toContain('Sessie is verlopen');
        expect(wrapper.find('[data-assess]').exists()).toBe(false);
    });
});
