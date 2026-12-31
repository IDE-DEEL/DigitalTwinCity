import { computed, onScopeDispose, ref, watch } from 'vue';
import { previewCriterionFormula, validateCriterionFormula } from './stakeholderConfigApi.js';

// Each editor owns an isolated, disposable preview. No simulation/store values are read.
export function useFormulaPreview(props, api = {
    validate: validateCriterionFormula, preview: previewCriterionFormula,
}) {
    const references = ref([]);
    const inputs = ref({});
    const validated = ref(false);
    const pending = ref('');
    const error = ref('');
    const score = ref(null);
    let revision = 0;

    function invalidateRequest() {
        revision += 1;
        pending.value = '';
        score.value = null;
        error.value = '';
    }

    function invalidateFormula() {
        invalidateRequest();
        references.value = [];
        validated.value = false;
    }

    watch(() => props.formula, invalidateFormula, { flush: 'sync' });
    watch(() => props.locked, invalidateFormula, { flush: 'sync' });
    onScopeDispose(invalidateRequest);

    const definitions = computed(() => new Map(props.indicators.map(item => [item.id, item])));
    const requiredIndicators = computed(() => references.value.map(id => definitions.value.get(id)));
    const valuesReady = computed(() => validated.value && requiredIndicators.value.every(item => {
        if (!item) return false;
        const raw = inputs.value[item.id];
        const value = Number(raw);
        return typeof raw === 'string' && raw.trim() !== '' && Number.isFinite(value)
            && value >= 0 && (!item.isCount || Number.isInteger(value));
    }));

    async function validate() {
        if (props.locked || pending.value) return false;
        invalidateFormula();
        const token = revision;
        pending.value = 'validate';
        try {
            const ids = await api.validate(props.formula);
            if (token !== revision) return false;
            if (ids.some(id => !definitions.value.has(id))) {
                throw new Error('The formula refers to an indicator missing from the catalogue.');
            }
            references.value = ids;
            inputs.value = Object.fromEntries(ids.map(id => [id, inputs.value[id] ?? '']));
            validated.value = true;
            return true;
        } catch (failure) {
            if (token === revision) error.value = failure?.message || 'Formula validation failed.';
            return false;
        } finally {
            if (token === revision) pending.value = '';
        }
    }

    function setInput(id, raw) {
        if (props.locked || !references.value.includes(id) || inputs.value[id] === raw) return;
        invalidateRequest();
        inputs.value[id] = raw;
    }

    async function preview() {
        if (props.locked || pending.value || !valuesReady.value) return false;
        invalidateRequest();
        const token = revision;
        pending.value = 'preview';
        const values = Object.fromEntries(references.value.map(id => [id, Number(inputs.value[id])]));
        try {
            const result = await api.preview(props.formula, values);
            if (token !== revision) return false;
            // The score is exclusively the backend evaluation result.
            score.value = result.score;
            return true;
        } catch (failure) {
            if (token === revision) error.value = failure?.message || 'Formula preview failed.';
            return false;
        } finally {
            if (token === revision) pending.value = '';
        }
    }

    return {
        requiredIndicators, inputs, validated, pending, error, score, valuesReady,
        validate, setInput, preview,
    };
}
