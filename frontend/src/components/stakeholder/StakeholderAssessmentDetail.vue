<script setup>
import { computed } from 'vue';
import { stakeholderResultLabels, formatResultDate, formatResultNumber } from '../../constants/stakeholderResultLabels.js';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';

const props = defineProps({
    selection: { type: Object, required: true },
    language: { type: String, default: 'nl' },
});
const labels = computed(() => stakeholderResultLabels(props.language));
const history = computed(() => runHistoryLabels(props.language));
const run = computed(() => props.selection.run);
const assessment = computed(() => props.selection.assessment);
const definition = computed(() => assessment.value?.definition);
const criteria = computed(() => Array.isArray(assessment.value?.result?.criteria) ? assessment.value.result.criteria.filter(Boolean) : []);
const isScore = value => Number.isFinite(value) && value >= 0 && value <= 100;
const total = computed(() => isScore(assessment.value?.result?.total) ? assessment.value.result.total : null);
const number = value => formatResultNumber(value, props.language);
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
        <dl class="facts">
            <div><dt>{{ history.scenario }}</dt><dd>{{ run.scenario }}</dd></div>
            <div><dt>{{ history.status }}</dt><dd>{{ history.statuses[run.status] ?? run.status }}</dd></div>
            <div><dt>{{ history.ended }}</dt><dd>{{ formatResultDate(run.endedAt, language) }}</dd></div>
            <div><dt>{{ labels.created }}</dt><dd>{{ formatResultDate(assessment.createdAt, language) }}</dd></div>
            <div><dt>{{ history.id }}</dt><dd>{{ run.runId }}</dd></div>
            <div><dt>{{ labels.assessmentId }}</dt><dd>{{ assessment.assessmentId }}</dd></div>
        </dl>
        <h4>{{ labels.details }}</h4>
        <section v-for="(criterion, index) in criteria" :key="index" class="criterion-detail">
            <header>
                <h5>{{ criterion.criterion }}</h5>
                <strong>{{ score(criterion.score) }}</strong>
            </header>
            <dl class="facts">
                <div><dt>{{ history.contribution }}</dt><dd>{{ number(criterion.contribution) }}</dd></div>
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
</style>
