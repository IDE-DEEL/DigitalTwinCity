const labels = {
    nl: {
        title: 'Opgeslagen simulaties',
        intro: 'Bekijk de vastgelegde meetgegevens van eerdere runs. Een voortijdig gestopte run bevat alleen de metingen tot het stopmoment.',
        refresh: 'Vernieuwen',
        loading: 'Laden…',
        empty: 'Nog geen opgeslagen simulatieruns. Voer een simulatie uit en beëindig deze.',
        choose: 'Kies een simulatierun',
        select: 'Selecteer een run om de meetgegevens te bekijken.',
        scenario: 'Scenario',
        ended: 'Beëindigd op',
        status: 'Status',
        demo: 'Demo',
        indicators: 'Vastgelegde indicatoren (vloot)',
        unknown: 'Niet beschikbaar',
        id: 'Run-ID',
        close: 'Sluiten',
        statuses: {
            completed: 'Volledig uitgevoerd', stopped: 'Handmatig gestopt',
            deadlocked: 'Voortijdig beëindigd (deadlock)',
            disconnected: 'Verbinding verbroken', replaced: 'Vervangen door nieuwe run',
            failed: 'Voortijdig beëindigd (fout)',
        },
    },
    en: {
        title: 'Saved simulations',
        intro: 'View recorded measurements from previous runs. Interrupted runs contain only measurements captured before stopping.',
        refresh: 'Refresh',
        loading: 'Loading…',
        empty: 'No saved simulations yet. Run and finish a simulation first.',
        choose: 'Choose a simulation run',
        select: 'Select a run to view its measurements.',
        scenario: 'Scenario',
        ended: 'Ended at',
        status: 'Status',
        demo: 'Demo',
        indicators: 'Recorded indicators (fleet)',
        unknown: 'Unavailable',
        id: 'Run ID',
        close: 'Close',
        statuses: {
            completed: 'Completed', stopped: 'Stopped manually',
            deadlocked: 'Interrupted (deadlock)', disconnected: 'Connection lost',
            replaced: 'Replaced by new run', failed: 'Interrupted (error)',
        },
    },
};

export function runHistoryLabels(language) {
    return labels[language] ?? labels.en;
}
