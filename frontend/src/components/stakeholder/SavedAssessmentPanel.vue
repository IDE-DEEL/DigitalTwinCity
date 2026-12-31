<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import StakeholderAssessmentExport from './StakeholderAssessmentExport.vue';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';
import { reassessSavedRun } from '../../logic/stakeholder/runHistoryApi.js';

const props = defineProps({
    run: { type: Object, required: true },
    definitions: { type: Array, default: () => [] },
    language: { type: String, default: 'nl' },
});
const emit = defineEmits(['saved', 'configure', 'busy']);
const labels = computed(() => runHistoryLabels(props.language));
const selectedDefinition = ref('');
const selectedAssessment = ref(props.run.assessments[0]?.assessmentId ?? '');
const pending = ref(false);
const error = ref('');
const success = ref(false);
let disposed = false;

function date(value) {
    return new Date(value).toLocaleString(props.language === 'nl' ? 'nl-NL' : 'en-GB');
}
const options = computed(() => [
    ...props.definitions.map((definition, index) => ({
        id: 'current-' + index, definition,
        label: labels.value.current + ': ' + definition.stakeholder,
    })),
    ...props.run.assessments.map(assessment => ({
        id: 'saved-' + assessment.assessmentId, definition: assessment.definition,
        label: labels.value.historical + ': ' + assessment.definition.stakeholder + ' · ' + date(assessment.createdAt),
    })),
]);
watch(options, entries => {
    if (!entries.some(entry => entry.id === selectedDefinition.value)) {
        selectedDefinition.value = entries[0]?.id ?? '';
    }
}, { immediate: true });

const assessment = computed(() => props.run.assessments.find(item => item.assessmentId === selectedAssessment.value));
const definition = computed(() => options.value.find(item => item.id === selectedDefinition.value)?.definition);

async function assess() {
    if (!definition.value || pending.value) return;
    const snapshot = JSON.parse(JSON.stringify(definition.value));
    pending.value = true;
    emit('busy', true);
    error.value = '';
    success.value = false;
    try {
        const result = await reassessSavedRun(props.run.runId, snapshot);
        if (disposed) return;
        emit('saved', result);
        selectedAssessment.value = result.assessmentId;
        success.value = true;
    } catch (reason) {
        if (!disposed) error.value = reason.message;
    } finally {
        if (!disposed) {
            pending.value = false;
            emit('busy', false);
        }
    }
}

onBeforeUnmount(() => { disposed = true; });
</script>

<template>
    <section class="assessment-panel">
        <h3>{{ labels.reassess }}</h3>
        <p>{{ labels.explanation }}</p>
        <label for="assessment-definition">{{ labels.source }}</label>
        <select id="assessment-definition" v-model="selectedDefinition" :disabled="pending || !options.length">
            <option value="" disabled>{{ labels.source }}</option>
            <option v-for="option in options" :key="option.id" :value="option.id">{{ option.label }}</option>
        </select>
        <p v-if="!options.length">{{ labels.noDefinitions }}</p>
        <div class="assessment-actions">
            <BaseButton :disabled="pending" class="secondary" @click="emit('configure')">{{ labels.configure }}</BaseButton>
            <BaseButton :disabled="pending || !definition" data-assess @click="assess">{{ pending ? labels.assessing : labels.assess }}</BaseButton>
        </div>
        <p v-if="error" role="alert" class="assessment-error">{{ error }}</p>
        <p v-else-if="success" role="status" class="assessment-success">{{ labels.saved }}</p>
    </section>
    <section class="assessment-panel">
        <h3>{{ labels.history }}</h3>
        <p v-if="!run.assessments.length">{{ labels.noAssessments }}</p>
        <template v-else>
            <label for="saved-assessment">{{ labels.chooseAssessment }}</label>
            <select id="saved-assessment" v-model="selectedAssessment">
                <option v-for="item in run.assessments" :key="item.assessmentId" :value="item.assessmentId">
                    {{ item.definition.stakeholder }} · {{ date(item.createdAt) }} · {{ item.assessmentId.slice(0, 8) }}
                </option>
            </select>
        </template>
        <template v-if="assessment">
            <div class="assessment-total">
                <div><strong>{{ assessment.definition.stakeholder }}</strong><p>{{ labels.total }}</p></div>
                <strong>{{ assessment.result.total.toFixed(2) }} / 100</strong>
            </div>
            <StakeholderAssessmentExport :selection="{ run, assessment }" :language="language" />
            <article v-for="item in assessment.result.criteria" :key="item.criterion" class="criterion-result">
                <h4>{{ item.criterion }}</h4>
                <dl>
                    <div><dt>{{ labels.formula }}</dt><dd><code>{{ item.formula }}</code></dd></div>
                    <div><dt>{{ labels.weight }}</dt><dd>{{ item.weight }}</dd></div>
                    <div><dt>{{ labels.relative }}</dt><dd>{{ (item.normalizedWeight * 100).toFixed(2) }}%</dd></div>
                    <div><dt>{{ labels.score }}</dt><dd>{{ item.score.toFixed(2) }} / 100</dd></div>
                    <div><dt>{{ labels.contribution }}</dt><dd>{{ item.contribution.toFixed(2) }}</dd></div>
                    <div><dt>{{ labels.why }}</dt><dd>{{ item.why }}</dd></div>
                    <div><dt>{{ labels.values }}</dt><dd>
                        <span v-if="!Object.keys(item.indicatorValues).length">{{ labels.constant }}</span>
                        <span v-for="(value, id) in item.indicatorValues" :key="id" class="indicator-value"><code>{{ id }}</code>: {{ value }}</span>
                    </dd></div>
                </dl>
            </article>
        </template>
    </section>
</template>

<style scoped>
.assessment-panel { display: grid; gap: 8px; border: 1px solid #d5dce3; background: white; padding: 14px; border-radius: 6px; min-width: 0; }
.assessment-panel h3 { font-weight: 700; font-size: 1.1rem; margin: 0; }
.assessment-panel p { margin: 0; font-size: .875rem; color: #475569; }
.assessment-panel label { font-size: .875rem; font-weight: 600; }
.assessment-panel select { width: 100%; padding: 9px; border: 1px solid #aebbc9; background: white; border-radius: 4px; color: inherit; }
.assessment-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.secondary:not(:disabled) { background: white; color: #07599e; border: 1px solid #b6c4d2; }
.assessment-panel .assessment-error { color: #a12525; overflow-wrap: anywhere; }
.assessment-panel .assessment-success { color: #17653a; }
.assessment-total { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; background: #e8f2fc; padding: 12px; border-radius: 4px; }
.assessment-total > strong { color: #07599e; font-size: 1.35rem; }
.criterion-result { border-top: 1px solid #d5dce3; padding-top: 10px; }
.criterion-result h4 { font-weight: 700; margin: 0 0 6px; overflow-wrap: anywhere; }
.criterion-result dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 6px 12px; margin: 0; }
.criterion-result dt { color: #475569; font-size: .8rem; }
.criterion-result dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.indicator-value { display: block; }
</style>
