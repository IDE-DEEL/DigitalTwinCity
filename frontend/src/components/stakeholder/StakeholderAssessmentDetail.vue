<script setup>
import { computed } from 'vue';
import StakeholderAssessmentExport from './StakeholderAssessmentExport.vue';
import { validAssessment } from '../../logic/stakeholder/assessmentValidation.js';
import { stakeholderResultLabels, formatResultDate, formatResultNumber } from '../../constants/stakeholderResultLabels.js';
import { criterionText } from '../../constants/stakeholderLabels.js';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';

const props = defineProps({
    selection: { type: Object, required: true },
    language: { type: String, default: 'nl' },
    catalogue: { type: Object, default: null },
});
const labels = computed(() => stakeholderResultLabels(props.language));
const history = computed(() => runHistoryLabels(props.language));
const run = computed(() => props.selection.run);
const assessment = computed(() => props.selection.assessment);
const definition = computed(() => assessment.value?.definition);
const criteria = computed(() => Array.isArray(assessment.value?.result?.criteria) ? assessment.value.result.criteria.filter(Boolean) : []);
const matchingCatalogue = computed(() => props.catalogue?.catalogueVersion === definition.value?.catalogueVersion ? props.catalogue : null);
const criterionName = id => {
    const item = matchingCatalogue.value?.criteria?.find(item => item.id === id);
    return item ? criterionText(item, props.language).label : id;
};
const indicator = id => matchingCatalogue.value?.indicators?.find(item => item.id === id);
const usedValues = criterion => criterion.indicatorValues && typeof criterion.indicatorValues === 'object'
    && !Array.isArray(criterion.indicatorValues) ? Object.entries(criterion.indicatorValues) : null;
const isScore = value => Number.isFinite(value) && value >= 0 && value <= 100;
const valid = computed(() => validAssessment(props.selection));
const total = computed(() => valid.value ? assessment.value.result.total : null);
const number = value => formatResultNumber(value, props.language);
const exact = value => Number.isFinite(value)
    ? props.language === 'nl' ? String(value).replace('.', ',') : String(value)
    : labels.value.unavailable;
const score = value => isScore(value) ? number(value) + ' / 100' : labels.value.unavailable;
</script>

<template>
    <article class="assessment-detail">
        <header class="score-card">
            <div>
                <span class="caption">{{ labels.role }}</span>
                <h4>{{ definition?.stakeholder || labels.unavailable }}</h4>
                <p>{{ definition?.description }}</p>
            </div>
            <div class="total">
                <span class="caption">{{ history.total }}</span>
                <strong data-result-total>{{ score(total) }}</strong>
            </div>
            <progress v-if="total !== null" :value="total" max="100" :aria-label="history.total"></progress>
        </header>
        <p v-if="!valid" role="alert" class="warning">{{ labels.invalid }}</p>
        <dl class="facts">
            <div><dt>{{ history.scenario }}</dt><dd>{{ run.scenario }}</dd></div>
            <div><dt>{{ history.status }}</dt><dd>{{ history.statuses[run.status] ?? run.status }}</dd></div>
            <div><dt>{{ history.ended }}</dt><dd>{{ formatResultDate(run.endedAt, language) }}</dd></div>
            <div><dt>{{ labels.created }}</dt><dd>{{ formatResultDate(assessment.createdAt, language) }}</dd></div>
            <div><dt>{{ history.id }}</dt><dd>{{ run.runId }}</dd></div>
            <div><dt>{{ labels.assessmentId }}</dt><dd>{{ assessment.assessmentId }}</dd></div>
        </dl>
        <p>{{ labels.historical }} · {{ labels.catalogue }} {{ definition?.catalogueVersion ?? labels.unavailable }}</p>
        <p v-if="catalogue && !matchingCatalogue" role="status" class="warning">{{ labels.versionError }}</p>
        <StakeholderAssessmentExport :selection="selection" :language="language" />
        <h4>{{ labels.details }}</h4>
        <section v-for="(criterion, index) in criteria" :key="index" class="criterion-detail">
            <header>
                <h5>{{ criterionName(criterion.criterion) }}</h5>
                <strong>{{ valid ? score(criterion.score) : labels.unavailable }}</strong>
            </header>
            <dl class="facts">
                <div><dt>{{ labels.value }}</dt><dd>{{ criterion.value ?? labels.unavailable }}</dd></div>
                <div><dt>{{ history.weight }}</dt><dd>{{ exact(criterion.weight) }}</dd></div>
                <div><dt>{{ history.relative }}</dt><dd>{{ Number.isFinite(criterion.normalizedWeight) ? number(criterion.normalizedWeight * 100) + '%' : labels.unavailable }}</dd></div>
                <div><dt>{{ history.contribution }}</dt><dd>{{ valid ? number(criterion.contribution) : labels.unavailable }}</dd></div>
            </dl>
            <dl class="explanation">
                <dt>{{ history.formula }}</dt>
                <dd><code>{{ criterion.formula || labels.unavailable }}</code></dd>
                <dt>{{ history.values }}</dt>
                <dd v-if="!usedValues(criterion)">{{ labels.unavailable }}</dd>
                <dd v-else-if="!usedValues(criterion).length">{{ history.constant }}</dd>
                <dd v-else>
                    <ul>
                        <li v-for="[id, value] in usedValues(criterion)" :key="id">
                            <span>{{ indicator(id)?.label ?? id }} <code v-if="indicator(id)">({{ id }})</code></span>
                            <strong>{{ exact(value) }} <small>{{ indicator(id)?.unit ?? labels.unitUnknown }}</small></strong>
                        </li>
                    </ul>
                </dd>
                <dt>{{ history.why }}</dt>
                <dd>{{ criterion.why || labels.unavailable }}</dd>
            </dl>
        </section>
    </article>
</template>

<style scoped>
.assessment-detail { display: grid; gap: 12px; min-width: 0; }
.score-card { display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 10px; padding: 14px; border-radius: 6px; background: #e8f2fc; }
.score-card > div { min-width: 0; }
.caption, dt { color: #475569; font-size: .8rem; }
h4, h5 { margin: 0; font-weight: 700; overflow-wrap: anywhere; }
p { font-size: .875rem; margin: 0; overflow-wrap: anywhere; }
.total strong { display: block; color: #07599e; font-size: 1.4rem; overflow-wrap: anywhere; }
progress { display: block; width: 100%; height: 8px; accent-color: #07599e; }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr)); gap: 8px 14px; margin: 0; }
dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; font-size: .875rem; }
.criterion-detail { border: 1px solid #d5dce3; border-radius: 5px; padding: 12px; display: grid; gap: 8px; background: white; }
.criterion-detail header { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
.criterion-detail header strong { color: #07599e; }
.explanation { display: grid; gap: 4px; margin: 0; }
.explanation dt:not(:first-child) { margin-top: 6px; }
.explanation code { overflow-wrap: anywhere; font-size: .85rem; }
.explanation ul { list-style: none; padding: 0; margin: 0; }
.explanation li { display: flex; justify-content: space-between; gap: 6px; flex-wrap: wrap; border-bottom: 1px solid #eef2f5; padding: 4px 0; }
.warning { color: #86560f; }
</style>
