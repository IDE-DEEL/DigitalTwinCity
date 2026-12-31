<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import StakeholderRoleSelector from './StakeholderRoleSelector.vue';
import StakeholderCriteriaEditor from './StakeholderCriteriaEditor.vue';
import StakeholderDefinitionTransfer from './StakeholderDefinitionTransfer.vue';
import { useStakeholderConfigStore } from '../../stores/stakeholderConfigStore.js';
import { stakeholderLabels, translatedText } from '../../constants/stakeholderLabels.js';
import {
    fetchStakeholderCatalogue, validateStakeholderConfiguration,
} from '../../logic/stakeholder/stakeholderConfigApi.js';

const props = defineProps({
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
});
const emit = defineEmits(['close']);
const store = useStakeholderConfigStore();
const labels = computed(() => stakeholderLabels(props.language));
const isConfirmed = computed(() => store.confirmedIds.includes(store.selectedRoleId));
const dialog = ref(null);
let previousFocus;

function load() {
    return store.loadCatalogue(fetchStakeholderCatalogue);
}
function add(id) {
    if (!props.locked) store.addCriterion(id);
}
function remove(id) {
    if (!props.locked) store.removeCriterion(id);
}
function update(id, field, value) {
    if (!props.locked) store.updateCriterion(id, field, value);
}
function reset() {
    if (!props.locked) store.resetRole();
}
function confirm() {
    if (!props.locked && !isConfirmed.value) return store.confirmRole(validateStakeholderConfiguration);
}

function handleKey(event) {
    if (event.key === 'Escape') {
        event.preventDefault();
        emit('close');
        return;
    }
    if (event.key !== 'Tab') return;
    const controls = [...dialog.value.querySelectorAll(
        'button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), summary',
    )].filter(element => {
        const closed = element.closest('details:not([open])');
        return !closed || element === closed.querySelector('summary');
    });
    if (!controls.length) return;
    const first = controls[0], last = controls[controls.length - 1];
    if (event.shiftKey && (document.activeElement === first || document.activeElement === dialog.value)) {
        event.preventDefault();
        last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
    }
}

watch(() => props.locked, locked => {
    if (locked) store.cancelValidations();
});
onMounted(() => {
    previousFocus = document.activeElement;
    dialog.value.focus();
    load();
});
onBeforeUnmount(() => {
    store.cancelValidations();
    previousFocus?.focus();
});
</script>

<template>
    <Teleport to="body">
        <div class="stakeholder-overlay" @click.self="emit('close')">
            <section
                ref="dialog"
                class="stakeholder-dialog"
                role="dialog"
                aria-modal="true"
                aria-labelledby="stakeholder-title"
                tabindex="-1"
                @keydown="handleKey"
            >
                <header class="dialog-header">
                    <div>
                        <h2 id="stakeholder-title">{{ labels.title }}</h2>
                        <p>{{ labels.scope }}</p>
                    </div>
                    <BaseButton variant="x" :aria-label="labels.close" @click="emit('close')">×</BaseButton>
                </header>

                <div v-if="store.loading" class="dialog-message" role="status">{{ labels.loading }}</div>
                <div v-else-if="store.loadError" class="dialog-message">
                    <p role="alert">{{ labels.loadError }}</p>
                    <BaseButton @click="load">{{ labels.retry }}</BaseButton>
                </div>

                <template v-else-if="store.catalogue">
                    <p v-if="locked" class="locked-message" role="status">{{ labels.locked }}</p>
                    <div class="dialog-body">
                        <StakeholderDefinitionTransfer :language="language" :locked="locked" />
                        <StakeholderRoleSelector
                            :roles="store.catalogue.roles"
                            :selected-id="store.selectedRoleId"
                            :confirmed-ids="store.confirmedIds"
                            :language="language"
                            @select="store.selectRole"
                        />
                        <div v-if="store.selectedDraft" class="role-editor">
                            <div class="role-introduction">
                                <div class="intro-heading">
                                    <h3>{{ translatedText(store.selectedRole.labels, language) }}</h3>
                                    <span class="role-status" :class="{ 'is-confirmed': isConfirmed }">
                                        {{ isConfirmed ? labels.confirmed : labels.draft }}
                                    </span>
                                </div>
                                <p>{{ translatedText(store.selectedRole.descriptions, language) }}</p>
                                <p><strong>{{ labels.interests }}:</strong> {{ translatedText(store.selectedRole.interests, language) }}</p>
                            </div>
                            <p class="interpretation">{{ labels.possibleInterpretation }}</p>
                            <div class="swing-explanation">
                                <h4>{{ labels.swingTitle }}</h4>
                                <p>{{ labels.swingHelp }}</p>
                            </div>
                            <StakeholderCriteriaEditor
                                :key="store.selectedRoleId"
                                :catalogue="store.catalogue.criteria"
                                :indicators="store.catalogue.indicators"
                                :selected="store.selectedDraft.criteria"
                                :examples="store.currentExamples"
                                :shares="store.currentShares"
                                :errors="store.currentValidation.rows"
                                :formula-error="store.currentFormulaError"
                                :language="language"
                                :locked="locked"
                                @add="add"
                                @remove="remove"
                                @weight="(id, value) => update(id, 'weight', value)"
                                @why="(id, value) => update(id, 'why', value)"
                                @formula="(id, value) => update(id, 'formula', value)"
                                @reset-formula="id => !locked && store.resetFormula(id)"
                            />
                            <p v-for="error in store.currentValidation.global" :key="error" class="error" role="alert">
                                {{ labels[error] }}
                            </p>
                        </div>
                        <p v-else class="select-prompt">{{ labels.selectPrompt }}</p>
                    </div>

                    <footer v-if="store.selectedDraft" class="dialog-footer">
                        <div class="footer-status" aria-live="polite">
                            <p v-if="store.currentError" class="error" role="alert">
                                {{ labels.validationError }} {{ store.currentError }}
                            </p>
                            <p v-else-if="isConfirmed" class="confirmed-message">{{ labels.saved }}</p>
                        </div>
                        <div class="dialog-actions">
                            <BaseButton class="reset-button" :disabled="locked" @click="reset">{{ labels.reset }}</BaseButton>
                            <BaseButton
                                :disabled="locked || store.currentPending || !store.currentValidation.valid || isConfirmed"
                                @click="confirm"
                            >{{ store.currentPending ? labels.validating : labels.confirm }}</BaseButton>
                        </div>
                    </footer>
                </template>
            </section>
        </div>
    </Teleport>
</template>

<style scoped>
.stakeholder-overlay {
    position: fixed;
    inset: 0;
    z-index: 60;
    background: rgb(0 0 0 / 45%);
    backdrop-filter: blur(3px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
}
.stakeholder-dialog {
    background: #fff;
    color: #172f46;
    border-radius: var(--rounded-lg, 8px);
    box-shadow: 0 12px 32px rgb(0 0 0 / 20%);
    width: min(1050px, 100%);
    max-height: 94vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}
.dialog-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    padding: 16px 22px;
    border-bottom: 1px solid #d5dce3;
}
.dialog-header h2 { font-size: 1.4rem; font-weight: 700; margin: 0; }
.dialog-header p { color: #475569; font-size: var(--text-sm, .875rem); margin: 4px 0 0; }
.dialog-body {
    flex: 1;
    min-height: 0;
    overflow: auto;
    background: #f5f7fa;
    display: grid;
    grid-template-columns: minmax(200px, 265px) minmax(0, 1fr);
    gap: 22px;
    padding: 20px 22px;
    align-items: start;
}
.role-editor { display: flex; flex-direction: column; min-width: 0; gap: 12px; }
.role-introduction h3 { font-size: var(--text-xl, 1.25rem); font-weight: 700; margin: 0; }
.role-introduction p { margin: 6px 0 0; font-size: var(--text-sm, .875rem); color: #334155; }
.intro-heading { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.role-status { color: #475569; background: #e7ecf1; font-size: .75rem; border-radius: 4px; padding: 4px 7px; }
.role-status.is-confirmed { color: #17653a; background: #e1f3e8; }
.interpretation, .swing-explanation, .locked-message {
    padding: 10px 12px;
    font-size: var(--text-sm, .875rem);
    line-height: 1.5;
}
.interpretation { background: #e8f2fc; border-left: 3px solid #0965b6; margin: 0; }
.swing-explanation { background: white; border: 1px solid #d5dce3; border-radius: 6px; }
.swing-explanation h4 { font-weight: 700; margin: 0 0 3px; }
.swing-explanation p { margin: 0; }
.locked-message { color: #614100; background: #fff5d9; margin: 0; }
.dialog-message { display: grid; justify-items: start; gap: 12px; padding: 22px; }
.select-prompt { color: #475569; padding: 12px; }
.dialog-footer { border-top: 1px solid #d5dce3; padding: 12px 22px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.footer-status { flex: 1 1 260px; font-size: var(--text-sm, .875rem); }
.dialog-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-left: auto; }
.dialog-actions :deep(.base-button) { font-size: var(--text-sm, .875rem); padding: 8px 12px; }
.reset-button:not(:disabled) { background: #fff; color: #07599e; border: 1px solid #b6c4d2; }
.reset-button:not(:disabled):hover { background: #edf6ff; }
.error { color: #a12525; font-size: var(--text-sm, .875rem); margin: 0; overflow-wrap: anywhere; }
.confirmed-message { color: #17653a; margin: 0; }
@media (max-width: 720px) {
    .stakeholder-overlay { padding: 8px; }
    .dialog-body { grid-template-columns: 1fr; gap: 16px; padding: 12px; }
    .dialog-header, .dialog-footer { padding: 12px; }
    .dialog-actions { margin: 0; }
}
</style>
