import { computed, ref } from 'vue';
import { defineStore } from 'pinia';
import { definitionDocument } from '../logic/stakeholder/definitionExchange.js';
import { relativeWeights, validateStakeholderDraft } from '../logic/stakeholder/configuration.js';

const copy = value => JSON.parse(JSON.stringify(value));
const learnerCriterion = definition => ({ ...copy(definition), why: '' });

function checkCatalogue(data) {
    if (!data || !Array.isArray(data.roles) || !data.roles.length
        || !Array.isArray(data.indicators) || !Array.isArray(data.criteria) || !data.criterionDefaults
        || !Number.isInteger(data.schemaVersion) || !Number.isInteger(data.catalogueVersion)) {
        throw new Error('Invalid stakeholder catalogue response.');
    }
    const ids = new Set();
    for (const role of data.roles) {
        if (typeof role.id !== 'string' || ids.has(role.id)
            || !role.labels || !role.descriptions || !role.interests || !role.examples
            || role.definition?.schemaVersion !== data.schemaVersion
            || role.definition?.catalogueVersion !== data.catalogueVersion
            || !validateStakeholderDraft(role.definition, data.criteria).valid) {
            throw new Error('Invalid starter role in stakeholder catalogue.');
        }
        ids.add(role.id);
    }
    for (const criterion of data.criteria) {
        const starter = data.criterionDefaults[criterion.id];
        if (!starter?.exampleWhy || starter.definition?.criterion !== criterion.id
            || !validateStakeholderDraft({ criteria: [starter.definition] }, data.criteria).valid) {
            throw new Error('Invalid criterion starter in stakeholder catalogue.');
        }
    }
}

// Drafts and confirmed snapshots are separate from the legacy simulation state.
export const useStakeholderConfigStore = defineStore('stakeholderConfig', () => {
    const catalogue = ref(null);
    const selectedRoleId = ref(null);
    const drafts = ref({});
    const confirmed = ref({});
    const pending = ref({});
    const errors = ref({});
    const formulaErrors = ref({});
    const loading = ref(false);
    const loadError = ref('');
    const requests = new Map();
    let loadRequest = null;

    const selectedRole = computed(() => catalogue.value?.roles.find(role => role.id === selectedRoleId.value));
    const selectedDraft = computed(() => drafts.value[selectedRoleId.value] ?? null);
    const confirmedIds = computed(() => Object.keys(confirmed.value));
    const currentValidation = computed(() => validateStakeholderDraft(selectedDraft.value, catalogue.value?.criteria ?? []));
    const currentShares = computed(() => relativeWeights(selectedDraft.value?.criteria ?? []));
    const currentExamples = computed(() => Object.fromEntries(
        (selectedDraft.value?.criteria ?? []).map(item => [
            item.criterion,
            selectedRole.value?.examples[item.criterion] ?? catalogue.value?.criterionDefaults[item.criterion]?.exampleWhy,
        ]),
    ));
    const currentPending = computed(() => Boolean(pending.value[selectedRoleId.value]));
    const currentError = computed(() => errors.value[selectedRoleId.value] ?? '');
    const currentFormulaError = computed(() => formulaErrors.value[selectedRoleId.value] ?? null);

    function initialize(data) {
        if (catalogue.value) return;
        checkCatalogue(data);
        catalogue.value = copy(data);
    }

    async function loadCatalogue(fetchCatalogue) {
        if (catalogue.value || loading.value) return;
        const token = Symbol();
        loadRequest = token;
        loading.value = true;
        loadError.value = '';
        try {
            const result = await fetchCatalogue();
            if (loadRequest === token) initialize(result);
        } catch {
            if (loadRequest === token) loadError.value = 'loadError';
        } finally {
            if (loadRequest === token) {
                loadRequest = null;
                loading.value = false;
            }
        }
    }

    function newDraft(role) {
        return {
            ...copy(role.definition),
            criteria: role.definition.criteria.map(learnerCriterion),
        };
    }

    function selectRole(id) {
        const role = catalogue.value?.roles.find(item => item.id === id);
        if (!role) return false;
        if (!Object.hasOwn(drafts.value, id)) drafts.value[id] = newDraft(role);
        selectedRoleId.value = id;
        return true;
    }

    function invalidate(id) {
        // A response for an edited or reset draft must never confirm the new draft.
        requests.delete(id);
        delete pending.value[id];
        delete confirmed.value[id];
        delete errors.value[id];
        delete formulaErrors.value[id];
    }

    function addCriterion(id) {
        const draft = selectedDraft.value;
        const role = selectedRole.value;
        if (!draft || !Object.hasOwn(catalogue.value.criterionDefaults, id)
            || draft.criteria.some(item => item.criterion === id)) return false;
        const definition = role.definition.criteria.find(item => item.criterion === id)
            ?? catalogue.value.criterionDefaults[id].definition;
        invalidate(role.id);
        draft.criteria.push(learnerCriterion(definition));
        return true;
    }

    function removeCriterion(id) {
        const draft = selectedDraft.value;
        if (!draft || !draft.criteria.some(item => item.criterion === id)) return false;
        invalidate(selectedRoleId.value);
        draft.criteria = draft.criteria.filter(item => item.criterion !== id);
        return true;
    }

    function updateCriterion(id, field, value) {
        const criterion = selectedDraft.value?.criteria.find(item => item.criterion === id);
        if (!criterion || !['weight', 'why', 'formula'].includes(field)) return false;
        if (field === 'formula' && typeof value !== 'string') return false;
        if (Object.is(criterion[field], value)) return true;
        invalidate(selectedRoleId.value);
        criterion[field] = value;
        // A justification for the previous formula is not a justification of new bounds.
        if (field === 'formula') criterion.why = '';
        return true;
    }

    function updateMetadata(field, value) {
        const draft = selectedDraft.value;
        if (!draft || !['author', 'cohort', 'description'].includes(field) || typeof value !== 'string') return false;
        if (draft[field] === value) return true;
        invalidate(selectedRoleId.value);
        draft[field] = value;
        return true;
    }

    function resetFormula(id) {
        const role = selectedRole.value;
        const starter = role?.definition.criteria.find(item => item.criterion === id)
            ?? catalogue.value?.criterionDefaults[id]?.definition;
        return Boolean(starter && updateCriterion(id, 'formula', starter.formula));
    }

    function resetRole() {
        const role = selectedRole.value;
        if (!role) return false;
        invalidate(role.id);
        drafts.value[role.id] = newDraft(role);
        return true;
    }

    async function confirmRole(validate) {
        const id = selectedRoleId.value;
        if (!id || currentPending.value || !currentValidation.value.valid) return false;
        const snapshot = copy(selectedDraft.value);
        const token = Symbol();
        requests.set(id, token);
        pending.value[id] = true;
        delete errors.value[id];
        delete formulaErrors.value[id];
        try {
            // The client must receive a successful backend validation response.
            await validate(copy(snapshot));
            if (requests.get(id) !== token) return false;
            confirmed.value[id] = snapshot;
            return true;
        } catch (error) {
            if (requests.get(id) === token) {
                errors.value[id] = error?.message || 'Validation failed.';
                if (error?.code === 'invalid_formula' && typeof error.criterion === 'string') {
                    formulaErrors.value[id] = { criterion: error.criterion, message: errors.value[id] };
                }
            }
            return false;
        } finally {
            if (requests.get(id) === token) {
                requests.delete(id);
                delete pending.value[id];
            }
        }
    }

    function importedRoleId(definition) {
        try {
            const snapshot = definitionDocument(definition);
            if (!catalogue.value || snapshot.schemaVersion !== catalogue.value.schemaVersion
                || snapshot.catalogueVersion !== catalogue.value.catalogueVersion
                || !validateStakeholderDraft(snapshot, catalogue.value.criteria).valid) return null;
            return catalogue.value.roles.find(role =>
                role.definition.stakeholder === snapshot.stakeholder)?.id ?? null;
        } catch {
            return null;
        }
    }

    function applyValidatedDefinition(definition) {
        // Only called after backend validation and explicit learner acceptance.
        // Clone before editing; the imported snapshot must remain independent.
        const id = importedRoleId(definition);
        if (!id) return false;
        const snapshot = definitionDocument(definition);
        invalidate(id);
        drafts.value[id] = copy(snapshot);
        confirmed.value[id] = copy(snapshot);
        selectedRoleId.value = id;
        return true;
    }

    function getConfirmedDefinitions() {
        // Callers for later scoring receive copies, not references to mutable drafts.
        // Track the reactive key list so computed callers update when a role
        // is confirmed or invalidated. Object.hasOwn alone does not track it.
        const ids = new Set(confirmedIds.value);
        return copy(catalogue.value?.roles
            .filter(role => ids.has(role.id))
            .map(role => confirmed.value[role.id]) ?? []);
    }

    function cancelValidations() {
        requests.clear();
        pending.value = {};
    }

    function clearSession() {
        cancelValidations();
        loadRequest = null;
        catalogue.value = null;
        selectedRoleId.value = null;
        drafts.value = {};
        confirmed.value = {};
        errors.value = {};
        formulaErrors.value = {};
        loading.value = false;
        loadError.value = '';
    }

    return {
        catalogue, selectedRoleId, selectedRole, selectedDraft, drafts, confirmedIds,
        currentValidation, currentShares, currentExamples, currentPending, currentError, currentFormulaError,
        loading, loadError, initialize, loadCatalogue, selectRole, addCriterion,
        removeCriterion, updateCriterion, updateMetadata, resetFormula, resetRole, confirmRole, getConfirmedDefinitions,
        importedRoleId, applyValidatedDefinition, cancelValidations, clearSession,
    };
});
