<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { fetchSavedRun } from '../../logic/stakeholder/runHistoryApi.js';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';
import { stakeholderResultLabels, formatResultDate } from '../../constants/stakeholderResultLabels.js';

const props = defineProps({
    runs: { type: Array, required: true },
    language: { type: String, default: 'nl' },
    idPrefix: { type: String, required: true },
    autoSelect: { type: Boolean, default: true },
});
const emit = defineEmits(['selection']);
const labels = computed(() => stakeholderResultLabels(props.language));
const history = computed(() => runHistoryLabels(props.language));
const selectedRun = ref('');
const selectedIndex = ref('');
const run = ref(null);
const loading = ref(false);
const error = ref('');
let request = 0;

function selectAssessment(index) {
    selectedIndex.value = index;
    const assessment = index === '' ? null : run.value?.assessments[Number(index)];
    emit('selection', assessment ? { run: run.value, assessment } : null);
}

async function selectRun(id) {
    const current = ++request;
    selectedRun.value = id;
    selectedIndex.value = '';
    run.value = null;
    emit('selection', null);
    error.value = '';
    loading.value = Boolean(id);
    if (!id) return;
    try {
        const detail = await fetchSavedRun(id);
        if (current !== request) return;
        run.value = detail;
        if (detail.assessments.length) selectAssessment('0');
    } catch (reason) {
        if (current === request) error.value = reason?.message || labels.value.detailError;
    } finally {
        if (current === request) loading.value = false;
    }
}

onMounted(() => {
    if (props.autoSelect && props.runs.length) selectRun(props.runs[0].runId);
});
onBeforeUnmount(() => { ++request; });
</script>

<template>
    <div class="picker">
        <label :for="idPrefix + '-run'">{{ history.choose }}</label>
        <select :id="idPrefix + '-run'" :value="selectedRun" @change="selectRun($event.target.value)">
            <option value="">{{ history.select }}</option>
            <option v-for="item in runs" :key="item.runId" :value="item.runId">
                {{ item.scenario }} · {{ formatResultDate(item.endedAt, language) }} · {{ history.statuses[item.status] ?? item.status }} · {{ item.runId }}
            </option>
        </select>
        <p v-if="loading" role="status">{{ history.loading }}</p>
        <div v-else-if="error" role="alert" class="error">
            {{ labels.detailError }} {{ error }}
            <button type="button" @click="selectRun(selectedRun)">{{ labels.retry }}</button>
        </div>
        <template v-else-if="run">
            <label v-if="run.assessments.length" :for="idPrefix + '-assessment'">{{ history.chooseAssessment }}</label>
            <select v-if="run.assessments.length" :id="idPrefix + '-assessment'" :value="selectedIndex" @change="selectAssessment($event.target.value)">
                <option value="">{{ history.chooseAssessment }}</option>
                <option v-for="(item, index) in run.assessments" :key="index" :value="String(index)">
                    {{ item?.definition?.stakeholder ?? labels.unavailable }} · {{ formatResultDate(item?.createdAt, language) }} · {{ item?.assessmentId ?? labels.unavailable }}
                </option>
            </select>
            <p v-else>{{ labels.noAssessments }}</p>
        </template>
    </div>
</template>

<style scoped>
.picker { display: grid; gap: 6px; min-width: 0; }
label { font-size: .875rem; font-weight: 600; }
select { width: 100%; min-width: 0; padding: 8px; border: 1px solid #aebbc9; background: white; border-radius: 4px; }
p, .error { font-size: .875rem; margin: 0; overflow-wrap: anywhere; }
.error { color: #a12525; }
button { border: 1px solid #b6c4d2; border-radius: 4px; padding: 5px 8px; background: white; color: #07599e; }
</style>
