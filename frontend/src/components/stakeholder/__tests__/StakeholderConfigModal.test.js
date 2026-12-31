// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import StakeholderConfigModal from '../StakeholderConfigModal.vue';
import { useStakeholderConfigStore } from '../../../stores/stakeholderConfigStore.js';
import { makeCatalogue } from '../../../logic/stakeholder/__tests__/fixtures/catalogue.js';
import {
    fetchStakeholderCatalogue, validateStakeholderConfiguration,
    validateCriterionFormula, previewCriterionFormula,
} from '../../../logic/stakeholder/stakeholderConfigApi.js';

vi.mock('../../../logic/stakeholder/stakeholderConfigApi.js', () => ({
    fetchStakeholderCatalogue: vi.fn(),
    validateStakeholderConfiguration: vi.fn(),
    validateCriterionFormula: vi.fn(),
    previewCriterionFormula: vi.fn(),
}));

let wrapper, pinia, store;
beforeEach(() => {
    vi.resetAllMocks();
    fetchStakeholderCatalogue.mockResolvedValue(makeCatalogue());
    validateStakeholderConfiguration.mockImplementation(async definition => definition);
    pinia = createPinia();
    setActivePinia(pinia);
    store = useStakeholderConfigStore();
});
afterEach(() => { wrapper?.unmount(); wrapper = undefined; });

async function open(props = {}) {
    wrapper = mount(StakeholderConfigModal, {
        props,
        global: { plugins: [pinia], stubs: { teleport: true } },
        attachTo: document.body,
    });
    await flushPromises();
}
const button = label => wrapper.findAll('button').find(item => item.text() === label);
const choose = id => wrapper.get('[data-role="' + id + '"]').trigger('click');
const row = id => wrapper.get('[data-criterion="' + id + '"]');
async function justify() {
    for (const input of wrapper.findAll('[data-justification]')) await input.setValue('Mijn eigen reden voor deze keuze.');
}

describe('stakeholder role settings', () => {
    it('shows seven roles and describes the selected role as an interpretation', async () => {
        await open();
        expect(wrapper.findAll('[data-role]')).toHaveLength(7);
        await choose('school_board');
        expect(wrapper.text()).toContain('Schoolbestuur');
        expect(wrapper.text()).toContain('één mogelijke interpretatie');
        expect(wrapper.text()).toContain('Swing weighting');
        expect(wrapper.text()).toContain('Belangen van de rol');
        expect(row('road_safety').text()).toContain('Verkeersveiligheid');
        expect(row('road_safety').text()).toContain('safety');
        expect(row('road_safety').get('[data-formula-input]').element.value).toBe('scale(lane_departures_school_zone, 3, 0)');
        expect(row('road_safety').get('[data-justification]').element.value).toBe('');
        expect(button('Bevestig configuratie').element.disabled).toBe(true);
    });

    it('updates shares, requires all reasons, and confirms through the backend', async () => {
        await open();
        await choose('school_board');
        await row('road_safety').get('[data-weight]').setValue('120');
        expect(row('road_safety').get('[data-relative-weight]').text()).toBe('75,0%');
        await justify();
        await button('Bevestig configuratie').trigger('click');
        await flushPromises();
        expect(validateStakeholderConfiguration).toHaveBeenCalledOnce();
        expect(validateStakeholderConfiguration.mock.calls[0][0].criteria[0].weight).toBe(120);
        expect(store.confirmedIds).toEqual(['school_board']);
        expect(wrapper.text()).toContain('door de backend gevalideerd');
        await row('road_safety').get('[data-justification]').setValue('');
        expect(button('Bevestig configuratie').element.disabled).toBe(true);
        expect(store.confirmedIds).toEqual([]);
    });

    it('adds and removes criteria, keeps independent drafts and resets defaults', async () => {
        await open();
        await choose('school_board');
        await wrapper.get('[data-add-criterion="energy_grid"]').trigger('click');
        expect(wrapper.findAll('[data-criterion]')).toHaveLength(3);
        expect(wrapper.find('[data-add-criterion="energy_grid"]').exists()).toBe(false);
        await row('road_safety').get('[data-weight]').setValue('12');
        await choose('mobility');
        expect(row('road_safety').get('[data-weight]').element.value).toBe('60');
        await choose('school_board');
        expect(row('road_safety').get('[data-weight]').element.value).toBe('12');
        await row('energy_grid').get('button').trigger('click');
        expect(wrapper.find('[data-criterion="energy_grid"]').exists()).toBe(false);
        await button('Herstel standaardwaarden').trigger('click');
        expect(row('road_safety').get('[data-weight]').element.value).toBe('60');
        expect(row('road_safety').get('[data-justification]').element.value).toBe('');
    });

    it('shows backend rejection and preserves the draft when the modal is reopened', async () => {
        validateStakeholderConfiguration.mockRejectedValue(new Error('Invalid criterion formula.'));
        await open();
        await choose('school_board');
        await justify();
        await button('Bevestig configuratie').trigger('click');
        await flushPromises();
        expect(wrapper.text()).toContain('Invalid criterion formula.');
        expect(store.confirmedIds).toEqual([]);
        wrapper.unmount();
        await open();
        expect(fetchStakeholderCatalogue).toHaveBeenCalledOnce();
        expect(row('road_safety').get('[data-justification]').element.value).toBe('Mijn eigen reden voor deze keuze.');
    });

    it('can view but not edit or confirm while locked', async () => {
        await open({ locked: true });
        await choose('school_board');
        expect(row('road_safety').get('[data-weight]').element.disabled).toBe(true);
        expect(row('road_safety').get('[data-justification]').element.disabled).toBe(true);
        expect(wrapper.get('[data-add-criterion]').element.disabled).toBe(true);
        expect(button('Herstel standaardwaarden').element.disabled).toBe(true);
        expect(button('Bevestig configuratie').element.disabled).toBe(true);
        await wrapper.setProps({ locked: false, language: 'en' });
        expect(row('road_safety').get('[data-weight]').element.disabled).toBe(false);
        expect(wrapper.text()).toContain('School board');
        expect(wrapper.text()).toContain('Your justification');
    });

    it('shows catalogue loading failure and retries', async () => {
        fetchStakeholderCatalogue.mockRejectedValueOnce(new Error('offline'));
        await open();
        expect(wrapper.get('[role="alert"]').text()).toContain('niet worden geladen');
        await button('Opnieuw proberen').trigger('click');
        await flushPromises();
        expect(wrapper.findAll('[data-role]')).toHaveLength(7);
    });
});


describe('formula editor in stakeholder settings', () => {
    it('edits a formula, clears the previous justification and preserves independent role drafts', async () => {
        await open();
        await choose('school_board');
        await justify();
        await row('road_safety').get('[data-formula-input]').setValue('scale(km_total, 20, 0)');
        expect(row('road_safety').get('[data-justification]').element.value).toBe('');
        expect(button('Bevestig configuratie').element.disabled).toBe(true);
        await choose('mobility');
        expect(row('road_safety').get('[data-formula-input]').element.value).toBe('scale(lane_departures, 5, 0)');
        await choose('school_board');
        expect(row('road_safety').get('[data-formula-input]').element.value).toBe('scale(km_total, 20, 0)');
        await row('road_safety').get('[data-reset-formula]').trigger('click');
        expect(row('road_safety').get('[data-formula-input]').element.value).toBe('scale(lane_departures_school_zone, 3, 0)');
        expect(row('road_safety').get('[data-weight]').element.value).toBe('60');
    });

    it('inserts a catalogue indicator and completes a function at the cursor', async () => {
        await open();
        await choose('school_board');
        const criterion = row('road_safety');
        const editor = criterion.get('[data-formula-input]');
        await editor.setValue('sc');
        editor.element.setSelectionRange(2, 2);
        await editor.trigger('input');
        expect(criterion.text()).toContain('scale()');
        await editor.trigger('keydown', { key: 'Enter' });
        expect(editor.element.value).toBe('scale()');
        expect(editor.element.selectionStart).toBe(6);
        expect(criterion.text()).toContain('CarAgent.distance_travelled_km');
        editor.element.setSelectionRange(6, 6);
        await criterion.get('[data-insert-indicator="km_total"]').trigger('click');
        expect(editor.element.value).toBe('scale(km_total)');
    });

    it('validates, previews only entered test values, and clears an obsolete score immediately', async () => {
        validateCriterionFormula.mockResolvedValue(['lane_departures_school_zone']);
        previewCriterionFormula.mockResolvedValue({
            source: 'test', score: 75, indicatorValues: { lane_departures_school_zone: 1 },
        });
        await open();
        await choose('school_board');
        const criterion = row('road_safety');
        await criterion.get('[data-validate-formula]').trigger('click');
        await flushPromises();
        expect(criterion.get('[data-preview-formula]').element.disabled).toBe(true);
        const value = criterion.get('[data-test-indicator="lane_departures_school_zone"]');
        expect(value.element.value).toBe('');
        await value.setValue('1');
        await criterion.get('[data-preview-formula]').trigger('click');
        await flushPromises();
        expect(previewCriterionFormula).toHaveBeenCalledWith(
            'scale(lane_departures_school_zone, 3, 0)', { lane_departures_school_zone: 1 },
        );
        expect(criterion.get('[data-preview-score]').text()).toBe('75 / 100');
        expect(criterion.text()).toContain('geen gemeten indicatorwaarden');
        await value.setValue('2');
        expect(criterion.find('[data-preview-score]').exists()).toBe(false);
        await criterion.get('[data-formula-input]').setValue('unknown');
        expect(criterion.find('[data-preview-formula]').exists()).toBe(false);
        validateCriterionFormula.mockRejectedValue(new Error('Unknown fleet indicator'));
        await criterion.get('[data-validate-formula]').trigger('click');
        await flushPromises();
        expect(criterion.get('[data-formula-error]').text()).toContain('Unknown fleet indicator');
        expect(criterion.find('[data-preview-score]').exists()).toBe(false);
    });

    it('shows a runtime preview error and leaves the confirmed definition untouched', async () => {
        validateCriterionFormula.mockResolvedValue(['km_total']);
        previewCriterionFormula.mockRejectedValue(new Error('Division by zero.'));
        await open();
        await choose('school_board');
        const criterion = row('road_safety');
        await criterion.get('[data-formula-input]').setValue('1 / km_total');
        await criterion.get('[data-validate-formula]').trigger('click');
        await flushPromises();
        await criterion.get('[data-test-indicator="km_total"]').setValue('0');
        await criterion.get('[data-preview-formula]').trigger('click');
        await flushPromises();
        expect(criterion.get('[data-formula-error]').text()).toContain('Division by zero.');
        expect(criterion.find('[data-preview-score]').exists()).toBe(false);
        expect(store.getConfirmedDefinitions()).toEqual([]);
    });

    it('confirms edited formulas only after backend acceptance and shows the failing criterion', async () => {
        await open();
        await choose('school_board');
        const criterion = row('road_safety');
        await criterion.get('[data-formula-input]').setValue('unknown');
        await justify();
        validateStakeholderConfiguration.mockRejectedValueOnce(Object.assign(
            new Error('Unknown fleet indicator'), { code: 'invalid_formula', criterion: 'road_safety' },
        ));
        await button('Bevestig configuratie').trigger('click');
        await flushPromises();
        expect(store.confirmedIds).toEqual([]);
        expect(criterion.text()).toContain('Unknown fleet indicator');
        await criterion.get('[data-formula-input]').setValue('scale(km_total, 20, 0)');
        await justify();
        await button('Bevestig configuratie').trigger('click');
        await flushPromises();
        expect(store.getConfirmedDefinitions()[0].criteria[0].formula).toBe('scale(km_total, 20, 0)');
    });

    it('does not allow formula editing or preview requests during a locked simulation', async () => {
        await open({ locked: true });
        await choose('school_board');
        const criterion = row('road_safety');
        expect(criterion.get('[data-formula-input]').element.disabled).toBe(true);
        expect(criterion.get('[data-reset-formula]').element.disabled).toBe(true);
        expect(criterion.get('[data-validate-formula]').element.disabled).toBe(true);
        expect(criterion.get('[data-insert-indicator="km_total"]').element.disabled).toBe(true);
        expect(validateCriterionFormula).not.toHaveBeenCalled();
    });
});
