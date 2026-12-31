<script setup>
import { computed, ref, watch } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import { serializeAssessment } from '../../logic/stakeholder/assessmentExchange.js';
import { validAssessment } from '../../logic/stakeholder/assessmentValidation.js';
import { downloadJson, jsonFilename } from '../../logic/stakeholder/definitionExchange.js';
import { stakeholderExchangeLabels } from '../../constants/stakeholderExchangeLabels.js';

const props = defineProps({
    selection: { type: Object, required: true },
    language: { type: String, default: 'nl' },
});
const labels = computed(() => stakeholderExchangeLabels(props.language));
const valid = computed(() => validAssessment(props.selection));
const error = ref('');
watch(() => props.selection.assessment?.assessmentId, () => { error.value = ''; });

function exportAssessment() {
    error.value = '';
    if (!valid.value) return;
    try {
        downloadJson(serializeAssessment(props.selection),
            jsonFilename('stakeholder-assessment', props.selection.assessment.assessmentId));
    } catch (reason) {
        error.value = reason?.message || labels.value.unsupported;
    }
}
</script>

<template>
    <div class="assessment-export">
        <BaseButton data-export-assessment :disabled="!valid" @click="exportAssessment">{{ labels.exportAssessment }}</BaseButton>
        <p v-if="error" role="alert">{{ labels.exportFailed }} {{ error }}</p>
    </div>
</template>

<style scoped>
.assessment-export { display: flex; align-items: flex-start; flex-wrap: wrap; gap: 8px; }
.assessment-export :deep(.base-button) { font-size: .875rem; padding: 8px 12px; }
.assessment-export p { margin: 0; color: #a12525; font-size: .875rem; overflow-wrap: anywhere; }
</style>
