<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import SavedAssessmentPanel from './SavedAssessmentPanel.vue';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';
import { fetchSavedRuns, fetchSavedRun } from '../../logic/stakeholder/runHistoryApi.js';

const props = defineProps({
    language: { type: String, default: 'nl' },
    selectedRunId: { type: String, default: '' },
    definitions: { type: Array, default: () => [] },
});
const emit = defineEmits(['close', 'update:selectedRunId', 'configure']);
const labels = computed(() => runHistoryLabels(props.language));
const runs = ref([]);
const run = ref(null);
const selectedId = ref(props.selectedRunId);
const loading = ref(false);
const detailLoading = ref(false);
const assessmentPending = ref(false);
const error = ref('');
const dialog = ref(null);
let previousFocus;
let listRequest = 0;
let detailRequest = 0;
let disposed = false;

function date(value) {
    return new Date(value).toLocaleString(props.language === 'nl' ? 'nl-NL' : 'en-GB');
}

async function selectRun(id) {
    if (assessmentPending.value) return;
    const request = ++detailRequest;
    selectedId.value = id;
    emit('update:selectedRunId', id);
    run.value = null;
    error.value = '';
    detailLoading.value = Boolean(id);
    if (!id) return;
    try {
        const data = await fetchSavedRun(id);
        if (!disposed && request === detailRequest) run.value = data;
    } catch (reason) {
        if (!disposed && request === detailRequest) error.value = reason.message;
    } finally {
        if (!disposed && request === detailRequest) detailLoading.value = false;
    }
}

async function refresh() {
    if (assessmentPending.value) return;
    const request = ++listRequest;
    ++detailRequest;
    loading.value = true;
    detailLoading.value = false;
    error.value = '';
    runs.value = [];
    run.value = null;
    try {
        const data = await fetchSavedRuns();
        if (disposed || request !== listRequest) return;
        runs.value = data;
        const id = data.some(item => item.runId === selectedId.value)
            ? selectedId.value : data[0]?.runId ?? '';
        await selectRun(id);
    } catch (reason) {
        if (!disposed && request === listRequest) error.value = reason.message;
    } finally {
        if (!disposed && request === listRequest) loading.value = false;
    }
}

function appendAssessment(assessment) {
    if (run.value?.runId === assessment.runId
        && !run.value.assessments.some(item => item.assessmentId === assessment.assessmentId)) {
        run.value = { ...run.value, assessments: [assessment, ...run.value.assessments] };
    }
}

function handleKey(event) {
    if (event.key === 'Escape') {
        event.preventDefault();
        emit('close');
    } else if (event.key === 'Tab') {
        const controls = [...dialog.value.querySelectorAll('button:not(:disabled), select:not(:disabled), summary')]
            .filter(element => {
                const closed = element.closest('details:not([open])');
                return !closed || element === closed.querySelector('summary');
            });
        const first = controls[0], last = controls.at(-1);
        if (!first) return;
        if (event.shiftKey && (document.activeElement === first || document.activeElement === dialog.value)) {
            event.preventDefault();
            last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
        }
    }
}

onMounted(() => {
    previousFocus = document.activeElement;
    dialog.value.focus();
    refresh();
});
onBeforeUnmount(() => {
    disposed = true;
    previousFocus?.focus();
});
</script>

<template>
    <Teleport to="body">
        <div class="history-overlay" @click.self="emit('close')">
            <section ref="dialog" class="history-dialog" role="dialog" aria-modal="true"
                aria-labelledby="history-title" tabindex="-1" @keydown="handleKey">
                <header class="history-header">
                    <div>
                        <h2 id="history-title">{{ labels.title }}</h2>
                        <p>{{ labels.intro }}</p>
                    </div>
                    <BaseButton variant="x" :aria-label="labels.close" @click="emit('close')">×</BaseButton>
                </header>
                <div class="history-body">
                    <div class="history-toolbar">
                        <label for="saved-run">{{ labels.choose }}</label>
                        <BaseButton :disabled="loading || detailLoading || assessmentPending" @click="refresh">{{ labels.refresh }}</BaseButton>
                    </div>
                    <select id="saved-run" :value="selectedId" :disabled="loading || assessmentPending || !runs.length"
                        @change="selectRun($event.target.value)">
                        <option value="" disabled>{{ labels.choose }}</option>
                        <option v-for="item in runs" :key="item.runId" :value="item.runId">
                            {{ item.scenario }} · {{ date(item.endedAt) }} · {{ labels.statuses[item.status] }}
                        </option>
                    </select>
                    <p v-if="error" class="history-error" role="alert">{{ error }}</p>
                    <p v-else-if="loading || detailLoading" role="status">{{ labels.loading }}</p>
                    <p v-else-if="!runs.length">{{ labels.empty }}</p>
                    <p v-else-if="!run">{{ labels.select }}</p>
                    <template v-if="run">
                        <dl class="run-metadata">
                            <div><dt>{{ labels.scenario }}</dt><dd>{{ run.scenario }} <span v-if="run.demoMode">({{ labels.demo }})</span></dd></div>
                            <div><dt>{{ labels.ended }}</dt><dd>{{ date(run.endedAt) }}</dd></div>
                            <div><dt>{{ labels.status }}</dt><dd>{{ labels.statuses[run.status] }}</dd></div>
                            <div><dt>{{ labels.id }}</dt><dd class="run-id">{{ run.runId }}</dd></div>
                        </dl>
                        <details class="history-panel">
                            <summary>{{ labels.indicators }}</summary>
                            <dl class="indicator-list">
                                <div v-for="(value, id) in run.indicatorSet.fleet" :key="id">
                                    <dt><code>{{ id }}</code></dt><dd>{{ value ?? labels.unknown }}</dd>
                                </div>
                            </dl>
                        </details>
                        <SavedAssessmentPanel
                            :key="run.runId"
                            :run="run"
                            :language="language"
                            :definitions="definitions"
                            @saved="appendAssessment"
                            @configure="emit('configure')"
                            @busy="assessmentPending = $event"
                        />
                    </template>
                </div>
            </section>
        </div>
    </Teleport>
</template>

<style scoped>
.history-overlay { position: fixed; inset: 0; z-index: 60; background: rgb(0 0 0 / 45%); backdrop-filter: blur(3px); display: grid; place-items: center; padding: 16px; }
.history-dialog { width: min(940px, 100%); max-height: 94vh; display: flex; flex-direction: column; overflow: hidden; background: white; color: #172f46; border-radius: 8px; box-shadow: 0 12px 32px rgb(0 0 0 / 20%); }
.history-header { padding: 16px 22px; display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; border-bottom: 1px solid #d5dce3; }
.history-header h2 { font-size: 1.4rem; font-weight: 700; margin: 0; }
.history-header p { color: #475569; font-size: .875rem; margin: 6px 0 0; }
.history-body { overflow: auto; padding: 20px 22px; display: grid; gap: 12px; background: #f5f7fa; }
.history-toolbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; font-weight: 600; }
.history-body select { width: 100%; min-width: 0; padding: 9px; border: 1px solid #aebbc9; border-radius: 4px; background: white; color: inherit; }
.history-body :deep(.base-button) { font-size: .875rem; padding: 8px 12px; }
.run-metadata { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 8px 16px; margin: 0; }
.run-metadata dt { font-size: .8rem; color: #475569; }
.run-metadata dd { margin: 2px 0 0; font-weight: 600; overflow-wrap: anywhere; }
.run-id { font-size: .8rem; font-family: monospace; }
.history-panel { background: white; border: 1px solid #d5dce3; border-radius: 6px; padding: 12px; min-width: 0; }
.history-panel summary { cursor: pointer; font-weight: 600; }
.indicator-list { margin: 8px 0 0; }
.indicator-list div { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; border-bottom: 1px solid #e5e9ef; padding: 5px 0; }
.indicator-list dd { margin: 0; }
.history-error { color: #a12525; overflow-wrap: anywhere; }
</style>
