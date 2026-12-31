<script setup>
import { computed } from 'vue';
import {
    criterionText, stakeholderLabels,
} from '../../constants/stakeholderLabels.js';

const props = defineProps({
    catalogue: { type: Array, required: true },
    selected: { type: Array, required: true },
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
});
const emit = defineEmits(['add', 'remove']);
const labels = computed(() => stakeholderLabels(props.language));
const byId = computed(() => Object.fromEntries(props.catalogue.map(item => [item.id, item])));
const available = computed(() => {
    const ids = new Set(props.selected.map(item => item.criterion));
    return props.catalogue.filter(item => !ids.has(item.id));
});
const textFor = id => criterionText(byId.value[id], props.language);
</script>

<template>
    <div class="criteria-editor">
        <h3>{{ labels.criteria }}</h3>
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
            <p class="value-tag">{{ labels.value }}: <code>{{ byId[item.criterion].value }}</code></p>
            <div class="formula">
                <strong>{{ labels.formula }}</strong>
                <code>{{ item.formula }}</code>
            </div>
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
.formula code { white-space: pre-wrap; overflow-wrap: anywhere; }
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
button:focus-visible, summary:focus-visible {
    outline: 2px solid #0965b6;
    outline-offset: 2px;
}
.add-criteria summary { cursor: pointer; color: #07599e; font-weight: 600; }
.available-criterion { border-top: 1px solid #e1e6eb; padding-top: 12px; margin-top: 12px; }
</style>
