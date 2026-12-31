<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue';
import { useLanguageStore } from '../../stores/index.js';
import { BaseButton } from '../CustomComponents.js';

import { stakeholderResultLabels } from '../../constants/stakeholderResultLabels.js';

const langStore = useLanguageStore();
const labels = computed(() => stakeholderResultLabels(langStore.currentLanguage));
const selectedView = ref('legacy');

const props = defineProps({
    isOpen: {
        type: Boolean,
        required: true
    },
    title: {
        type: String,
        default: ''
    }
});

const emit = defineEmits(['close']);
watch(() => props.isOpen, (open) => {
    if (!open) selectedView.value = 'legacy';
});

const closeModal = () => {
    emit('close');
};

const handleKeyDown = (event) => {
    if (event.key === 'Escape' && props.isOpen) {
        closeModal();
    }
};

onMounted(() => {
    window.addEventListener('keydown', handleKeyDown);
});

onBeforeUnmount(() => {
    window.removeEventListener('keydown', handleKeyDown);
});
</script>

<template>
    <div v-if="isOpen" @click.self="closeModal" class="modal-overlay">
        <div class="modal-content" :class="{ 'stakeholder-wide': $slots['stakeholder-results'] && selectedView === 'stakeholders' }">
            <!-- Header -->
            <div class="modal-header">
                <h2 class="modal-title">{{ langStore.getLabel('statsModal.simTitle') }}</h2>
                <BaseButton
                    @click="emit('close')"
                    variant="x"
                >
                    {{ langStore.getLabel('misc.closeButton') }}
                </BaseButton>
            </div>

            <nav v-if="$slots['stakeholder-results']" class="result-tabs" :aria-label="labels.title">
                <button type="button" :aria-pressed="selectedView === 'legacy'" @click="selectedView = 'legacy'">{{ labels.legacy }}</button>
                <button type="button" :aria-pressed="selectedView === 'stakeholders'" @click="selectedView = 'stakeholders'">{{ labels.title }}</button>
            </nav>
            <div v-show="selectedView === 'legacy' || !$slots['stakeholder-results']">
            <!-- Concerns Statistics -->
            <slot name="concerns-statistics"></slot>

            <hr v-if="$slots['concerns-statistics'] && $slots['run-statistics']" class="section-divider" /> 

            <!-- Run Statistics -->
            <slot name="run-statistics"></slot>
            </div>
            <slot v-if="selectedView === 'stakeholders'" name="stakeholder-results"></slot>
        </div>
    </div>
</template>

<style scoped>
/* Ensure modal is on top of everything */
:deep(.fixed) {
    z-index: 50;
}

.modal-overlay {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 50;
    backdrop-filter: blur(4px);
    background-color: rgba(0, 0, 0, 0.4);
}

.modal-content {
    background-color: white;
    border-radius: var(--rounded-lg);
    box-shadow:
        0 10px 15px -3px rgba(0, 0, 0, 0.1),
        0 4px 6px -4px rgba(0, 0, 0, 0.1);
    width: 100%;
    max-width: 42rem;
    max-height: 95vh;
    overflow: auto;
}

.stakeholder-wide { max-width: 76rem; }
.result-tabs { display: flex; flex-wrap: wrap; gap: 8px; padding: 12px 24px; border-bottom: 1px solid #d5dce3; }
.result-tabs button { padding: 8px 12px; border-radius: 4px; border: 1px solid #b6c4d2; color: #07599e; background: white; }
.result-tabs button[aria-pressed="true"] { background: #07599e; color: white; }

.modal-header {
    position: sticky;
    top: 0;
    background-color: white;
    border-bottom-width: 1px;
    border-bottom-style: solid;
    border-bottom-color: #d1d5db;
    padding: 1.5rem;
    padding-top: 0.75rem;
    padding-bottom: 0.75rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

.modal-title {
    font-size: var(--text-xl);
    line-height: 1.75rem;
    font-weight: var(--font-bold);
}

.section-divider {
    height: 2px;
    width: 90%;
    margin: auto;
    background: linear-gradient(to right, var(--color-primary-blue-hover), var(--color-primary-blue));
}
</style>