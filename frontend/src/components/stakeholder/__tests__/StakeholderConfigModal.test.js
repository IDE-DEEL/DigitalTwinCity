// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import StakeholderConfigModal from '../StakeholderConfigModal.vue';
import { useStakeholderConfigStore } from '../../../stores/stakeholderConfigStore.js';
import { makeCatalogue } from '../../../logic/stakeholder/__tests__/fixtures/catalogue.js';
import {
    fetchStakeholderCatalogue, validateStakeholderConfiguration,
} from '../../../logic/stakeholder/stakeholderConfigApi.js';

vi.mock('../../../logic/stakeholder/stakeholderConfigApi.js', () => ({
    fetchStakeholderCatalogue: vi.fn(),
    validateStakeholderConfiguration: vi.fn(),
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
