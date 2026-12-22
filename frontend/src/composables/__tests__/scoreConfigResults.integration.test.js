// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { defineComponent, h, nextTick } from 'vue';
import { mount } from '@vue/test-utils';
import { useDigitalSimulation } from '../useDigitalSimulation.js';
import { useSimulationParameterStore, useSimulationStateStore } from '../../stores/index.js';
import UsedScoreConfig from '../../components/advanced/UsedScoreConfig.vue';
import { buildTripScoreCsv } from '../../logic/utils/scoreCsv.js';
import { DEFAULT_SCORE_WEIGHTS, DEFAULT_SCORE_ADVANCED } from '../../constants/scoreConfig.js';

vi.mock('vue-toastification', () => ({ useToast: () => ({ error: vi.fn(), info: vi.fn() }) }));

let socket;
let wrapper;
let api;
let state;
let params;

class FakeWebSocket {
    static OPEN = 1;

    constructor() {
        socket = this;
        this.readyState = 0;
        this.messages = [];
    }

    open() {
        this.readyState = FakeWebSocket.OPEN;
        this.onopen?.();
    }

    send(message) {
        this.messages.push(JSON.parse(message));
    }

    receive(command, result) {
        this.onmessage?.({ data: JSON.stringify({ command, result }) });
    }

    exportResponse(data) {
        this.onmessage?.({ data: JSON.stringify({ command: 'export_data', status: 'success', data }) });
    }

    close() {
        this.readyState = 3;
        this.onclose?.();
    }
}

function defaultConfig() {
    return {
        weights: { ...DEFAULT_SCORE_WEIGHTS },
        advanced: { ...DEFAULT_SCORE_ADVANCED },
        fixed: { rushPenalty: 0 },
    };
}

function customConfig() {
    const config = defaultConfig();
    config.weights.environment = 0;
    config.weights.safety = 20;
    config.advanced.wrongWayPenalty = 70;
    return config;
}

function result(config, total = 72.5, step = 1) {
    return { step, agents: [], houses: [], trip_scores: { total }, score_config: config };
}

function concernCsv() {
    return buildTripScoreCsv(state.tripScores, key => key.slice('tripStats.'.length), state.usedScoreConfig);
}

beforeEach(() => {
    vi.stubGlobal('WebSocket', FakeWebSocket);
    const pinia = createPinia();
    setActivePinia(pinia);
    wrapper = mount(defineComponent({
        setup() {
            params = useSimulationParameterStore();
            state = useSimulationStateStore();
            api = useDigitalSimulation();
            return () => h(UsedScoreConfig, { config: state.usedScoreConfig });
        },
    }), { global: { plugins: [pinia] } });
    socket.open();
});

afterEach(() => {
    wrapper?.unmount();
    vi.unstubAllGlobals();
});

describe('score configuration result flow', () => {
    it('uses the acknowledged configuration for the overview and both exports across runs', async () => {
        const first = customConfig();
        expect(params.setScoreConfig(first.weights, first.advanced)).toBe(true);
        expect(api.startSimulation()).toBe(true);
        expect(state.usedScoreConfig).toBeNull();
        expect(socket.messages.at(-1).parameters.scoreConfig).toEqual({
            weights: first.weights, advanced: first.advanced,
        });

        socket.receive('simulation_started', result(first, 0, 0));
        socket.receive('simulation_update', result(first, 65));
        api.stopSimulation();
        socket.receive('simulation_stopped', result(first, 72.5));
        await nextTick();
        expect(state.usedScoreConfig).toEqual(first);
        expect(state.tripScores.total).toBe(72.5);
        expect(wrapper.findAll('tbody tr')[4].findAll('td')[0].text()).toBe('20');
        expect(wrapper.text()).toContain('70');

        const firstConcerns = concernCsv();
        expect(firstConcerns).toContain('total,72.5');
        expect(firstConcerns).toContain('score_weight_safety,20');
        expect(firstConcerns).toContain('score_advanced_wrongWayPenalty,70');

        const firstExport = api.exportDataAsCSV();
        const firstSimulation = 'Step,AgentID,score_weight_safety\n1,1,20\n';
        socket.exportResponse(firstSimulation);
        expect(await firstExport).toBe(firstSimulation);

        const second = defaultConfig();
        expect(params.setScoreConfig(second.weights, second.advanced)).toBe(true);
        await nextTick();
        expect(state.usedScoreConfig).toEqual(first);
        expect(concernCsv()).toBe(firstConcerns);
        expect(await api.exportDataAsCSV()).toBe(firstSimulation);

        expect(api.startSimulation()).toBe(true);
        expect(state.usedScoreConfig).toEqual(first);
        socket.receive('simulation_started', result(second, 0, 0));
        socket.receive('simulation_ended', result(second, 90));
        await nextTick();
        expect(state.usedScoreConfig).toEqual(second);
        expect(state.tripScores.total).toBe(90);
        expect(concernCsv()).toContain('score_weight_safety,3');
        expect(wrapper.findAll('tbody tr')[4].findAll('td')[0].text()).toBe('3');

        // Both runs ended at step 1, but the second must request its own CSV.
        const secondExport = api.exportDataAsCSV();
        expect(socket.messages.at(-1).command).toBe('export_data');
        const secondSimulation = 'Step,AgentID,score_weight_safety\n1,1,3\n';
        socket.exportResponse(secondSimulation);
        expect(await secondExport).toBe(secondSimulation);
        expect(firstConcerns).toContain('score_weight_safety,20');
    });

    it('preserves the displayed result when a new start is rejected', async () => {
        const first = customConfig();
        api.startSimulation();
        socket.receive('simulation_started', result(first, 0, 0));
        socket.receive('simulation_ended', result(first));
        expect(api.startSimulation()).toBe(true);
        socket.receive('error', { type: 'validation_error', request: 'start', message: 'Invalid score settings' });
        await nextTick();
        expect(state.isStarting).toBe(false);
        expect(state.usedScoreConfig).toEqual(first);
        expect(concernCsv()).toContain('score_weight_safety,20');
    });
});
