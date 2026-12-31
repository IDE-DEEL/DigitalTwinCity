// Completion only suggests language tokens; the backend validates all expressions.
export const FORMULA_FUNCTIONS = ['scale', 'clamp', 'min', 'max'];

export function tokenAt(formula, caret) {
    const before = formula.slice(0, caret).match(/[A-Za-z0-9_]*$/)?.[0] ?? '';
    const after = formula.slice(caret).match(/^[A-Za-z0-9_]*/)?.[0] ?? '';
    if (before && !/^[A-Za-z]/.test(before)) return null;
    return { start: caret - before.length, end: caret + after.length, prefix: before };
}

export function completeFormula(formula, token, name, isFunction = false) {
    const suffix = formula.slice(token.end);
    const addParens = isFunction && !/^\s*\(/.test(suffix);
    const insertion = name + (addParens ? '()' : '');
    return {
        formula: formula.slice(0, token.start) + insertion + suffix,
        caret: token.start + name.length + (addParens ? 1 : 0),
    };
}
