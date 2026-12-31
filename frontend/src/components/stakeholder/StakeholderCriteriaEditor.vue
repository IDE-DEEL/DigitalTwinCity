<script setup>
import { computed } from 'vue';
import StakeholderFormulaEditor from './StakeholderFormulaEditor.vue';
import {
    criterionText, stakeholderLabels, translatedText,
} from '../../constants/stakeholderLabels.js';

const props = defineProps({
    indicators: { type: Array, required: true },
    catalogue: { type: Array, required: true },
    selected: { type: Array, required: true },
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
    examples: { type: Object, default: () => ({}) },
    formulaError: { type: Object, default: null },
    errors: { type: Object, default: () => ({}) },
    shares: { type: Object, default: () => ({}) },
});
const emit = defineEmits(['add', 'remove', 'weight', 'why', 'formula', 'reset-formula']);
const labels = computed(() => stakeholderLabels(props.language));
const byId = computed(() => Object.fromEntries(props.catalogue.map(item => [item.id, item])));
const available = computed(() => {
    const ids = new Set(props.selected.map(item => item.criterion));
    return props.catalogue.filter(item => !ids.has(item.id));
});
const textFor = id => criterionText(byId.value[id] ?? { id, label: id, description: '' }, props.language);
const formatShare = id => Number.isFinite(props.shares[id])
    ? (props.shares[id] * 100).toLocaleString(props.language, { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + '%'
    : '—';
</script>

<template>
    <div class="criteria-editor">
        <h3>{{ labels.criteria }}</h3>
        <p class="muted">{{ labels.formulaNote }}</p>
        <p v-if="!selected.length" class="muted">{{ labels.empty }}</p>
        <article
            v-for="item in selected"
            :key="item.criterion"
            :data-criterion="item.criterion"
            class="criterion-card"
        >
            <div class="criterion-heading">
                <div>
                    <h4>{{ textFor(item.criterion).label }}</h4>
                    <p class="muted">{{ textFor(item.criterion).description }}</p>
                </div>
                <button
                    class="remove-button"
                    type="button"
                    :disabled="locked"
                    :aria-label="labels.remove + ': ' + textFor(item.criterion).label"
                    @click="emit('remove', item.criterion)"
                >{{ labels.remove }}</button>
            </div>
            <p class="value-tag">{{ labels.value }}: <code>{{ byId[item.criterion]?.value ?? item.value }}</code></p>
            <div class="formula">
                <StakeholderFormulaEditor
                    :formula="item.formula"
                    :indicators="indicators"
                    :criterion-label="textFor(item.criterion).label"
                    :language="language"
                    :locked="locked"
                    @update:formula="value => emit('formula', item.criterion, value)"
                    @reset="emit('reset-formula', item.criterion)"
                />
                <span v-if="errors[item.criterion]?.formula" class="field-error" role="alert">
                    {{ labels[errors[item.criterion].formula] }}
                </span>
                <span v-if="formulaError?.criterion === item.criterion" class="field-error" role="alert">
                    {{ formulaError.message }}
                </span>
            </div>
            <div class="weight-row">
                <label class="weight-field">
                    <span>{{ labels.weight }}</span>
                    <input
                        data-weight type="number" min="0" step="any"
                        :aria-label="labels.weight + ': ' + textFor(item.criterion).label"
                        :aria-invalid="Boolean(errors[item.criterion]?.weight)"
                        :aria-describedby="errors[item.criterion]?.weight ? 'weight-error-' + item.criterion : undefined"
                        :value="item.weight"
                        :disabled="locked"
                        @input="emit('weight', item.criterion, $event.target.value === '' ? '' : $event.target.valueAsNumber)"
                    />
                </label>
                <div class="share">
                    <span>{{ labels.relativeWeight }}</span>
                    <strong :data-relative-weight="item.criterion">{{ formatShare(item.criterion) }}</strong>
                    <div class="share-track" aria-hidden="true">
                        <div :style="{ width: ((shares[item.criterion] ?? 0) * 100) + '%' }"></div>
                    </div>
                </div>
            </div>
            <p v-if="errors[item.criterion]?.weight" :id="'weight-error-' + item.criterion" class="field-error" role="alert">
                {{ labels[errors[item.criterion].weight] }}
            </p>
            <details v-if="examples[item.criterion]" class="example">
                <summary>{{ labels.exampleWhy }}</summary>
                <p>{{ translatedText(examples[item.criterion], language) }}</p>
            </details>
            <label class="why-field">
                <span>{{ labels.why }}</span>
                <textarea
                    data-justification
                    rows="2"
                    :aria-label="labels.why + ': ' + textFor(item.criterion).label"
                    :aria-invalid="Boolean(errors[item.criterion]?.why)"
                    :aria-describedby="'why-help-' + item.criterion + (errors[item.criterion]?.why ? ' why-error-' + item.criterion : '')"
                    :placeholder="labels.whyPlaceholder"
                    :value="item.why"
                    :disabled="locked"
                    @input="emit('why', item.criterion, $event.target.value)"
                ></textarea>
            </label>
            <p :id="'why-help-' + item.criterion" class="muted">{{ labels.whyHelp }}</p>
            <p v-if="errors[item.criterion]?.why" :id="'why-error-' + item.criterion" class="field-error" role="alert">
                {{ labels[errors[item.criterion].why] }}
            </p>
        </article>

        <details v-if="available.length" class="add-criteria">
            <summary>{{ labels.addCriterion }} ({{ available.length }})</summary>
            <div v-for="item in available" :key="item.id" class="available-criterion">
                <div>
                    <h4>{{ criterionText(item, language).label }}</h4>
                    <p class="muted">{{ criterionText(item, language).description }}</p>
                    <p class="value-tag">{{ labels.value }}: <code>{{ item.value }}</code></p>
                </div>
                <button
                    type="button"
                    class="add-button"
                    :disabled="locked"
                    :data-add-criterion="item.id"
                    :aria-label="labels.add + ': ' + criterionText(item, language).label"
                    @click="emit('add', item.id)"
                >{{ labels.add }}</button>
            </div>
        </details>
    </div>
</template>

<style scoped>
.criteria-editor { display: flex; flex-direction: column; gap: 12px; }
h3 { font-weight: 700; font-size: var(--text-lg, 1.125rem); margin: 0; }
h4 { font-weight: 700; color: #172f46; margin: 0; }
.criterion-card, .add-criteria {
    border: 1px solid #d5dce3;
    border-radius: var(--rounded-md, 6px);
    padding: 14px;
    background: white;
}
.criterion-heading, .available-criterion {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
}
.muted { font-size: var(--text-sm, .875rem); color: #475569; margin: 4px 0; }
.value-tag { font-size: var(--text-sm, .875rem); color: #334155; margin: 6px 0; }
.value-tag code {
    font-size: .8rem;
    color: #194f80;
    background: #e8f2fc;
    border-radius: 4px;
    padding: 2px 6px;
}
.formula {
    display: grid;
    gap: 4px;
    font-size: var(--text-sm, .875rem);
    background: #f3f6f9;
    border-radius: var(--rounded-sm, 4px);
    padding: 10px;
}
.remove-button, .add-button {
    border: 1px solid currentColor;
    border-radius: 4px;
    font-size: var(--text-sm, .875rem);
    background: white;
    padding: 5px 10px;
    cursor: pointer;
    flex-shrink: 0;
}
.remove-button { color: #a12525; }
.add-button { color: #07599e; }
.remove-button:disabled, .add-button:disabled { opacity: .5; cursor: not-allowed; }
button:focus-visible, summary:focus-visible, input:focus-visible, textarea:focus-visible {
    outline: 2px solid #0965b6;
    outline-offset: 2px;
}
.add-criteria summary { cursor: pointer; color: #07599e; font-weight: 600; }
.available-criterion { border-top: 1px solid #e1e6eb; padding-top: 12px; margin-top: 12px; }
.weight-row {
    display: grid;
    grid-template-columns: minmax(100px, 1fr) minmax(100px, 1fr);
    gap: 18px;
    margin-top: 12px;
}
.weight-field, .why-field, .share { display: grid; gap: 5px; font-size: var(--text-sm, .875rem); }
.weight-field > span, .why-field > span, .share > span { font-weight: 600; }
.weight-field input, .why-field textarea {
    width: 100%;
    border: 1px solid #aeb9c4;
    border-radius: 4px;
    padding: 8px;
    color: #172f46;
    background: white;
}
.weight-field input[aria-invalid="true"], .why-field textarea[aria-invalid="true"] { border-color: #b42318; }
.weight-field input:disabled, .why-field textarea:disabled { background: #f0f3f5; }
.share strong { font-size: 1.15rem; color: #07599e; }
.share-track { background: #dde6ee; height: 6px; border-radius: 6px; overflow: hidden; }
.share-track > div { background: #0965b6; height: 100%; }
.example { margin: 12px 0; font-size: var(--text-sm, .875rem); color: #475569; }
.example summary { cursor: pointer; color: #07599e; }
.example p { margin: 5px 0; }
.why-field { margin-top: 10px; }
.field-error { color: #a12525; font-size: var(--text-sm, .875rem); margin: 4px 0; }
@media (max-width: 440px) { .weight-row { grid-template-columns: 1fr; gap: 8px; } }
</style>
