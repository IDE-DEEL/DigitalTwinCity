<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue';
import AssessmentPicker from './AssessmentPicker.vue';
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
            || !Array.isArray(data.criteria)) throw new Error('Invalid catalogue.');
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
    try {
        const data = await fetchSavedRuns();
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
        <div v-if="catalogueError" role="alert" class="error">
            {{ labels.catalogueError }} <button type="button" @click="loadCatalogue">{{ labels.retry }}</button>
        </div>
        <p v-if="loading" role="status">{{ history.loading }}</p>
        <p v-else-if="error" role="alert" class="error">{{ labels.listError }} {{ error }}</p>
        <p v-else-if="!runs.length">{{ labels.empty }}</p>
        <template v-else>
            <AssessmentPicker :runs="runs" :language="language" id-prefix="result-a" @selection="left = $event" />
            <StakeholderAssessmentDetail v-if="left" :selection="left" :language="language" :catalogue="catalogue" />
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
</style>
