// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import StakeholderDefinitionTransfer from '../StakeholderDefinitionTransfer.vue';
import StakeholderAssessmentExport from '../StakeholderAssessmentExport.vue';
import { useStakeholderConfigStore } from '../../../stores/stakeholderConfigStore.js';
import { makeCatalogue } from '../../../logic/stakeholder/__tests__/fixtures/catalogue.js';
import { selection } from '../../../logic/stakeholder/__tests__/assessmentFixtures.js';
import { validateDefinitionFile } from '../../../logic/stakeholder/definitionImportApi.js';
import { downloadJson, MAX_DEFINITION_BYTES } from '../../../logic/stakeholder/definitionExchange.js';

vi.mock('../../../logic/stakeholder/definitionImportApi.js', () => ({ validateDefinitionFile: vi.fn() }));
vi.mock('../../../logic/stakeholder/definitionExchange.js', async importOriginal => ({
    ...await importOriginal(), downloadJson: vi.fn(),
}));

let wrapper, store, pinia, catalogue;
beforeEach(() => {
    vi.resetAllMocks();
    catalogue = makeCatalogue();
    pinia = createPinia();
    setActivePinia(pinia);
    store = useStakeholderConfigStore();
    store.initialize(catalogue);
});
afterEach(() => { wrapper?.unmount(); wrapper = undefined; });

function mountTransfer(props = {}) {
    wrapper = mount(StakeholderDefinitionTransfer, { props, global: { plugins: [pinia] } });
}
async function chooseFile(content = '{}') {
    const input = wrapper.get('[data-import-definition]');
    const file = new File([content], 'definition.json', { type: 'application/json' });
    Object.defineProperty(input.element, 'files', { value: [file], configurable: true });
    await input.trigger('change');
    await flushPromises();
}
async function confirmRole(id) {
    store.selectRole(id);
    for (const item of store.selectedDraft.criteria) store.updateCriterion(item.criterion, 'why', 'My original reason');
    expect(await store.confirmRole(async value => value)).toBe(true);
}
function incoming() {
    const definition = structuredClone(catalogue.roles[0].definition);
    definition.author = 'Zoë';
    definition.cohort = '2026–2027';
    definition.description = 'Custom role description';
    definition.criteria[0].weight = 85;
    definition.criteria[0].formula = 'scale(km_total, 20, 0)';
    definition.criteria[0].why = 'My imported reason';
    return definition;
}

describe('definition transfer', () => {
    it('exports only the confirmed definition with author and cohort', async () => {
        store.selectRole('mobility');
        mountTransfer();
        expect(wrapper.get('[data-export-definition]').element.disabled).toBe(true);
        await wrapper.get('[data-definition-author]').setValue('Zoë');
        await wrapper.get('[data-definition-cohort]').setValue('2026');
        await confirmRole('mobility');
        await flushPromises();
        await wrapper.get('[data-export-definition]').trigger('click');
        const [json, name] = downloadJson.mock.calls[0];
        expect(JSON.parse(json)).toEqual(store.getConfirmedDefinitions()[0]);
        expect(JSON.parse(json)).toMatchObject({ author: 'Zoë', cohort: '2026', schemaVersion: 1 });
        expect(name).toBe('stakeholder-definition-mobility.json');
        await wrapper.get('[data-definition-author]').setValue('New author');
        expect(wrapper.get('[data-export-definition]').element.disabled).toBe(true);
    });

    it('previews, cancels and explicitly replaces only the selected imported role', async () => {
        await confirmRole('mobility');
        await confirmRole('school_board');
        const original = store.getConfirmedDefinitions();
        const definition = incoming();
        validateDefinitionFile.mockResolvedValue(definition);
        mountTransfer();
        await chooseFile(JSON.stringify(definition));
        expect(wrapper.get('[data-import-preview]').text()).toContain('My imported reason');
        expect(wrapper.get('[data-import-preview]').text()).toContain('Zoë');
        expect(wrapper.get('[data-import-preview]').text()).toContain('vervangen');
        expect(store.getConfirmedDefinitions()).toEqual(original);
        expect(store.selectedRoleId).toBe('school_board');
        await wrapper.get('[data-import-cancel]').trigger('click');
        expect(wrapper.find('[data-import-preview]').exists()).toBe(false);
        expect(store.getConfirmedDefinitions()).toEqual(original);
        await chooseFile(JSON.stringify(definition));
        await wrapper.get('[data-import-apply]').trigger('click');
        expect(store.selectedRoleId).toBe('mobility');
        expect(store.selectedDraft).toEqual(definition);
        expect(store.getConfirmedDefinitions()).toEqual([definition, original[1]]);
        await wrapper.get('[data-export-definition]').trigger('click');
        expect(JSON.parse(downloadJson.mock.calls[0][0])).toEqual(definition);
        store.updateCriterion(definition.criteria[0].criterion, 'weight', 15);
        expect(definition.criteria[0].weight).toBe(85);
        expect(store.getConfirmedDefinitions()).toEqual([original[1]]);
        expect(await store.confirmRole(async value => value)).toBe(true);
        expect(store.getConfirmedDefinitions()[0]).toMatchObject({ author: 'Zoë', cohort: '2026–2027' });
    });

    it('preserves existing drafts after invalid, incompatible and oversized files', async () => {
        await confirmRole('mobility');
        const original = store.getConfirmedDefinitions();
        mountTransfer();
        validateDefinitionFile.mockRejectedValueOnce(new Error('Invalid JSON'));
        await chooseFile();
        expect(wrapper.get('[role="alert"]').text()).toContain('Invalid JSON');
        validateDefinitionFile.mockResolvedValueOnce({ ...incoming(), catalogueVersion: 2 });
        await chooseFile();
        expect(wrapper.get('[role="alert"]').text()).toContain('catalogus');
        await chooseFile('x'.repeat(MAX_DEFINITION_BYTES + 1));
        expect(wrapper.get('[role="alert"]').text()).toContain('64 KiB');
        expect(validateDefinitionFile).toHaveBeenCalledTimes(2);
        expect(wrapper.find('[data-import-preview]').exists()).toBe(false);
        expect(store.getConfirmedDefinitions()).toEqual(original);
        expect(store.selectedDraft).toEqual(original[0]);
    });

    it('discards delayed responses and cancels import when locked', async () => {
        let resolve;
        validateDefinitionFile.mockReturnValueOnce(new Promise(r => { resolve = r; }))
            .mockRejectedValueOnce(new Error('Second file rejected'));
        mountTransfer();
        await chooseFile();
        await chooseFile();
        resolve(incoming());
        await flushPromises();
        expect(wrapper.find('[data-import-preview]').exists()).toBe(false);
        expect(wrapper.get('[role="alert"]').text()).toContain('Second file rejected');
        validateDefinitionFile.mockResolvedValueOnce(incoming());
        await chooseFile();
        expect(wrapper.find('[data-import-preview]').exists()).toBe(true);
        await wrapper.setProps({ locked: true });
        expect(wrapper.find('[data-import-preview]').exists()).toBe(false);
        expect(wrapper.get('[data-import-definition]').element.disabled).toBe(true);
        expect(store.getConfirmedDefinitions()).toEqual([]);
    });

    it('exports a saved assessment without consulting the current stakeholder draft', async () => {
        const saved = selection();
        wrapper = mount(StakeholderAssessmentExport, { props: { selection: saved } });
        await confirmRole('mobility');
        store.updateMetadata('author', 'Changed current author');
        await wrapper.get('[data-export-assessment]').trigger('click');
        const [json, name] = downloadJson.mock.calls[0];
        expect(JSON.parse(json).assessment).toEqual(saved.assessment);
        expect(name).toBe('stakeholder-assessment-a-1.json');
        const invalid = structuredClone(saved);
        invalid.assessment.result.total = null;
        await wrapper.setProps({ selection: invalid });
        expect(wrapper.get('[data-export-assessment]').element.disabled).toBe(true);
    });
});
