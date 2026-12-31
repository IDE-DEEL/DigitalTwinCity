<script setup>
import { computed, nextTick, ref } from 'vue';
import { completeFormula, FORMULA_FUNCTIONS, tokenAt } from '../../logic/stakeholder/formulaCompletion.js';
import { useFormulaPreview } from '../../logic/stakeholder/useFormulaPreview.js';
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
const {
    requiredIndicators, inputs, validated, pending, error, score, valuesReady,
    validate, setInput, preview,
} = useFormulaPreview(props);
const input = ref(null);
const search = ref('');
const fleetIndicators = computed(() => props.indicators.filter(item => item.scopes.includes('fleet')));
const filtered = computed(() => {
    const query = search.value.trim().toLowerCase();
    return fleetIndicators.value.filter(item => [item.id, item.label, item.description, item.unit]
        .some(value => value.toLowerCase().includes(query)));
});

const completion = ref(null);
const activeIndex = ref(0);
const suggestions = computed(() => {
    if (!completion.value || props.locked) return [];
    const prefix = completion.value.prefix.toLowerCase();
    return [
        ...fleetIndicators.value.map(item => ({ name: item.id, function: false })),
        ...FORMULA_FUNCTIONS.map(name => ({ name, function: true })),
    ].filter(item => item.name.toLowerCase().startsWith(prefix)).slice(0, 10);
});

function offerCompletion(element, force = false) {
    const token = tokenAt(element.value, element.selectionStart);
    completion.value = token && (token.prefix || force) ? token : null;
    activeIndex.value = 0;
}

function edit(event) {
    emit('update:formula', event.target.value);
    offerCompletion(event.target);
}

async function applyCompletion(item) {
    if (!completion.value || props.locked) return;
    const result = completeFormula(props.formula, completion.value, item.name, item.function);
    completion.value = null;
    emit('update:formula', result.formula);
    await nextTick();
    input.value?.focus();
    input.value?.setSelectionRange(result.caret, result.caret);
}

function handleKey(event) {
    if (event.ctrlKey && event.code === 'Space') {
        event.preventDefault();
        offerCompletion(event.target, true);
        return;
    }
    const items = suggestions.value;
    if (!items.length) return;
    if (event.key === 'Escape') {
        event.stopPropagation();
        completion.value = null;
    } else if (['ArrowDown', 'ArrowUp'].includes(event.key)) {
        event.preventDefault();
        activeIndex.value = (activeIndex.value + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
    } else if (event.key === 'Enter' || (event.key === 'Tab' && !event.shiftKey)) {
        event.preventDefault();
        event.stopPropagation();
        applyCompletion(items[activeIndex.value] ?? items[0]);
    }
}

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
                @input="edit"
                @keydown="handleKey"
                @click="offerCompletion($event.target)"
                @keyup.left="offerCompletion($event.target)"
                @keyup.right="offerCompletion($event.target)"
                @blur="completion = null"
            ></textarea>
        </label>
        <div v-if="suggestions.length" class="suggestions" :aria-label="labels.suggestions">
            <button
                v-for="(item, index) in suggestions" :key="item.name"
                type="button" :class="{ active: index === activeIndex }"
                @mousedown.prevent
                @click="applyCompletion(item)"
            ><code>{{ item.name }}{{ item.function ? '()' : '' }}</code></button>
        </div>
        <p class="hint">{{ labels.completionHelp }}</p>
        <div class="formula-actions">
            <button type="button" class="formula-button" data-reset-formula :disabled="locked" @click="emit('reset')">
                {{ labels.reset }}
            </button>
            <button type="button" class="formula-button" data-validate-formula
                :disabled="locked || Boolean(pending) || !formula.trim()" @click="validate">
                {{ pending === 'validate' ? labels.validating : labels.validate }}
            </button>
        </div>
        <p v-if="error" data-formula-error class="formula-error" role="alert">{{ error }}</p>
        <p v-if="validated" class="valid-formula" role="status">{{ labels.valid }}</p>
        <details class="formula-help">
            <summary>{{ labels.syntax }}</summary>
            <p>{{ labels.operators }}</p>
            <p><code>scale(value, worst, best)</code> — {{ labels.scale }}</p>
            <p><code>scale(km_total, 20, 0)</code> → {{ labels.lowerBetter }}</p>
            <p><code>scale(km_total, 0, 20)</code> → {{ labels.higherBetter }}</p>
            <p><code>clamp(value, min, max)</code> — {{ labels.clamp }}</p>
            <p><code>min(a, b)</code> / <code>max(a, b)</code> — {{ labels.minMax }}</p>
            <p class="hint">{{ labels.boundsHelp }}</p>
        </details>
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
        <section class="preview-panel">
            <strong>{{ labels.previewTitle }}</strong>
            <p class="hint">{{ labels.testOnly }}</p>
            <p v-if="!validated" class="hint">{{ labels.validateFirst }}</p>
            <template v-else>
                <label v-for="indicator in requiredIndicators" :key="indicator.id" class="test-field">
                    <span><code>{{ indicator.id }}</code> ({{ indicator.unit }})</span>
                    <input type="number" min="0" :step="indicator.isCount ? '1' : 'any'"
                        :data-test-indicator="indicator.id"
                        :aria-label="labels.testValue + ': ' + indicator.id"
                        :value="inputs[indicator.id]" :disabled="locked"
                        @input="setInput(indicator.id, $event.target.value)" />
                </label>
                <p v-if="!requiredIndicators.length" class="hint">{{ labels.constantFormula }}</p>
                <p v-else-if="!valuesReady" class="hint">{{ labels.valueHelp }}</p>
                <div class="formula-actions">
                    <button type="button" class="formula-button preview-button" data-preview-formula
                        :disabled="locked || Boolean(pending) || !valuesReady" @click="preview">
                        {{ pending === 'preview' ? labels.calculating : labels.calculate }}
                    </button>
                    <div v-if="score !== null" class="preview-result" role="status">
                        {{ labels.testScore }}
                        <strong data-preview-score>{{ score.toLocaleString(language, { maximumFractionDigits: 2 }) }} / 100</strong>
                    </div>
                </div>
            </template>
        </section>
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
.hint { margin: 0; font-size: .8rem; color: #475569; }
.suggestions { display: grid; background: white; border: 1px solid #b6c4d2; border-radius: 4px; overflow: hidden; }
.suggestions button { text-align: left; padding: 5px 8px; cursor: pointer; overflow-wrap: anywhere; }
.suggestions button.active, .suggestions button:hover { background: #e8f2fc; }
.formula-help p { margin: 6px 0; }
.formula-help { border-top: 1px solid #d5dce3; padding-top: 8px; }
.formula-help summary { color: #07599e; cursor: pointer; font-weight: 600; }
.catalogue-search { display: grid; gap: 4px; margin: 8px 0; }
.catalogue-search input { width: 100%; padding: 6px; border: 1px solid #aeb9c4; border-radius: 4px; background: white; }
.indicator-list { max-height: 270px; overflow: auto; display: grid; gap: 6px; }
.indicator { background: white; border: 1px solid #d5dce3; border-radius: 4px; padding: 8px; overflow-wrap: anywhere; }
.indicator-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px; }
.indicator p { margin: 4px 0 0; }
.indicator-source { color: #475569; font-size: .8rem; }
.formula-error { color: #a12525; margin: 0; overflow-wrap: anywhere; }
.valid-formula { color: #17653a; margin: 0; }
.preview-panel { display: grid; gap: 8px; border-top: 1px solid #d5dce3; padding-top: 8px; }
.test-field { display: grid; gap: 4px; }
.test-field input { border: 1px solid #aeb9c4; border-radius: 4px; padding: 6px; background: white; width: 100%; }
.preview-button:not(:disabled) { background: #07599e; color: white; }
.preview-result { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; color: #17653a; }
.preview-result strong { font-size: 1.15rem; }
</style>
