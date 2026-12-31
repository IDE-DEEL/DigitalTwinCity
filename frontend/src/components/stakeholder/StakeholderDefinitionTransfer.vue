<script setup>
import { computed, ref, watch } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import { useStakeholderConfigStore } from '../../stores/stakeholderConfigStore.js';
import { stakeholderExchangeLabels } from '../../constants/stakeholderExchangeLabels.js';
import { serializeDefinition, downloadJson, jsonFilename } from '../../logic/stakeholder/definitionExchange.js';

const props = defineProps({
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
});
const store = useStakeholderConfigStore();
const labels = computed(() => stakeholderExchangeLabels(props.language));
const confirmed = computed(() => store.getConfirmedDefinitions().find(item =>
    item.stakeholder === store.selectedRole?.definition.stakeholder));
const exportError = ref('');
watch(() => store.selectedRoleId, () => { exportError.value = ''; });

function exportDefinition() {
    exportError.value = '';
    if (!confirmed.value) return;
    try {
        downloadJson(serializeDefinition(confirmed.value),
            jsonFilename('stakeholder-definition', store.selectedRoleId));
    } catch (reason) {
        exportError.value = reason?.message || labels.value.unsupported;
    }
}

function updateMetadata(field, value) {
    if (!props.locked) store.updateMetadata(field, value);
}
</script>

<template>
    <section class="definition-transfer" :aria-label="labels.title">
        <h3>{{ labels.title }}</h3>
        <div v-if="store.selectedDraft" class="metadata">
            <label>
                {{ labels.author }} ({{ labels.optional }})
                <input data-definition-author type="text" :value="store.selectedDraft.author"
                    :disabled="locked" @input="updateMetadata('author', $event.target.value)" />
            </label>
            <label>
                {{ labels.cohort }} ({{ labels.optional }})
                <input data-definition-cohort type="text" :value="store.selectedDraft.cohort"
                    :disabled="locked" @input="updateMetadata('cohort', $event.target.value)" />
            </label>
        </div>
        <div class="transfer-actions">
            <BaseButton data-export-definition :disabled="!confirmed" @click="exportDefinition">{{ labels.exportDefinition }}</BaseButton>
        </div>
        <p v-if="!confirmed" class="transfer-note">{{ labels.exportHelp }}</p>
        <p v-if="exportError" role="alert" class="transfer-error">{{ labels.exportFailed }} {{ exportError }}</p>
    </section>
</template>

<style scoped>
.definition-transfer { grid-column: 1 / -1; display: grid; gap: 10px; padding: 14px; min-width: 0; border: 1px solid #d5dce3; border-radius: 6px; background: white; }
h3 { margin: 0; font-weight: 700; font-size: 1rem; }
.metadata { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr)); gap: 10px; }
label { display: grid; gap: 4px; font-size: .875rem; font-weight: 600; }
input { width: 100%; padding: 8px; border: 1px solid #b6c4d2; border-radius: 4px; font-weight: 400; }
.transfer-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.transfer-actions :deep(.base-button) { font-size: .875rem; padding: 8px 12px; }
.transfer-note { color: #475569; font-size: .875rem; margin: 0; }
.transfer-error { color: #a12525; font-size: .875rem; margin: 0; overflow-wrap: anywhere; }
</style>
