<script setup>
import { computed, nextTick, ref } from 'vue';
import { formulaLabels } from '../../constants/formulaLabels.js';

const props = defineProps({
    formula: { type: String, required: true },
    indicators: { type: Array, required: true },
    criterionLabel: { type: String, required: true },
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
});
const emit = defineEmits(['update:formula', 'reset']);
const labels = computed(() => formulaLabels(props.language));
const input = ref(null);
const search = ref('');
const fleetIndicators = computed(() => props.indicators.filter(item => item.scopes.includes('fleet')));
const filtered = computed(() => {
    const query = search.value.trim().toLowerCase();
    return fleetIndicators.value.filter(item => [item.id, item.label, item.description, item.unit]
        .some(value => value.toLowerCase().includes(query)));
});

async function insertIndicator(id) {
    if (props.locked) return;
    const start = input.value.selectionStart;
    const end = input.value.selectionEnd;
    const text = props.formula.slice(0, start) + id + props.formula.slice(end);
    emit('update:formula', text);
    await nextTick();
    input.value?.focus();
    input.value?.setSelectionRange(start + id.length, start + id.length);
}
</script>

<template>
    <div class="formula-editor">
        <label class="formula-field">
            <strong>{{ labels.title }}</strong>
            <textarea
                ref="input"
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
        <details class="formula-help">
            <summary>{{ labels.catalogue }}</summary>
            <label class="catalogue-search">
                <span>{{ labels.search }}</span>
                <input v-model="search" type="search" :placeholder="labels.search" />
            </label>
            <div class="indicator-list">
                <p v-if="!filtered.length">{{ labels.noIndicators }}</p>
                <article v-for="indicator in filtered" :key="indicator.id" class="indicator">
                    <div class="indicator-heading">
                        <strong>{{ indicator.label }}</strong>
                        <button
                            type="button" class="formula-button"
                            :data-insert-indicator="indicator.id"
                            :aria-label="labels.insert + ': ' + indicator.id"
                            :disabled="locked"
                            @click="insertIndicator(indicator.id)"
                        >{{ labels.insert }}</button>
                    </div>
                    <code>{{ indicator.id }}</code> · {{ indicator.unit }}
                    <p>{{ indicator.description }}</p>
                    <p class="indicator-source">{{ labels.source }}: {{ indicator.sourceVariables.join(', ') }}</p>
                    <p v-if="indicator.rationale" class="indicator-source">{{ indicator.rationale }}</p>
                </article>
            </div>
        </details>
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
.formula-help { border-top: 1px solid #d5dce3; padding-top: 8px; }
.formula-help summary { color: #07599e; cursor: pointer; font-weight: 600; }
.catalogue-search { display: grid; gap: 4px; margin: 8px 0; }
.catalogue-search input { width: 100%; padding: 6px; border: 1px solid #aeb9c4; border-radius: 4px; background: white; }
.indicator-list { max-height: 270px; overflow: auto; display: grid; gap: 6px; }
.indicator { background: white; border: 1px solid #d5dce3; border-radius: 4px; padding: 8px; overflow-wrap: anywhere; }
.indicator-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px; }
.indicator p { margin: 4px 0 0; }
.indicator-source { color: #475569; font-size: .8rem; }
</style>
