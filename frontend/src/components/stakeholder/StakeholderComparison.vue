<script setup>
import { computed } from 'vue';
import { validAssessment } from '../../logic/stakeholder/assessmentValidation.js';
import { compareAssessments } from '../../logic/stakeholder/assessmentComparison.js';
import { formatResultNumber, stakeholderResultLabels } from '../../constants/stakeholderResultLabels.js';
import { runHistoryLabels } from '../../constants/runHistoryLabels.js';
import { criterionText } from '../../constants/stakeholderLabels.js';

const props = defineProps({
    left: { type: Object, required: true },
    right: { type: Object, required: true },
    language: { type: String, default: 'nl' },
    catalogue: { type: Object, default: null },
});
const labels = computed(() => stakeholderResultLabels(props.language));
const history = computed(() => runHistoryLabels(props.language));
const valid = computed(() => validAssessment(props.left) && validAssessment(props.right));
const comparison = computed(() => valid.value ? compareAssessments(props.left, props.right) : null);
const number = value => formatResultNumber(value, props.language);
const signed = value => value === null ? labels.value.noDelta : (value > 0 ? '+' : '') + number(value);
function name(id) {
    if (props.catalogue?.catalogueVersion !== props.left.assessment.definition?.catalogueVersion
        || props.catalogue?.catalogueVersion !== props.right.assessment.definition?.catalogueVersion) return id;
    const item = props.catalogue?.criteria?.find(item => item.id === id);
    return item ? criterionText(item, props.language).label : id;
}
</script>

<template>
    <section class="comparison">
        <p v-if="!valid" role="alert">{{ labels.invalid }}</p>
        <p v-else-if="!comparison">{{ labels.pickTwo }}</p>
        <template v-else>
            <h4>{{ labels[comparison.kind] }}</h4>
            <p>{{ comparison.totalDelta === null ? labels.contextual : labels.comparable }}</p>
            <p v-if="comparison.incomplete" class="notice">{{ labels.incomplete }}</p>
            <p v-if="comparison.metadataChanged">{{ labels.metadataChange }}</p>
            <p v-if="comparison.kind === 'sameRunDifferentRole'">{{ labels.interests }}</p>
            <div v-if="comparison.totalDelta !== null" class="total-delta">
                {{ labels.delta }} <strong data-total-delta>{{ signed(comparison.totalDelta) }}</strong>
            </div>
            <div class="table-scroll">
                <table>
                    <thead><tr>
                        <th scope="col">{{ history.criterion }}</th>
                        <th scope="col">A / 100</th><th scope="col">B / 100</th>
                        <th scope="col">{{ labels.criterionDelta }}</th>
                        <th scope="col">{{ labels.changes }}</th>
                    </tr></thead>
                    <tbody>
                        <tr v-for="row in comparison.criteria" :key="row.id">
                            <th scope="row">{{ name(row.id) }}</th>
                            <td>{{ number(row.left?.score) }}</td>
                            <td>{{ number(row.right?.score) }}</td>
                            <td>{{ signed(row.delta) }}</td>
                            <td :class="{ changed: row.changes.length }">{{ row.changes.length ? row.changes.map(key => labels[key]).join(' · ') : labels.unchanged }}</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </template>
    </section>
</template>

<style scoped>
.comparison { display: grid; gap: 8px; border: 1px solid #d5dce3; border-radius: 6px; padding: 14px; background: #f3f6f9; min-width: 0; }
h4 { font-weight: 700; margin: 0; }
p { font-size: .875rem; margin: 0; }
.notice { color: #86560f; }
.total-delta { display: flex; justify-content: space-between; gap: 10px; align-items: center; padding: 8px 12px; background: #e8f2fc; border-radius: 4px; }
.total-delta strong { font-size: 1.2rem; color: #07599e; }
.table-scroll { overflow-x: auto; }
table { width: 100%; font-size: .875rem; border-collapse: collapse; text-align: left; }
th, td { padding: 8px; border-bottom: 1px solid #d5dce3; vertical-align: top; }
.changed { color: #86560f; font-weight: 600; }
</style>
