<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue';
import AssessmentPicker from './AssessmentPicker.vue';
import StakeholderComparison from './StakeholderComparison.vue';
import StakeholderAssessmentDetail from './StakeholderAssessmentDetail.vue';
import { fetchStakeholderCatalogue } from '../../logic/stakeholder/stakeholderConfigApi.js';
import { fetchSavedRuns } from '../../logic/stakeholder/runHistoryApi.js';
import { stakeholderResultLabels } from '../../constants/stakeholderResultLabels.js';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';

const props = defineProps({ language: { type: String, default: 'nl' } });
const labels = computed(() => stakeholderResultLabels(props.language));
const history = computed(() => runHistoryLabels(props.language));
const runs = ref([]);
const loading = ref(false);
const error = ref('');
const left = ref(null);
const right = ref(null);
const comparing = ref(false);
function setCompare(value) {
    comparing.value = value;
    if (!value) right.value = null;
}
let request = 0;
let catalogueRequest = 0;
const catalogue = ref(null);
const catalogueError = ref(false);
const catalogueLoading = ref(false);

async function loadCatalogue() {
    const current = ++catalogueRequest;
    catalogueLoading.value = true;
    catalogueError.value = false;
    catalogue.value = null;
    try {
        const data = await fetchStakeholderCatalogue();
        if (!Number.isInteger(data?.catalogueVersion) || !Array.isArray(data.indicators)
            || !Array.isArray(data.criteria)
            || !data.indicators.every(item => typeof item?.id === 'string' && typeof item.unit === 'string')
            || !data.criteria.every(item => typeof item?.id === 'string' && typeof item.label === 'string')) {
            throw new Error('Invalid catalogue.');
        }
        if (current === catalogueRequest) catalogue.value = data;
    } catch {
        if (current === catalogueRequest) catalogueError.value = true;
    } finally {
        if (current === catalogueRequest) catalogueLoading.value = false;
    }
}

async function refresh() {
    const current = ++request;
    loading.value = true;
    error.value = '';
    runs.value = [];
    left.value = null;
    right.value = null;
    try {
        const data = await fetchSavedRuns();
        if (!Array.isArray(data) || !data.every(item => typeof item?.runId === 'string' && item.runId)) {
            throw new Error('Invalid simulation history.');
        }
        if (current === request) runs.value = data;
    } catch (reason) {
        if (current === request) error.value = reason?.message || labels.value.listError;
    } finally {
        if (current === request) loading.value = false;
    }
}

onMounted(() => { refresh(); loadCatalogue(); });
onBeforeUnmount(() => { ++request; ++catalogueRequest; });
</script>

<template>
    <section class="results-panel" :aria-label="labels.title">
        <header class="results-header">
            <h3>{{ labels.title }}</h3>
            <button type="button" :disabled="loading" @click="refresh">{{ history.refresh }}</button>
        </header>
        <p class="intro">{{ labels.intro }}</p>
        <p v-if="catalogueLoading" role="status">{{ history.loading }} ({{ labels.catalogue }})</p>
        <div v-else-if="catalogueError" role="alert" class="error">
            {{ labels.catalogueError }} <button type="button" @click="loadCatalogue">{{ labels.retry }}</button>
        </div>
        <p v-if="loading" role="status">{{ history.loading }}</p>
        <p v-else-if="error" role="alert" class="error">{{ labels.listError }} {{ error }}</p>
        <p v-else-if="!runs.length">{{ labels.empty }}</p>
        <template v-else>
            <nav class="mode-buttons" :aria-label="labels.title">
                <button type="button" :aria-pressed="!comparing" @click="setCompare(false)">{{ labels.overview }}</button>
                <button type="button" :aria-pressed="comparing" @click="setCompare(true)">{{ labels.compare }}</button>
            </nav>
            <div class="assessment-grid" :class="{ comparing }">
                <section class="assessment-column">
                    <h4 v-if="comparing">{{ labels.assessment }} A</h4>
                    <AssessmentPicker :runs="runs" :language="language" id-prefix="result-a" @selection="left = $event" />
                </section>
                <section v-if="comparing" class="assessment-column">
                    <h4>{{ labels.assessment }} B</h4>
                    <AssessmentPicker :runs="runs" :language="language" id-prefix="result-b" :auto-select="false" @selection="right = $event" />
                </section>
            </div>
            <p v-if="comparing && (!left || !right)">{{ labels.pickTwo }}</p>
            <StakeholderComparison v-if="comparing && left && right" :left="left" :right="right" :language="language" :catalogue="catalogue" />
            <div class="assessment-grid" :class="{ comparing }">
                <section class="assessment-column">
                    <h4 v-if="comparing && left">{{ labels.assessment }} A</h4>
                    <StakeholderAssessmentDetail v-if="left" :selection="left" :language="language" :catalogue="catalogue" />
                </section>
                <section v-if="comparing && right" class="assessment-column">
                    <h4>{{ labels.assessment }} B</h4>
                    <StakeholderAssessmentDetail :selection="right" :language="language" :catalogue="catalogue" />
                </section>
            </div>
        </template>
    </section>
</template>

<style scoped>
.results-panel { display: grid; gap: 12px; padding: 20px 24px; color: #193043; }
.results-header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
h3 { font-weight: 700; font-size: 1.15rem; margin: 0; }
p { margin: 0; overflow-wrap: anywhere; }
.intro { color: #475569; font-size: .875rem; }
button { padding: 8px 12px; border-radius: 4px; border: 1px solid #b6c4d2; color: #07599e; background: white; }
button:disabled { opacity: .6; }
.error { color: #a12525; }
.mode-buttons { display: flex; flex-wrap: wrap; gap: 6px; }
.mode-buttons button[aria-pressed="true"] { background: #07599e; color: white; }
.assessment-grid { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; }
.assessment-grid.comparing { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.assessment-column { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.comparing .assessment-column { border: 1px solid #d5dce3; padding: 12px; border-radius: 6px; }
h4 { font-weight: 700; margin: 0; }
@media (max-width: 760px) { .assessment-grid.comparing { grid-template-columns: minmax(0, 1fr); } }
</style>
