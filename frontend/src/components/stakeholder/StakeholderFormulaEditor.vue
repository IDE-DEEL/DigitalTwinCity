<script setup>
import { computed } from 'vue';
import { formulaLabels } from '../../constants/formulaLabels.js';

const props = defineProps({
    formula: { type: String, required: true },
    criterionLabel: { type: String, required: true },
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
});
const emit = defineEmits(['update:formula', 'reset']);
const labels = computed(() => formulaLabels(props.language));
</script>

<template>
    <div class="formula-editor">
        <label class="formula-field">
            <strong>{{ labels.title }}</strong>
            <textarea
                data-formula-input
                :aria-label="labels.title + ': ' + criterionLabel"
                :value="formula"
                :disabled="locked"
                rows="3"
                @input="emit('update:formula', $event.target.value)"
            ></textarea>
        </label>
        <div class="formula-actions">
            <button type="button" class="formula-button" data-reset-formula :disabled="locked" @click="emit('reset')">
                {{ labels.reset }}
            </button>
        </div>
    </div>
</template>

<style scoped>
.formula-editor { display: grid; gap: 8px; min-width: 0; }
.formula-field { display: grid; gap: 5px; }
.formula-field textarea {
    width: 100%; min-width: 0; resize: vertical; font-family: monospace;
    background: white; color: #172f46; border: 1px solid #aeb9c4;
    padding: 8px; border-radius: 4px; line-height: 1.5;
}
.formula-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.formula-button {
    cursor: pointer; border: 1px solid #b6c4d2; background: white; color: #07599e;
    padding: 5px 10px; border-radius: 4px; font-size: .875rem;
}
.formula-button:hover:not(:disabled) { background: #e8f2fc; }
.formula-button:disabled, textarea:disabled { opacity: .6; cursor: not-allowed; }
button:focus-visible, textarea:focus-visible, input:focus-visible, summary:focus-visible {
    outline: 2px solid #0965b6; outline-offset: 2px;
}
</style>
