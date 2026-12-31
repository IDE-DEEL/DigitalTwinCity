import { validAssessment } from './assessmentValidation.js';
import { definitionDocument } from './definitionExchange.js';

// Export only the selected persisted snapshot, not the current editable role,
// other assessments, or private account fields from a run.
export function assessmentDocument(selection) {
    if (!validAssessment(selection)) throw new Error('Invalid or incomplete saved assessment.');
    const { run, assessment } = selection;
    const { result } = assessment;
    return {
        kind: 'stakeholder-assessment',
        schemaVersion: 1,
        run: {
            schemaVersion: run.schemaVersion,
            runId: run.runId,
            scenario: run.scenario,
            startedAt: run.startedAt,
            endedAt: run.endedAt,
            status: run.status,
            demoMode: run.demoMode,
        },
        assessment: {
            schemaVersion: assessment.schemaVersion,
            assessmentId: assessment.assessmentId,
            runId: assessment.runId,
            createdAt: assessment.createdAt,
            definition: definitionDocument(assessment.definition),
            result: {
                schemaVersion: result.schemaVersion,
                runId: result.runId,
                role: definitionDocument(result.role),
                criteria: result.criteria.map(item => ({
                    criterion: item.criterion, value: item.value, formula: item.formula,
                    weight: item.weight, why: item.why, normalizedWeight: item.normalizedWeight,
                    score: item.score, contribution: item.contribution,
                    indicatorValues: { ...item.indicatorValues },
                })),
                total: result.total,
            },
        },
    };
}

export function serializeAssessment(selection) {
    return JSON.stringify(assessmentDocument(selection), null, 2) + '\n';
}
