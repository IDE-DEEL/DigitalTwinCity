// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import UsedScoreConfig from '../UsedScoreConfig.vue';

const config = {
    weights: { environment: 0, economic: 10, social: 0, energy: 0, safety: 10, maintenance: 0 },
    advanced: {
        co2EmissionDivisor: 3, profitWeight: 0.6, budgetWeight: 0.4,
        wrongWayPenalty: 70, idleTimeReferenceSec: 120, maxIdleTimePenalty: 20,
        speedWearFactor: 0.6, speedWeight: 0.5, pidWearWeight: 0.5,
    },
    fixed: { rushPenalty: 0 },
};

describe('used score configuration overview', () => {
    it('shows all six weights and normalized shares, including zero values', () => {
        const wrapper = mount(UsedScoreConfig, { props: { config } });
        const rows = wrapper.findAll('tbody tr');
        expect(rows).toHaveLength(6);
        expect(rows[0].text()).toContain('environment');
        expect(rows[0].findAll('td').map(cell => cell.text())).toEqual(['0', '0.0%']);
        expect(rows[1].findAll('td').map(cell => cell.text())).toEqual(['10', '50.0%']);
        expect(rows[4].findAll('td').map(cell => cell.text())).toEqual(['10', '50.0%']);
        wrapper.unmount();
    });

    it('shows advanced and fixed settings without editable controls', () => {
        const wrapper = mount(UsedScoreConfig, { props: { config } });
        expect(wrapper.findAll('.config-values')[0].findAll('dt')).toHaveLength(9);
        expect(wrapper.text()).toContain('Lane departure penalty (points)');
        expect(wrapper.text()).toContain('70');
        expect(wrapper.text()).toContain('Fixed calculation settings');
        expect(wrapper.findAll('input, select, textarea')).toHaveLength(0);
        wrapper.unmount();
    });

    it('reports missing configuration instead of displaying invented defaults', () => {
        const wrapper = mount(UsedScoreConfig);
        expect(wrapper.text()).toContain('No score configuration was reported');
        expect(wrapper.find('table').exists()).toBe(false);
        wrapper.unmount();
    });

    it('updates when another result is shown', async () => {
        const wrapper = mount(UsedScoreConfig, { props: { config } });
        await wrapper.setProps({
            config: { ...config, weights: { ...config.weights, safety: 0 } },
        });
        expect(wrapper.findAll('tbody tr')[1].findAll('td')[1].text()).toBe('100.0%');
        wrapper.unmount();
    });
});
