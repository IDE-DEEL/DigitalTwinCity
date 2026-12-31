<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import BaseButton from '../base/BaseButton.vue';
import StakeholderImportPreview from './StakeholderImportPreview.vue';
import { useStakeholderConfigStore } from '../../stores/stakeholderConfigStore.js';
import { stakeholderExchangeLabels } from '../../constants/stakeholderExchangeLabels.js';
import { validateDefinitionFile } from '../../logic/stakeholder/definitionImportApi.js';
import { serializeDefinition, downloadJson, jsonFilename, MAX_DEFINITION_BYTES } from '../../logic/stakeholder/definitionExchange.js';

const props = defineProps({
    language: { type: String, default: 'nl' },
    locked: { type: Boolean, default: false },
});
const store = useStakeholderConfigStore();
const labels = computed(() => stakeholderExchangeLabels(props.language));
const confirmed = computed(() => store.getConfirmedDefinitions().find(item =>
    item.stakeholder === store.selectedRole?.definition.stakeholder));
const exportError = ref('');
const importError = ref('');
const preview = ref(null);
const loading = ref(false);
const imported = ref(false);
const targetRole = computed(() => preview.value ? store.importedRoleId(preview.value) : null);
const overwrites = computed(() => Boolean(targetRole.value && store.drafts[targetRole.value]));
let controller;
let request = 0;

function cancelImport() {
    ++request;
    controller?.abort();
    controller = undefined;
    preview.value = null;
    importError.value = '';
    loading.value = false;
    imported.value = false;
}
watch(() => props.locked, locked => { if (locked) cancelImport(); });
onBeforeUnmount(cancelImport);

async function chooseFile(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file || props.locked) return;
    cancelImport();
    if (file.size > MAX_DEFINITION_BYTES) {
        importError.value = labels.value.tooLarge;
        return;
    }
    const current = ++request;
    controller = new AbortController();
    loading.value = true;
    try {
        const definition = await validateDefinitionFile(file, controller.signal);
        if (current !== request || props.locked) return;
        if (!store.importedRoleId(definition)) {
            importError.value = labels.value.incompatible;
            return;
        }
        preview.value = definition;
    } catch (reason) {
        if (current === request) {
            importError.value = reason?.code === 'file_too_large' ? labels.value.tooLarge
                : reason?.message || labels.value.unsupported;
        }
    } finally {
        if (current === request) {
            controller = undefined;
            loading.value = false;
        }
    }
}

function applyImport() {
    if (props.locked || loading.value || !preview.value) return;
    if (!store.applyValidatedDefinition(preview.value)) {
        importError.value = labels.value.incompatible;
        return;
    }
    cancelImport();
    imported.value = true;
}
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
            <label class="description-input">
                {{ labels.description }} ({{ labels.optional }})
                <textarea data-definition-description :value="store.selectedDraft.description" rows="2"
                    :disabled="locked" @input="updateMetadata('description', $event.target.value)"></textarea>
            </label>
        </div>
        <div class="transfer-actions">
            <BaseButton data-export-definition :disabled="!confirmed" @click="exportDefinition">{{ labels.exportDefinition }}</BaseButton>
            <label class="file-label">
                {{ labels.importDefinition }}
                <input data-import-definition type="file" accept=".json,application/json" :disabled="locked" @change="chooseFile" />
            </label>
        </div>
        <p class="transfer-note">{{ labels.importHelp }}</p>
        <p v-if="loading" role="status">{{ labels.loading }}</p>
        <p v-if="importError" role="alert" class="transfer-error">{{ labels.failed }} {{ importError }}</p>
        <p v-if="imported" role="status" class="transfer-success">{{ labels.applied }}</p>
        <StakeholderImportPreview v-if="preview" :definition="preview" :catalogue="store.catalogue"
            :language="language" :overwrites="overwrites" :locked="locked"
            @apply="applyImport" @cancel="cancelImport" />
        <p v-if="!confirmed" class="transfer-note">{{ labels.exportHelp }}</p>
        <p v-if="exportError" role="alert" class="transfer-error">{{ labels.exportFailed }} {{ exportError }}</p>
    </section>
</template>

<style scoped>
.definition-transfer { grid-column: 1 / -1; display: grid; gap: 10px; padding: 14px; min-width: 0; border: 1px solid #d5dce3; border-radius: 6px; background: white; }
h3 { margin: 0; font-weight: 700; font-size: 1rem; }
.metadata { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr)); gap: 10px; }
label { display: grid; gap: 4px; font-size: .875rem; font-weight: 600; }
input, textarea { width: 100%; padding: 8px; border: 1px solid #b6c4d2; border-radius: 4px; font-weight: 400; }
.transfer-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.transfer-actions :deep(.base-button) { font-size: .875rem; padding: 8px 12px; }
.transfer-note { color: #475569; font-size: .875rem; margin: 0; }
.transfer-error { color: #a12525; font-size: .875rem; margin: 0; overflow-wrap: anywhere; }
.description-input { grid-column: 1 / -1; }
.file-label { min-width: 0; flex: 1 1 230px; }
.file-label input { font-size: .875rem; }
.transfer-success { color: #17653a; font-size: .875rem; margin: 0; }
</style>
