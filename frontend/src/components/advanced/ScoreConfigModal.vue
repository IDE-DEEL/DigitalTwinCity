<script setup>
import { computed, ref, onMounted, onBeforeUnmount } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import Slider from '../base/Slider.vue';
import { DEFAULT_SCORE_WEIGHTS, SCORE_CATEGORIES, isValidScoreWeights, DEFAULT_SCORE_ADVANCED, isValidScoreAdvanced } from '../../constants/scoreConfig.js';

const props = defineProps({
    weights: { type: Object, required: true },
    advanced: { type: Object, default: () => ({ ...DEFAULT_SCORE_ADVANCED }) },
    locked: { type: Boolean, default: false },
});
const emit = defineEmits(['save', 'close']);
const draft = ref({ ...props.weights });
const advancedDraft = ref({ ...props.advanced });
const expanded = ref(false);
const fields = [
    { key: 'co2EmissionDivisor', label: 'CO₂ emission divisor', min: 0, help: 'Higher values reduce the CO₂ deduction. Emission input is currently fixed.' },
    { key: 'wrongWayPenalty', label: 'Lane departure penalty', min: 0, max: 100, help: 'Points deducted when a car leaves its lane.' },
    { key: 'idleTimeReferenceSec', label: 'Idle time reference (seconds)', min: 0, help: 'Time at which the maximum idle penalty is reached.' },
    { key: 'maxIdleTimePenalty', label: 'Maximum idle penalty', min: 0, max: 100, help: 'Maximum points deducted for idling.' },
    { key: 'speedWearFactor', label: 'Speed wear factor', min: 0, help: 'Higher values increase the speed-related wear deduction.' },
];
function updatePair(first, second, event) {
    if (props.locked) return;
    const value = Number(event.target.value) / 100;
    advancedDraft.value[first] = value;
    advancedDraft.value[second] = 1 - value;
}
const total = computed(() => SCORE_CATEGORIES.reduce((sum, key) => sum + draft.value[key], 0));
const valid = computed(() => isValidScoreWeights(draft.value));
const advancedValid = computed(() => isValidScoreAdvanced(advancedDraft.value));
const dialog = ref(null);
let previousFocus;
function reset() {
    if (!props.locked) {
        draft.value = { ...DEFAULT_SCORE_WEIGHTS };
        advancedDraft.value = { ...DEFAULT_SCORE_ADVANCED };
    }
}
function save() {
    if (!props.locked && valid.value && advancedValid.value) emit('save', { ...draft.value }, { ...advancedDraft.value });
}
function handleKey(event) {
    if (event.key === 'Escape') emit('close');
    if (event.key !== 'Tab') return;
    const controls = [...dialog.value.querySelectorAll('button:not(:disabled), input:not(:disabled)')];
    if (!controls.length) return;
    const first = controls[0], last = controls[controls.length - 1];
    if (event.shiftKey && (document.activeElement === first || document.activeElement === dialog.value)) {
        event.preventDefault(); last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault(); first.focus();
    }
}
onMounted(() => { previousFocus = document.activeElement; dialog.value.focus(); });
onBeforeUnmount(() => previousFocus?.focus());
</script>

<template>
    <Teleport to="body">
        <div class="score-overlay" @click.self="emit('close')">
            <section ref="dialog" class="score-dialog" role="dialog" aria-modal="true"
                aria-labelledby="score-settings-title" tabindex="-1" @keydown="handleKey">
                <header class="score-header">
                    <h2 id="score-settings-title">Score settings</h2>
                    <BaseButton variant="x" aria-label="Close score settings" @click="emit('close')">×</BaseButton>
                </header>
                <p>Configure the importance of each scoring category.</p>
                <p v-if="locked" role="status">Settings are locked during a simulation.</p>
                <div v-for="key in SCORE_CATEGORIES" :key="key" class="score-row">
                    <Slider :name="key.charAt(0).toUpperCase() + key.slice(1)" min="0" max="20"
                        :disabled="locked" v-model="draft[key]" />
                    <span class="score-share">{{ total ? (draft[key] / total * 100).toFixed(1) : '0.0' }}%</span>
                </div>
                <div class="score-total"><strong>Total weight</strong><strong>{{ total }}</strong></div>
                <p v-if="!valid" role="alert" class="score-error">At least one weight must be greater than zero. All weights must be between 0 and 20.</p>
                <button type="button" class="advanced-toggle" :aria-expanded="expanded" aria-controls="advanced-score-settings" @click="expanded = !expanded">{{ expanded ? 'Hide' : 'Show' }} advanced settings</button>
                <section v-if="expanded" id="advanced-score-settings" class="advanced-settings">
                    <h3>Advanced settings</h3>
                    <div v-for="field in fields" :key="field.key" class="advanced-field">
                        <label :for="field.key">{{ field.label }}</label>
                        <input :id="field.key" type="number" step="any" :min="field.min" :max="field.max"
                            :disabled="locked" v-model.number="advancedDraft[field.key]" :aria-describedby="field.key + '-help'" />
                        <small :id="field.key + '-help'">{{ field.help }}</small>
                    </div>
                    <label for="profit-share">Profit / budget: {{ Math.round(advancedDraft.profitWeight * 100) }}% / {{ Math.round(advancedDraft.budgetWeight * 100) }}%</label>
                    <input id="profit-share" type="range" min="0" max="100" step="1" :disabled="locked" :value="advancedDraft.profitWeight * 100" @input="updatePair('profitWeight', 'budgetWeight', $event)" />
                    <small>Changes the relative importance of profit and remaining budget.</small>
                    <label for="speed-share">Speed / PID wear: {{ Math.round(advancedDraft.speedWeight * 100) }}% / {{ Math.round(advancedDraft.pidWearWeight * 100) }}%</label>
                    <input id="speed-share" type="range" min="0" max="100" step="1" :disabled="locked" :value="advancedDraft.speedWeight * 100" @input="updatePair('speedWeight', 'pidWearWeight', $event)" />
                    <small>PID wear input is currently fixed; this changes its relative influence.</small>
                </section>
                <p v-if="!advancedValid" role="alert" class="score-error">Enter valid advanced settings. Divisors and reference time must be positive, penalties must be between 0 and 100, and internal weights must sum to 100%.</p>
                <footer class="score-actions">
                    <BaseButton :disabled="locked" @click="reset">Reset defaults</BaseButton>
                    <BaseButton :disabled="locked || !valid || !advancedValid" @click="save">Save settings</BaseButton>
                </footer>
            </section>
        </div>
    </Teleport>
</template>

<style scoped>
.score-overlay { position: fixed; inset: 0; z-index: 60; background: rgba(0,0,0,.4); backdrop-filter: blur(4px); display: flex; align-items: center; justify-content: center; padding: 1rem; }
.score-dialog { background: white; color: #222; border-radius: var(--rounded-lg); width: 100%; max-width: 36rem; max-height: 95vh; overflow: auto; padding: 1.5rem; box-shadow: 0 10px 25px #0003; }
.score-header, .score-total, .score-actions { display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
.score-header { border-bottom: 1px solid #ddd; padding-bottom: .75rem; }
.score-header h2 { font-size: var(--text-xl); font-weight: bold; }
.score-dialog p { margin: .75rem 0; }
.score-row { display: grid; grid-template-columns: minmax(0, 1fr) 4rem; align-items: center; gap: 1rem; margin-top: .75rem; }
.score-share { text-align: right; font-variant-numeric: tabular-nums; }
.score-total { border-top: 1px solid #ddd; padding: .75rem 0; }
.score-actions { flex-wrap: wrap; margin-top: .75rem; }
.score-error { color: #b91c1c; }
.advanced-toggle { margin-top: 1rem; text-decoration: underline; cursor: pointer; }
.advanced-settings { display: grid; gap: .75rem; border-top: 1px solid #ddd; margin-top: .75rem; padding-top: .75rem; }
.advanced-field { display: grid; gap: .25rem; }
.advanced-field input { border: 1px solid #aaa; border-radius: .25rem; padding: .4rem; width: 100%; }
.advanced-settings small { color: #555; }
</style>
