import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { nextTick } from 'vue';
import { useSimulationStateStore } from '../simulationStateStore';
import { useSimulationParameterStore } from '../simulationParameterStore';
import { useSimulationWebSocketStore } from '../simulationWebSocketStore';

beforeEach(() => {
  // Provide browser APIs required by the language store in the Node test environment.
  const storage = new Map();
  vi.stubGlobal('localStorage', {
    getItem: vi.fn((key) => storage.get(key) ?? null),
    setItem: vi.fn((key, value) => storage.set(key, String(value))),
    removeItem: vi.fn((key) => storage.delete(key)),
    clear: vi.fn(() => storage.clear()),
  });
  vi.stubGlobal('document', { documentElement: { lang: 'nl' } });
  setActivePinia(createPinia());
});

describe('simulation state regression tests', () => {
  it('starts a simulation and records that it has run', () => {
    const store = useSimulationStateStore();
    store.handleSimulationStarted();
    expect(store.isSimulating).toBe(true);
    expect(store.hasSimulated).toBe(true);
  });

  it('ends a simulation and clears the pause flag', () => {
    const store = useSimulationStateStore();
    store.handleSimulationStarted();
    store.isPaused = true;
    store.handleSimulationEnded();
    expect(store.isSimulating).toBe(false);
    expect(store.isPaused).toBe(false);
  });

  it('resets all live simulation data and the pause flag', () => {
    const store = useSimulationStateStore();
    store.handleSimulationStarted();
    store.isPaused = true;
    store.updateSimulationState({ agents: [{ id: 1 }], houses: [{ id: 2 }], step: 15 });
    store.resetSimulationState();
    expect(store.agentState).toEqual([]);
    expect(store.houseState).toEqual([]);
    expect(store.currentStep).toBe(0);
    expect(store.isSimulating).toBe(false);
    expect(store.isPaused).toBe(false);
  });

  it('ignores connection loss when no simulation is running', () => {
    const store = useSimulationStateStore();
    store.hasSimulated = true;
    store.handleConnectionLost();
    expect(store.hasSimulated).toBe(true);
  });

  it('resets running simulation and history on connection loss', () => {
    const store = useSimulationStateStore();
    store.handleSimulationStarted();
    store.isPaused = true;
    store.handleConnectionLost();
    expect(store.isSimulating).toBe(false);
    expect(store.isPaused).toBe(false);
    expect(store.hasSimulated).toBe(false);
  });

  it('uses default values when update fields are absent', () => {
    const store = useSimulationStateStore();
    store.updateSimulationState({});
    expect(store.agentState).toEqual([]);
    expect(store.houseState).toEqual([]);
    expect(store.currentStep).toBe(0);
    expect(store.tripScores.total).toBe(0);
  });

  it('updates the latest simulation payload', () => {
    const store = useSimulationStateStore();
    store.updateSimulationState({ agents: [{ id: 3 }], houses: [{ id: 4 }], step: 7, trip_scores: { total: 8 } });
    expect(store.agentState).toEqual([{ id: 3 }]);
    expect(store.houseState).toEqual([{ id: 4 }]);
    expect(store.currentStep).toBe(7);
    expect(store.tripScores.total).toBe(8);
  });

  it('resets when the scenario changes', async () => {
    const store = useSimulationStateStore();
    const parameters = useSimulationParameterStore();
    store.handleSimulationStarted();
    parameters.setScenario('regression-test-scenario');
    await nextTick();
    expect(store.isSimulating).toBe(false);
  });

  it('resets when a car route changes', async () => {
    const store = useSimulationStateStore();
    const parameters = useSimulationParameterStore();
    store.handleSimulationStarted();
    parameters.cars[0].routeName = 'regression-test-route';
    await nextTick();
    expect(store.isSimulating).toBe(false);
  });

  it('resets a running simulation when the WebSocket disconnects', async () => {
    const ws = useSimulationWebSocketStore();
    const store = useSimulationStateStore();
    ws.isConnected = true;
    await nextTick();
    store.handleSimulationStarted();
    store.isPaused = true;
    ws.isConnected = false;
    await nextTick();
    expect(store.isSimulating).toBe(false);
    expect(store.isPaused).toBe(false);
  });
});

describe('used score configuration', () => {
  const makeConfig = () => ({
    weights: { environment: 2, economic: 10, social: 1, energy: 15, safety: 3, maintenance: 2 },
    advanced: { co2EmissionDivisor: 3, profitWeight: 0.6, budgetWeight: 0.4,
      wrongWayPenalty: 30, idleTimeReferenceSec: 120, maxIdleTimePenalty: 20,
      speedWearFactor: 0.6, speedWeight: 0.5, pidWearWeight: 0.5 },
    fixed: { rushPenalty: 0 },
  });

  it('stores the backend configuration independently of the payload and next-run settings', async () => {
    const store = useSimulationStateStore();
    const parameters = useSimulationParameterStore();
    const config = makeConfig();
    config.weights.environment = 9;
    store.updateSimulationState({ score_config: config });
    config.weights.environment = 5;
    config.advanced.wrongWayPenalty = 2;
    config.fixed.rushPenalty = 10;
    parameters.setScoreConfig({ ...makeConfig().weights, environment: 20 }, makeConfig().advanced);
    await nextTick();
    expect(store.usedScoreConfig.weights.environment).toBe(9);
    expect(store.usedScoreConfig.advanced.wrongWayPenalty).toBe(30);
    expect(store.usedScoreConfig.fixed.rushPenalty).toBe(0);
  });

  it('keeps the snapshot across pause, partial updates and stopping', () => {
    const store = useSimulationStateStore();
    const config = makeConfig();
    store.handleSimulationStarted();
    store.updateSimulationState({ score_config: config });
    store.isPaused = true;
    store.updateSimulationState({ step: 4 });
    store.handleSimulationEnded();
    expect(store.usedScoreConfig).toEqual(config);
  });

  it('clears the previous snapshot on reset and accepts the next run configuration', () => {
    const store = useSimulationStateStore();
    store.updateSimulationState({ score_config: makeConfig() });
    store.resetSimulationState();
    expect(store.usedScoreConfig).toBeNull();
    store.updateSimulationState({ step: 0 });
    expect(store.usedScoreConfig).toBeNull();
    const config = makeConfig();
    config.weights.safety = 20;
    store.updateSimulationState({ score_config: config });
    expect(store.usedScoreConfig).toEqual(config);
  });

  it('does not make up default settings when the backend provides none', () => {
    const store = useSimulationStateStore();
    store.updateSimulationState({ trip_scores: { total: 40 } });
    expect(store.usedScoreConfig).toBeNull();
    store.updateSimulationState({ score_config: null });
    expect(store.usedScoreConfig).toBeNull();
  });
});

describe('CSV cache lifecycle', () => {
  it('clears the public export cache and changes the run version on reset', () => {
    const store = useSimulationStateStore();
    const previousVersion = store.csvRunVersion;
    store.cachedCsvData = 'old-run-csv';
    store.cachedCsvStep = 12;
    store.resetSimulationState();
    expect(store.cachedCsvData).toBeNull();
    expect(store.cachedCsvStep).toBeNull();
    expect(store.csvRunVersion).toBe(previousVersion + 1);
  });
});
