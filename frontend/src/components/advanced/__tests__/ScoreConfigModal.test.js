// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import ScoreConfigModal from '../ScoreConfigModal.vue';
import { DEFAULT_SCORE_WEIGHTS } from '../../../constants/scoreConfig.js';

let wrapper;
function open(props = {}) {
    wrapper = mount(ScoreConfigModal, {
        props: { weights: { ...DEFAULT_SCORE_WEIGHTS }, ...props },
        global: { stubs: { teleport: true } },
        attachTo: document.body,
    });
    return wrapper;
}
function button(label) {
    return wrapper.findAll('button').find(item => item.text() === label);
}
afterEach(() => { wrapper?.unmount(); wrapper = undefined; });

describe('score settings modal', () => {
    it('shows six sliders and the default total and percentages', () => {
        open();
        expect(wrapper.findAll('input[type="range"]')).toHaveLength(6);
        expect(wrapper.get('.score-total').text()).toContain('33');
        expect(wrapper.findAll('.score-share').map(item => item.text())).toEqual(['6.1%', '30.3%', '3.0%', '45.5%', '9.1%', '6.1%']);
    });
    it('edits a draft and emits a copy only when saved', async () => {
        const weights = { ...DEFAULT_SCORE_WEIGHTS };
        open({ weights });
        await wrapper.get('input[aria-label="Energy"]').setValue('20');
        expect(weights.energy).toBe(15);
        expect(wrapper.emitted('save')).toBeUndefined();
        expect(wrapper.get('.score-total').text()).toContain('38');
        await button('Save settings').trigger('click');
        expect(wrapper.emitted('save')[0][0]).toEqual({ ...weights, energy: 20 });
    });
    it('resets the draft to defaults', async () => {
        open({ weights: { ...DEFAULT_SCORE_WEIGHTS, energy: 20 } });
        await button('Reset defaults').trigger('click');
        expect(wrapper.get('input[aria-label="Energy"]').element.value).toBe('15');
        expect(wrapper.emitted('save')).toBeUndefined();
        await button('Save settings').trigger('click');
        expect(wrapper.emitted('save')[0][0]).toEqual(DEFAULT_SCORE_WEIGHTS);
    });
    it('blocks saving all zero weights', async () => {
        open();

        const categories = [
            'Environment',
            'Economic',
            'Social',
            'Energy',
            'Safety',
            'Maintenance',
        ];

        for (const category of categories) {
            await wrapper
                .get(`input[aria-label="${category}"]`)
                .setValue('0');
        }

        expect(wrapper.get('.score-total').text())
            .toBe('Total weight0');

        expect(wrapper.get('[role="alert"]').text())
            .toContain('At least one weight');

        expect(button('Save settings').element.disabled)
            .toBe(true);

        expect(wrapper.emitted('save')).toBeUndefined();
    });
    it('closes without saving draft changes', async () => {
        const weights = { ...DEFAULT_SCORE_WEIGHTS };
        open({ weights });
        await wrapper.get('input[aria-label="Energy"]').setValue('20');
        await wrapper.get('button[aria-label="Close score settings"]').trigger('click');
        expect(wrapper.emitted('close')).toHaveLength(1);
        expect(wrapper.emitted('save')).toBeUndefined();
        expect(weights.energy).toBe(15);
    });
    it('locks controls and unlocks them when the simulation stops', async () => {
        open({ locked: true });
        expect(wrapper.findAll('input[type="range"]').every(item => item.element.disabled)).toBe(true);
        expect(button('Reset defaults').element.disabled).toBe(true);
        expect(button('Save settings').element.disabled).toBe(true);
        expect(wrapper.get('[role="status"]').text()).toContain('locked');
        await wrapper.setProps({ locked: false });
        expect(wrapper.findAll('input[type="range"]').every(item => !item.element.disabled)).toBe(true);
        expect(button('Save settings').element.disabled).toBe(false);
    });
});
