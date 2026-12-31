<script setup>
import { computed } from 'vue';
import { stakeholderLabels, translatedText } from '../../constants/stakeholderLabels.js';

const props = defineProps({
    roles: { type: Array, required: true },
    selectedId: { type: String, default: null },
    confirmedIds: { type: Array, default: () => [] },
    language: { type: String, default: 'nl' },
});
const emit = defineEmits(['select']);
const labels = computed(() => stakeholderLabels(props.language));
</script>

<template>
    <nav class="role-selector" :aria-label="labels.selectRole">
        <h3>{{ labels.selectRole }}</h3>
        <button
            v-for="role in roles"
            :key="role.id"
            type="button"
            class="role-card"
            :class="{ 'role-selected': role.id === selectedId }"
            :aria-pressed="role.id === selectedId"
            :data-role="role.id"
            @click="emit('select', role.id)"
        >
            <span class="role-title">{{ translatedText(role.labels, language) }}</span>
            <span class="role-description">{{ translatedText(role.descriptions, language) }}</span>
            <span v-if="confirmedIds.includes(role.id)" class="role-confirmed">✓ {{ labels.confirmed }}</span>
        </button>
    </nav>
</template>

<style scoped>
.role-selector {
    display: flex;
    flex-direction: column;
    gap: 8px;
}
.role-selector h3 {
    font-size: var(--text-base, 1rem);
    font-weight: 700;
    margin: 0 0 4px;
}
.role-card {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
    background: white;
    border: 1px solid #d5dce3;
    border-radius: var(--rounded-md, 6px);
    padding: 12px;
    text-align: left;
    cursor: pointer;
}
.role-card:hover {
    border-color: var(--color-primary-blue, #0084ff);
}
.role-card:focus-visible {
    outline: 2px solid var(--color-primary-blue, #0084ff);
    outline-offset: 2px;
}
.role-card.role-selected {
    border-color: #0965b6;
    box-shadow: inset 3px 0 #0965b6;
    background: #edf6ff;
}
.role-title {
    color: #172f46;
    font-weight: 700;
}
.role-description {
    font-size: var(--text-sm, .875rem);
    color: #475569;
    line-height: 1.35;
}
.role-confirmed {
    font-size: var(--text-xs, .75rem);
    font-weight: 600;
    color: #17653a;
}
</style>
