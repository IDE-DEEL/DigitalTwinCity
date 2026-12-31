const labels = {
    nl: {
        legacy: 'Statistieken & legacy scores', title: 'Stakeholderresultaten',
        overview: 'Overzicht', compare: 'Vergelijken', assessment: 'Beoordeling',
        intro: 'Bekijk opgeslagen beoordelingen met de oorspronkelijke meetgegevens en beoordelingsregels.',
        empty: 'Nog geen opgeslagen runs. Voer eerst een simulatie uit.',
        noAssessments: 'Geen stakeholderbeoordelingen voor deze run. Maak een beoordeling via Opgeslagen simulaties.',
        pickTwo: 'Selecteer twee verschillende beoordelingen.',
        historical: 'Oorspronkelijk gebruikte definitie', created: 'Beoordeeld op',
        assessmentId: 'Beoordeling-ID', catalogue: 'Catalogusversie', value: 'Value tag',
        unavailable: 'Niet beschikbaar', unitUnknown: 'Eenheid niet beschikbaar',
        listError: 'Simulatieruns konden niet worden geladen.',
        detailError: 'De geselecteerde run kon niet worden geladen.',
        catalogueError: 'De catalogus kon niet worden geladen. Eenheden en catalogusnamen zijn mogelijk niet beschikbaar.',
        versionError: 'De bijbehorende catalogusversie is niet beschikbaar. Eenheden worden niet overgenomen uit een andere versie.',
        invalid: 'Deze opgeslagen beoordeling is onvolledig of ongeldig. De score kan niet betrouwbaar worden weergegeven.',
        sameRunDifferentRole: 'Dezelfde run, verschillende stakeholderrollen',
        sameRunDifferentDefinition: 'Dezelfde run, verschillende definities',
        differentRunsSameDefinition: 'Verschillende runs, dezelfde definitie',
        sameRunSameDefinition: 'Dezelfde run, dezelfde definitie',
        differentRunsDifferentDefinition: 'Verschillende runs en definities',
        contextual: 'De beoordelingsregels of perspectieven verschillen. Gebruik de scores als context, niet als bewijs dat een run beter of slechter is.',
        comparable: 'De definities zijn gelijk. Het verschil is B min A, in scorepunten; dit is geen algemene stadsscore.',
        incomplete: 'Minstens één run is niet volledig uitgevoerd. Houd rekening met de stopstatus en verzamelde meetperiode.',
        interests: 'Bekijk welke criteria en scores per perspectief verschillen. Een hoge score voor de ene rol kan samengaan met een lage score voor een andere rol.',
        delta: 'Verschil B − A (punten)', criterionDelta: 'Criteriumverschil B − A',
        changes: 'Verschillen in definitie', onlyA: 'Alleen A', onlyB: 'Alleen B',
        formulaChange: 'Formule', weightChange: 'Gewicht', relativeChange: 'Relatief gewicht',
        valueChange: 'Value tag', whyChange: 'Onderbouwing', metadataChange: 'Rol, versie of definitiemetadata verschilt.',
        unchanged: 'Gelijk', noDelta: 'Niet rechtstreeks vergelijkbaar', role: 'Stakeholderrol',
        details: 'Criteriumscores en onderbouwingen', retry: 'Opnieuw proberen',
    },
    en: {
        legacy: 'Statistics & legacy scores', title: 'Stakeholder results',
        overview: 'Overview', compare: 'Compare', assessment: 'Assessment',
        intro: 'View saved assessments with their original measurements and scoring rules.',
        empty: 'No saved runs yet. Run a simulation first.',
        noAssessments: 'No stakeholder assessments for this run. Create one in Saved simulations.',
        pickTwo: 'Select two different assessments.',
        historical: 'Originally used definition', created: 'Assessed at',
        assessmentId: 'Assessment ID', catalogue: 'Catalogue version', value: 'Value tag',
        unavailable: 'Unavailable', unitUnknown: 'Unit unavailable',
        listError: 'Simulation runs could not be loaded.',
        detailError: 'The selected run could not be loaded.',
        catalogueError: 'The catalogue could not be loaded. Units and catalogue names may be unavailable.',
        versionError: 'The matching catalogue version is unavailable. Units are not taken from a different version.',
        invalid: 'This saved assessment is incomplete or invalid. Its score cannot be displayed reliably.',
        sameRunDifferentRole: 'Same run, different stakeholder roles',
        sameRunDifferentDefinition: 'Same run, different definitions',
        differentRunsSameDefinition: 'Different runs, same definition',
        sameRunSameDefinition: 'Same run, same definition',
        differentRunsDifferentDefinition: 'Different runs and definitions',
        contextual: 'The scoring rules or perspectives differ. Treat scores as context, not evidence that a run is better or worse.',
        comparable: 'Both definitions match. The difference is B minus A in score points; it is not a city-wide score.',
        incomplete: 'At least one run did not complete. Consider its termination status and measurement period.',
        interests: 'Inspect which criteria and scores differ by perspective. A high score for one role can coincide with a low score for another.',
        delta: 'Difference B − A (points)', criterionDelta: 'Criterion difference B − A',
        changes: 'Definition differences', onlyA: 'A only', onlyB: 'B only',
        formulaChange: 'Formula', weightChange: 'Weight', relativeChange: 'Relative weight',
        valueChange: 'Value tag', whyChange: 'Justification', metadataChange: 'Role, version or definition metadata differs.',
        unchanged: 'Same', noDelta: 'Not directly comparable', role: 'Stakeholder role',
        details: 'Criterion scores and justifications', retry: 'Retry',
    },
};

export function stakeholderResultLabels(language) {
    return labels[language] ?? labels.en;
}

export function formatResultNumber(value, language, digits = 2) {
    if (!Number.isFinite(value)) return stakeholderResultLabels(language).unavailable;
    return new Intl.NumberFormat(language === 'nl' ? 'nl-NL' : 'en-GB', {
        maximumFractionDigits: digits,
    }).format(value);
}

export function formatResultDate(value, language) {
    if (typeof value !== 'string' || !Number.isFinite(Date.parse(value))) {
        return stakeholderResultLabels(language).unavailable;
    }
    return new Date(value).toLocaleString(language === 'nl' ? 'nl-NL' : 'en-GB');
}
