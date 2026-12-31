import { afterEach, describe, expect, it, vi } from 'vitest';
import { effectScope, reactive } from 'vue';
import { useFormulaPreview } from '../useFormulaPreview.js';
import { completeFormula, tokenAt } from '../formulaCompletion.js';

let scope;
afterEach(() => scope?.stop());

function setup(formula = 'scale(km_total, 20, 0)', ids = ['km_total']) {
    const props = reactive({
        formula, locked: false, indicators: [
            { id: 'km_total', isCount: false },
            { id: 'lane_departures', isCount: true },
        ],
    });
    const api = {
        validate: vi.fn().mockResolvedValue(ids),
        preview: vi.fn().mockResolvedValue({ score: 75 }),
    };
    scope = effectScope();
    const state = scope.run(() => useFormulaPreview(props, api));
    return { props, api, state };
}

describe('formula preview state', () => {
    it('requires explicit finite nonnegative test values and accepts zero', async () => {
        const { state, api } = setup();
        expect(await state.validate()).toBe(true);
        expect(state.inputs.value.km_total).toBe('');
        expect(await state.preview()).toBe(false);
        for (const raw of [' ', '-1', 'Infinity', 'abc']) {
            state.setInput('km_total', raw);
            expect(state.valuesReady.value).toBe(false);
        }
        state.setInput('km_total', '0');
        expect(await state.preview()).toBe(true);
        expect(api.preview).toHaveBeenCalledWith('scale(km_total, 20, 0)', { km_total: 0 });
        expect(state.score.value).toBe(75);
    });

    it('rejects fractional counts and allows constant formulas', async () => {
        const { state, api, props } = setup('lane_departures', ['lane_departures']);
        await state.validate();
        state.setInput('lane_departures', '0.5');
        expect(state.valuesReady.value).toBe(false);
        state.setInput('lane_departures', '1');
        expect(state.valuesReady.value).toBe(true);
        props.formula = '0';
        api.validate.mockResolvedValue([]);
        await state.validate();
        api.preview.mockResolvedValue({ score: 0 });
        expect(await state.preview()).toBe(true);
        expect(state.score.value).toBe(0);
        expect(api.preview).toHaveBeenLastCalledWith('0', {});
    });

    it('discards delayed validation for an edited formula', async () => {
        const { state, api, props } = setup();
        let finish;
        api.validate.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
        const request = state.validate();
        props.formula = 'unknown';
        finish(['km_total']);
        expect(await request).toBe(false);
        expect(state.validated.value).toBe(false);
        expect(state.requiredIndicators.value).toEqual([]);
    });

    it.each(['formula', 'value', 'locked', 'unmount'])('discards delayed preview after %s changes', async change => {
        const { state, api, props } = setup();
        await state.validate();
        state.setInput('km_total', '5');
        let finish;
        api.preview.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
        const request = state.preview();
        if (change === 'formula') props.formula = '42';
        if (change === 'value') state.setInput('km_total', '6');
        if (change === 'locked') props.locked = true;
        if (change === 'unmount') scope.stop();
        finish({ score: 75 });
        expect(await request).toBe(false);
        expect(state.score.value).toBeNull();
    });

    it('clears a successful score on a failed new request', async () => {
        const { state, api } = setup();
        await state.validate();
        state.setInput('km_total', '5');
        await state.preview();
        expect(state.score.value).toBe(75);
        api.preview.mockRejectedValue(new Error('Division by zero.'));
        expect(await state.preview()).toBe(false);
        expect(state.score.value).toBeNull();
        expect(state.error.value).toBe('Division by zero.');
    });
});

describe('formula completion', () => {
    it('replaces only the current token within an expression', () => {
        const formula = 'min(km_toZZ, 10)';
        const token = tokenAt(formula, 9);
        expect(token.prefix).toBe('km_to');
        expect(completeFormula(formula, token, 'km_total')).toEqual({
            formula: 'min(km_total, 10)', caret: 12,
        });
    });

    it('inserts function parentheses only when needed', () => {
        expect(completeFormula('sc', tokenAt('sc', 2), 'scale', true)).toEqual({ formula: 'scale()', caret: 6 });
        expect(completeFormula('sc(1,2,3)', tokenAt('sc(1,2,3)', 2), 'scale', true).formula).toBe('scale(1,2,3)');
        expect(tokenAt('12', 2)).toBeNull();
    });
});
