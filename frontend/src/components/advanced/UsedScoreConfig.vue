<script setup>
import { computed } from 'vue';
import { SCORE_CATEGORIES } from '../../constants/scoreConfig.js';

const props = defineProps({
    config: { type: Object, default: null },
});

const advancedFields = [
    ['co2EmissionDivisor', 'CO₂ emission divisor'],
    ['profitWeight', 'Profit weight'],
    ['budgetWeight', 'Budget weight'],
    ['wrongWayPenalty', 'Lane departure penalty (points)'],
    ['idleTimeReferenceSec', 'Idle time reference (seconds)'],
    ['maxIdleTimePenalty', 'Maximum idle penalty (points)'],
    ['speedWearFactor', 'Speed wear factor'],
    ['speedWeight', 'Speed weight'],
    ['pidWearWeight', 'PID wear weight'],
];

const fixedFields = [
    ['rushPenalty', 'Rush-hour penalty (points)'],
    ['pidCrashFactor', 'PID crash factor'],
    ['maxPidCrashPenalty', 'Maximum PID crash penalty (points)'],
    ['routeReferenceKm', 'Route reference (km)'],
    ['environmentMaxRoutePenalty', 'Maximum environment route penalty (points)'],
    ['economicMaxRoutePenalty', 'Maximum economic route penalty (points)'],
    ['energyMaxRoutePenalty', 'Maximum energy route penalty (points)'],
    ['maintenanceMaxRoutePenalty', 'Maximum maintenance route penalty (points)'],
];

const totalWeight = computed(() => {
    const values = SCORE_CATEGORIES.map(key => props.config?.weights?.[key]);
    return values.every(Number.isFinite) ? values.reduce((sum, value) => sum + value, 0) : 0;
});

function formatValue(value) {
    return Number.isFinite(value) ? String(value) : '—';
}

function weightShare(key) {
    const weight = props.config?.weights?.[key];
    return totalWeight.value > 0 && Number.isFinite(weight)
        ? `${(weight / totalWeight.value * 100).toFixed(1)}%`
        : '—';
}
</script>

<template>
    <div class="used-config-wrapper">
        <details class="used-config">
            <summary>Used score configuration</summary>
            <p v-if="!config" class="config-note">
                No score configuration was reported for this simulation result.
            </p>
            <template v-else>
                <p class="config-note">
                    These are the settings reported by the backend for this run, not the settings for the next run.
                    Scores calculated with different settings may not be directly comparable.
                </p>
                <h4>Category weights</h4>
                <table class="config-table">
                    <thead>
                        <tr>
                            <th scope="col">Category</th>
                            <th scope="col">Weight</th>
                            <th scope="col">Share</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr v-for="category in SCORE_CATEGORIES" :key="category">
                            <th scope="row" class="category-name">{{ category }}</th>
                            <td>{{ formatValue(config.weights?.[category]) }}</td>
                            <td>{{ weightShare(category) }}</td>
                        </tr>
                    </tbody>
                </table>

                <h4>Advanced settings</h4>
                <dl class="config-values">
                    <div v-for="[key, label] in advancedFields" :key="key">
                        <dt>{{ label }}</dt>
                        <dd>{{ formatValue(config.advanced?.[key]) }}</dd>
                    </div>
                </dl>

                <details v-if="config.fixed" class="fixed-config">
                    <summary>Fixed calculation settings</summary>
                    <p class="config-note">
                        These are not editable in the dashboard. Some only affect scoring when the corresponding feature is active.
                    </p>
                    <dl class="config-values">
                        <div v-for="[key, label] in fixedFields" :key="key">
                            <dt>{{ label }}</dt>
                            <dd>{{ formatValue(config.fixed[key]) }}</dd>
                        </div>
                    </dl>
                </details>
            </template>
        </details>
    </div>
</template>

<style scoped>
.used-config-wrapper {
    padding: 0 clamp(16px, 7vw, 48px) 24px;
}
.used-config {
    border: 1px solid #93c5fd;
    border-radius: var(--rounded-sm);
    background: #eff6ff;
    padding: 12px 16px;
    color: #1f2937;
    font-size: 0.875rem;
}
summary {
    cursor: pointer;
    font-weight: 600;
    font-size: 1rem;
}
.config-note {
    margin: 8px 0 12px;
    color: #4b5563;
    line-height: 1.5;
}
h4 {
    margin: 16px 0 6px;
    font-weight: 600;
}
.config-table {
    width: 100%;
    border-collapse: collapse;
}
.config-table th, .config-table td {
    border-bottom: 1px solid #cbd5e1;
    padding: 6px 4px;
    text-align: right;
}
.config-table th:first-child {
    text-align: left;
}
.category-name {
    text-transform: capitalize;
    font-weight: normal;
}
.config-values > div {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    padding: 6px 4px;
    border-bottom: 1px solid #cbd5e1;
}
.config-values dd, .config-table td {
    font-variant-numeric: tabular-nums;
    text-align: right;
}
.fixed-config {
    margin-top: 16px;
}
</style>
