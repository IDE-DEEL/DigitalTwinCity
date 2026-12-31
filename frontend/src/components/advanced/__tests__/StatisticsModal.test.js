// @vitest-environment jsdom
import { expect, it, vi } from 'vitest';
import { mount } from '@vue/test-utils';
import StatisticsModal from '../StatisticsModal.vue';

vi.mock('../../../stores/index.js', () => ({
    useLanguageStore: () => ({ currentLanguage: 'nl', getLabel: key => key }),
}));
vi.mock('../../CustomComponents.js', () => ({
    BaseButton: { template: '<button><slot /></button>' },
}));

it('keeps legacy content available when switching to and from stakeholder results', async () => {
    const wrapper = mount(StatisticsModal, {
        attachTo: document.body,
        props: { isOpen: true },
        slots: {
            'concerns-statistics': '<div data-legacy>Legacy scores</div>',
            'run-statistics': '<div data-run>Run statistics and export</div>',
            'stakeholder-results': '<div data-stakeholders>Saved results</div>',
        },
    });
    expect(wrapper.get('[data-legacy]').isVisible()).toBe(true);
    expect(wrapper.find('[data-stakeholders]').exists()).toBe(false);
    await wrapper.get('.result-tabs button:nth-child(2)').trigger('click');
    expect(wrapper.get('[data-stakeholders]').isVisible()).toBe(true);
    // v-show hides the slot container, not the slot element itself.
    const legacyContainer = wrapper.get('[data-legacy]').element.parentElement;
    expect(legacyContainer.style.display).toBe('none');
    expect(wrapper.get('[data-run]').exists()).toBe(true);
    expect(wrapper.get('[data-run]').element.parentElement).toBe(legacyContainer);
    await wrapper.get('.result-tabs button:nth-child(1)').trigger('click');
    expect(legacyContainer.style.display).not.toBe('none');
    expect(wrapper.get('[data-run]').isVisible()).toBe(true);
    await wrapper.get('.result-tabs button:nth-child(2)').trigger('click');
    await wrapper.setProps({ isOpen: false });
    await wrapper.setProps({ isOpen: true });
    expect(wrapper.get('[data-legacy]').isVisible()).toBe(true);
    wrapper.unmount();
});

it('does not add stakeholder controls to the Digital Twin statistics modal', () => {
    const wrapper = mount(StatisticsModal, {
        attachTo: document.body,
        props: { isOpen: true },
        slots: { 'concerns-statistics': '<div data-legacy>Legacy scores</div>' },
    });
    expect(wrapper.find('.result-tabs').exists()).toBe(false);
    expect(wrapper.get('[data-legacy]').isVisible()).toBe(true);
    wrapper.unmount();
});
