<script setup>
import { computed } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import { stakeholderExchangeLabels } from '../../constants/stakeholderExchangeLabels.js';
import { criterionText } from '../../constants/stakeholderLabels.js';
import { relativeWeights } from '../../logic/stakeholder/configuration.js';

const props = defineProps({
    definition: { type: Object, required: true },
    catalogue: { type: Object, required: true },
    language: { type: String, default: 'nl' },
    overwrites: { type: Boolean, default: false },
    locked: { type: Boolean, default: false },
});
const emit = defineEmits(['apply', 'cancel']);
const labels = computed(() => stakeholderExchangeLabels(props.language));
const weights = computed(() => relativeWeights(props.definition.criteria));
const percent = id => new Intl.NumberFormat(props.language === 'nl' ? 'nl-NL' : 'en-GB', {
    style: 'percent', maximumFractionDigits: 2,
}).format(weights.value[id]);
function name(id) {
    const item = props.catalogue.criteria.find(criterion => criterion.id === id);
    return item ? criterionText(item, props.language).label : id;
}
</script>

<template>
    <section class="import-preview" data-import-preview>
        <h4>{{ labels.preview }} — {{ definition.stakeholder }}</h4>
        <p>{{ labels.applyHelp }}</p>
        <dl class="preview-facts">
            <div><dt>{{ labels.author }}</dt><dd>{{ definition.author || labels.empty }}</dd></div>
            <div><dt>{{ labels.cohort }}</dt><dd>{{ definition.cohort || labels.empty }}</dd></div>
            <div><dt>{{ labels.schema }}</dt><dd>{{ definition.schemaVersion }}</dd></div>
            <div><dt>{{ labels.catalogue }}</dt><dd>{{ definition.catalogueVersion }}</dd></div>
            <div><dt>{{ labels.aggregation }}</dt><dd>{{ definition.aggregation }}</dd></div>
        </dl>
        <p v-if="definition.description">{{ definition.description }}</p>
        <article v-for="criterion in definition.criteria" :key="criterion.criterion" class="preview-criterion">
            <h5>{{ name(criterion.criterion) }} <code>({{ criterion.criterion }})</code></h5>
            <dl class="preview-facts">
                <div><dt>{{ labels.value }}</dt><dd>{{ criterion.value }}</dd></div>
                <div><dt>{{ labels.weight }}</dt><dd>{{ criterion.weight }}</dd></div>
                <div><dt>{{ labels.relative }}</dt><dd>{{ percent(criterion.criterion) }}</dd></div>
            </dl>
            <dl class="preview-explanation">
                <dt>{{ labels.formula }}</dt><dd><code>{{ criterion.formula }}</code></dd>
                <dt>{{ labels.why }}</dt><dd>{{ criterion.why }}</dd>
            </dl>
        </article>
        <p v-if="overwrites" class="overwrite-warning">{{ labels.overwrite }}</p>
        <div class="preview-actions">
            <BaseButton data-import-cancel class="secondary" @click="emit('cancel')">{{ labels.cancel }}</BaseButton>
            <BaseButton data-import-apply :disabled="locked" @click="emit('apply')">{{ labels.apply }}</BaseButton>
        </div>
    </section>
</template>

<style scoped>
.import-preview { display: grid; gap: 10px; background: #f3f6f9; padding: 14px; border: 1px solid #bdcfe0; border-radius: 6px; min-width: 0; }
h4, h5 { margin: 0; font-weight: 700; overflow-wrap: anywhere; }
p { font-size: .875rem; margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.preview-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr)); gap: 8px; margin: 0; }
.preview-criterion { border: 1px solid #d5dce3; border-radius: 4px; background: white; padding: 10px; display: grid; gap: 8px; min-width: 0; }
dt { color: #475569; font-size: .8rem; }
dd { margin: 0; font-size: .875rem; overflow-wrap: anywhere; white-space: pre-wrap; }
.preview-explanation { display: grid; gap: 4px; margin: 0; }
.preview-explanation dt:not(:first-child) { margin-top: 6px; }
.overwrite-warning { background: #fff5d9; color: #614100; padding: 8px; border-radius: 4px; }
.preview-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.preview-actions :deep(.base-button) { font-size: .875rem; padding: 8px 12px; }
.secondary:not(:disabled) { background: white; border: 1px solid #b6c4d2; color: #07599e; }
</style>
