<script setup>
import { ref, computed, onBeforeUnmount } from 'vue';
import { useSimulationParameterStore, useSimulationStateStore, useLanguageStore, useSimulationWebSocketStore } from '../../stores';
import { SIMULATION_SPEED_OPTIONS, MAP_COLUMNS, MAP_ROWS, MIN_SPEED, MAX_SPEED } from '../../constants/constants.js';
import { useSimulationPageControls } from '../../composables/useSimulationPageControls.js';
import { useCarColors } from '../../composables/useCarColors.js';
import { getLaneLayerForSimulation } from '../../logic/service/laneService.js';
import { Slider, DropDown, RadioGroup, SimulationTable, WebSocketStatus, RoutePolyline, Car, BaseButton, BarChart, SimulationControls } from "../CustomComponents.js";
import { ControlPanel, SimulationDisplay, StatisticsModal, HouseLabelsOverlay, VisualizePanel, SimulationRunStats, TripScore, ScoreConfigModal, UsedScoreConfig } from '../AreaComponents.js';
import { devTileCoordinateOverlay, devLaneDebugOverlay, devHouseDetectionZonesOverlay, devRouteBuilder, devSensorDebugOverlay } from '../../development/DevtoolComponents.js';
import StakeholderConfigModal from '../stakeholder/StakeholderConfigModal.vue';
import SavedRunsModal from '../stakeholder/SavedRunsModal.vue';
import StakeholderResultsPanel from '../stakeholder/StakeholderResultsPanel.vue';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';
import { useStakeholderConfigStore } from '../../stores/stakeholderConfigStore.js';
import { stakeholderLabels } from '../../constants/stakeholderLabels.js';
import '../../assets/MainContent.css';

/*
    =====================
    Development mode flag
    =====================
*/
const isDevelopment = import.meta.env.DEV;

/*
    =====================
    Stores and composables
    =====================
*/
const paramStore = useSimulationParameterStore();
const stateStore = useSimulationStateStore();
const langStore = useLanguageStore();
const wsStore = useSimulationWebSocketStore();
const {
    demoEnabled, reconnectCooldown, isStatsModalOpen,
    allCarsHaveInactiveRoute, handleWebsocketReconnect,
    handleSimulationStart, handleSimulationStop,
    handleSimulationPauseToggle, handleStatsOpen, toggleDemo,
    exportDataAsCSV,
} = useSimulationPageControls({ paramStore, stateStore, wsStore });
const { getColorForCarAndRoute } = useCarColors();
const isScoreConfigOpen = ref(false);
const isStakeholderConfigOpen = ref(false);
const isSavedRunsOpen = ref(false);
const selectedRunId = ref('');
const returnToHistory = ref(false);
const stakeholderStore = useStakeholderConfigStore();
const confirmedDefinitions = computed(() => stakeholderStore.getConfirmedDefinitions());
function configureFromHistory() {
    isSavedRunsOpen.value = false;
    returnToHistory.value = true;
    isStakeholderConfigOpen.value = true;
}
function closeStakeholderSettings() {
    isStakeholderConfigOpen.value = false;
    if (returnToHistory.value) {
        returnToHistory.value = false;
        isSavedRunsOpen.value = true;
    }
}
onBeforeUnmount(() => stakeholderStore.clearSession());
const scoreConfigLocked = computed(() => stateStore.isStarting || stateStore.isSimulating || stateStore.isPaused || demoEnabled.value);
function saveScoreWeights(weights, advanced) {
    if (!scoreConfigLocked.value && paramStore.setScoreConfig(weights, advanced)) {
        isScoreConfigOpen.value = false;
    }
}
const MAX_PACKAGES = 25;
const MIN_PACKAGES = 1;
const lanes = computed(() => getLaneLayerForSimulation());

/*  
    =====================
    Developer tools
    =====================
*/
// Overlay for visualizing coordinates within tiles
const showDevTileCoordDebug = ref(false);

const toggleTileCoordDebug = () => {
    showDevTileCoordDebug.value = !showDevTileCoordDebug.value;
};

// Overlay for visualizing baked in lane coordinates
const showDevLaneDebug = ref(false);

const toggleLaneDebug = () => {
    showDevLaneDebug.value = !showDevLaneDebug.value;
};

// Overlay for visualizing house hitbox zones
const showDevHouseDetectionZones = ref(false);

const toggleHouseDetectionZones = () => {
    showDevHouseDetectionZones.value = !showDevHouseDetectionZones.value;
};

// Overlay tool for building new routes from within the frontend
const showDevRouteBuilder = ref(false);

const toggleRouteBuilder = () => {
    showDevRouteBuilder.value = !showDevRouteBuilder.value;
};

// Overlay for visualizing sensor positions
const showDevSensorDebug = ref(false);

const toggleSensorDebug = () => {
    showDevSensorDebug.value = !showDevSensorDebug.value;
};
</script>

<template>
  <!-- Main area -->
    <div class="main-content">

        <div v-if="isDevelopment" class="devtool-container">
            <!-- Developer tool buttons (only in development mode) -->
            <BaseButton :class="{ 'active': showDevLaneDebug }" id="devtool-button" @click="toggleLaneDebug">
                {{ showDevLaneDebug ? 'Hide lane overlay' : 'Show lane overlay' }}
            </BaseButton>

            <BaseButton :class="{ 'active': showDevTileCoordDebug }" id="devtool-button" @click="toggleTileCoordDebug">
                {{ showDevTileCoordDebug ? 'Hide tile coords overlay' : 'Show tile coords overlay' }}
            </BaseButton>

            <BaseButton :class="{ 'active': showDevRouteBuilder }" id="devtool-button" @click="toggleRouteBuilder">
                {{ showDevRouteBuilder ? 'Hide route builder' : 'Show route builder' }}
            </BaseButton>

            <BaseButton :class="{ 'active': showDevHouseDetectionZones }" id="devtool-button" @click="toggleHouseDetectionZones">
                {{ showDevHouseDetectionZones ? 'Hide house zones' : 'Show house zones' }}
            </BaseButton>

            <BaseButton :class="{ 'active': showDevSensorDebug }" id="devtool-button" @click="toggleSensorDebug">
                {{ showDevSensorDebug ? 'Hide sensor debug' : 'Show sensor debug' }}
            </BaseButton>
        </div>

            <!-- Visualize Panel -->
        <VisualizePanel class="visualize-panel" >
            <template #scores>
                <BarChart :scoreData="stateStore.tripScores"></BarChart>
            </template> 
        </VisualizePanel>

        <!-- Simulation area + Bottom bar -->
        <SimulationDisplay class="display-field">
            <!-- Devtool: coordinate picker -->
            <template #map-grid-overlays>
                <devTileCoordinateOverlay v-if="showDevTileCoordDebug"/>
            </template>

            <!-- Car sprites -->
            <template #car>
                <Car
                    v-for="car in stateStore.agentState"
                    :key="`car-${car.id}`"
                    :car="car"
                    :bodyColor="getColorForCarAndRoute(car.id)"
                    :cargoCount="car.packages_in_cargo.length"
                    :title="`Car ${car.id} - ${car.packages_in_cargo.length} packages`"
                    :factorX="MAP_COLUMNS"
                    :factorY="MAP_ROWS"
                    variant="simulation"
                />
            </template>

            <!-- SVG overlays -->
            <template #svg-overlays>
                <svg 
                    class="svg-defaults"
                    :viewBox="`0 0 ${MAP_COLUMNS} ${MAP_ROWS}`"
                    :preserveAspectRatio="`none`"
                >

                    <!-- Route polyline -->
                    <RoutePolyline
                        v-for="car in paramStore.selectedCarsWithRoutes"
                        :key="`route-${car.id}`"
                        :waypoints="car.routeWaypoints"
                        :stroke="getColorForCarAndRoute(car.id)"
                    />

                    <!-- Devtool: lane debug -->
                    <devLaneDebugOverlay v-if="showDevLaneDebug" :lanes="lanes"/>

                    <!-- Devtool: house detection zones -->
                    <devHouseDetectionZonesOverlay v-if="showDevHouseDetectionZones" :scenario="paramStore.scenario"/>

                    <!-- Devtool: sensor debug -->
                    <devSensorDebugOverlay v-if="showDevSensorDebug" :agents="stateStore.agentState"/>

                    <!-- House labels for packages -->
                    <HouseLabelsOverlay :houses="stateStore.housesWithLivePackageData"/>
                </svg>
            </template>

            <!-- Devtool: route builder -->
            <template #route-builder>
                <devRouteBuilder v-model:isActive="showDevRouteBuilder"/>
            </template>
        </SimulationDisplay>

        <!-- Control Panel -->
        <ControlPanel class="control-panel">
            <!-- WebSocket connection status -->
            <template #websocket-status>
                <WebSocketStatus 
                    :is-connected="wsStore.isConnected"
                    :reconnect-cooldown="reconnectCooldown"
                    @reconnect="handleWebsocketReconnect"
                ></WebSocketStatus>
            </template>

            <!-- Car speed and scenario controls -->
            <template #parameters>
                <Slider 
                    class="slider-area" 
                    :name="langStore.getLabel('parameters.carSpeed')"
                    :disabled="stateStore.isStarting || stateStore.isSimulating"
                    :min="MIN_SPEED"
                    :max="MAX_SPEED"
                    type="speed" 
                    v-model="paramStore.carTargetSpeed"
                ></Slider>
                <DropDown 
                    class="scenario-area" 
                    :name="langStore.getLabel('parameters.scenario')"
                    :disabled="stateStore.isStarting || stateStore.isSimulating"
                    type="scenario" 
                    :list="paramStore.scenarioOptions" 
                    v-model="paramStore.scenario"
                ></DropDown>
            </template>

            <!-- Car table -->
            <template #car-table>
                <SimulationTable 
                    v-model="paramStore.cars" 
                    :max-packages="MAX_PACKAGES" 
                    :min-packages="MIN_PACKAGES" 
                    :route-options="paramStore.routeOptions"
                    :name="langStore.getLabel('carTable.header')"
                    :live-agents="stateStore.agentState"
                    :disabled="stateStore.isStarting || stateStore.isSimulating"
                    :headers="[
                        langStore.getLabel('carTable.carId'),
                        langStore.getLabel('carTable.energy'),
                        langStore.getLabel('carTable.packages'),
                        langStore.getLabel('carTable.route'),
                        langStore.getLabel('carTable.routeVisibility')
                    ]"
                    @toggle-route-visibility="paramStore.toggleCarRouteVisibility"
                ></SimulationTable>
            </template>

            <template #simulation-speed>
                <RadioGroup 
                    class="radio-group-area" 
                    :name="langStore.getLabel('controls.simulationSpeed')" 
                    :list="SIMULATION_SPEED_OPTIONS" 
                    :disabled="stateStore.isStarting"
                    v-model="paramStore.simulationSpeed"
                ></RadioGroup>
            </template>

            <template #statistics-button>
                <BaseButton variant="statistics" @click="isScoreConfigOpen = true">
                    Score settings
                </BaseButton>
                <BaseButton variant="statistics" @click="isStakeholderConfigOpen = true">
                    {{ stakeholderLabels(langStore.currentLanguage).title }}
                </BaseButton>
                <BaseButton variant="statistics" @click="isSavedRunsOpen = true">
                    {{ runHistoryLabels(langStore.currentLanguage).title }}
                </BaseButton>
                <!-- <div class="stats-button-container"> -->
                    <BaseButton @click="handleStatsOpen" variant="statistics"> {{ langStore.getLabel('generalStats.title') }} </BaseButton>
                <!-- </div> -->
            </template>

            <!-- Simulation speed, start and stop controls + stats modal open button -->
            <template #simulation-controls>
                <SimulationControls
                    :isActive="stateStore.isSimulating"
                    :showResetButton="false"
                    :resetOnStart="true"
                    :isPaused="stateStore.isPaused"
                    :startDisabled="stateStore.isStarting || demoEnabled || stateStore.isSimulating || allCarsHaveInactiveRoute || !wsStore.isConnected"
                    :stopDisabled="!stateStore.isSimulating"
                    variant="simulation"
                    @start="handleSimulationStart"
                    @stop="handleSimulationStop"
                    @pause="handleSimulationPauseToggle"
                />
                <BaseButton
                    variant="statistics"
                    :disabled="stateStore.isStarting || !wsStore.isConnected || (!demoEnabled && stateStore.isSimulating)"
                    @click="toggleDemo"
>
                    {{ demoEnabled ? '■ Stop demo' : '▶ Start demo' }}
                </BaseButton>
            </template>
        </ControlPanel>

        <ScoreConfigModal
            v-if="isScoreConfigOpen"
            :weights="paramStore.scoreWeights"
            :advanced="paramStore.scoreAdvanced"
            :locked="scoreConfigLocked"
            @save="saveScoreWeights"
            @close="isScoreConfigOpen = false"
        />

        <StakeholderConfigModal
            v-if="isStakeholderConfigOpen"
            :language="langStore.currentLanguage"
            :locked="scoreConfigLocked"
            @close="closeStakeholderSettings"
        />

        <SavedRunsModal
            v-if="isSavedRunsOpen"
            v-model:selectedRunId="selectedRunId"
            :definitions="confirmedDefinitions"
            @configure="configureFromHistory"
            :language="langStore.currentLanguage"
            @close="isSavedRunsOpen = false"
        />

        <!-- Stats Modal -->
        <StatisticsModal
            :isOpen="isStatsModalOpen"
            :title="langStore.getLabel('simStats.title')"
            @close="isStatsModalOpen = false"
        >
            <template #concerns-statistics>
                <TripScore :scores="stateStore.tripScores" :score-config="stateStore.usedScoreConfig" :disabled="!stateStore.hasSimulated"/>
                <UsedScoreConfig :config="stateStore.usedScoreConfig" />
            </template>
            <template #run-statistics>
                <SimulationRunStats
                    :simulationStats="stateStore.simulationStats"
                    :exportDataAsCSV="exportDataAsCSV"
                />
            </template>
            <template #stakeholder-results>
                <StakeholderResultsPanel :language="langStore.currentLanguage" />
            </template>
        </StatisticsModal>
       
    </div>
</template>

<style scoped>
.devtool-container {
  position: absolute;
  top: 2.5%;
  left: 21%;
  transform: translateX(-50%);
  z-index: 40;
  display: flex;
  gap: 10px;
  align-items: center;
}

#devtool-button {
    font-size: var(--text-sm);
    padding: 5px;
    background: var(--color-primary-blue);
    border: black 2px solid;
}

#devtool-button:hover {
    background: var(--color-primary-blue-hover);
}

#devtool-button.active {
    background: var(--color-button-active);
}
</style>