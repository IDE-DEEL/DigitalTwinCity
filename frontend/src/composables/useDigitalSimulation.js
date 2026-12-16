import { onMounted, onBeforeUnmount, watch } from "vue";
import { useToast } from "vue-toastification";
import { useLanguageStore, useSimulationStateStore, useSimulationParameterStore, useSimulationWebSocketStore } from "../stores/index.js";
import { addWaypointsToCarRoute } from "../logic/service/carService";

const CSV_EXPORT_TIMEOUT_IN_MILLIS = 120000;
const ONE_SECOND_IN_MILLIS = 1000;

// ---
// orchestrator composable
// ---
export function useDigitalSimulation(onSimulationEndedCallback) {
    const wsStore = useSimulationWebSocketStore();
    const paramStore = useSimulationParameterStore();
    const stateStore = useSimulationStateStore();
    const languageStore = useLanguageStore();
    const toast = useToast();
    let startTimeout;

    function cancelPendingStart() {
        clearTimeout(startTimeout);
        stateStore.isStarting = false;
    }

    // ---
    // WebSocket lifecycle management
    // ---
    onMounted(() => {
        stateStore.resetSimulationState();

        wsStore.connect(stateStore.updateSimulationState, handleSimulationEnded, cancelPendingStart);

        // watch for changes in simulation speed to update the backend simulation
        watch(
            () => paramStore.simulationSpeed,
            (newSpeed) => {
                if (stateStore.isSimulating && wsStore.isConnected) {
                    wsStore.send({
                        command: "set_speed",
                        parameters: { simulationSpeed: newSpeed },
                    });
                }
            }
        );
    });

    onBeforeUnmount(() => {
        if (stateStore.isSimulating) {
            wsStore.send({ command: "stop" });
        }

        cancelPendingStart();
        wsStore.disconnect();
    });

    // ---
    // simulation control
    // ---
    function startSimulation(demoMode = false) {
        if (!wsStore.isConnected) {
            toast.error(languageStore.getToastMessage("error.WS_CONNECTION_ERROR"));
            return;
        }

        if (stateStore.isStarting || stateStore.isSimulating) return false;
        const isDemo = demoMode === true;
        const demoRoutes = isDemo
            ? paramStore.cars.flatMap(car =>
                paramStore.routeOptions
                    .filter(option => option.value && option.value !== "inactive")
                    .map(option => {
                        const [configuredCar] = addWaypointsToCarRoute([
                            { ...car, routeName: option.value },
                        ]);

                        return {
                            carId: car.id,
                            routeName: option.value,
                            routeWaypoints: configuredCar.routeWaypoints,
                        };
                    })
            )
            : [];

        stateStore.isStarting = true;
        wsStore.registerResponseHandler("simulation_started", (response) => {
            if (!stateStore.isStarting) return;
            cancelPendingStart();
            stateStore.resetSimulationState();
            stateStore.handleSimulationStarted();
            if (response.result) stateStore.updateSimulationState(response.result);
            if (!isDemo) validateHousesReachability();
        });
        const sent = wsStore.send({command: "start", parameters: { ...paramStore.simulationStartPayload, demoMode: isDemo, demoRoutes}});
        if (!sent) {
            cancelPendingStart();
            toast.error("De simulatie kon niet worden gestart. Controleer de verbinding.");
            return false;
        }
        startTimeout = setTimeout(() => {
            if (!stateStore.isStarting) return;
            cancelPendingStart();
            // Close the connection so a late acknowledgement cannot start an orphaned run.
            wsStore.disconnect();
            toast.error("De simulatie heeft de start niet bevestigd. Maak opnieuw verbinding.");
        }, 30000);
        return true;
    }

    function pauseSimulation() {
        if (!wsStore.isConnected || !stateStore.isSimulating) {
            toast.error("Pauzeren is niet mogelijk zonder actieve simulatieverbinding.");
            return;
        }

        wsStore.registerResponseHandler("simulation_paused", () => {
            stateStore.isPaused = true;
        });

        if (!wsStore.send({ command: "pause" })) {
            toast.error("Het pauzecommando kon niet worden verstuurd.");
        }
    }

    function resumeSimulation() {
        if (!wsStore.isConnected || !stateStore.isPaused) {
            toast.error("Hervatten is niet mogelijk zonder gepauzeerde simulatieverbinding.");
            return;
        }

        wsStore.registerResponseHandler("simulation_resumed", () => {
            stateStore.isPaused = false;
        });

        if (!wsStore.send({ command: "resume" })) {
            toast.error("Het hervatcommando kon niet worden verstuurd.");
        }
    }
    function stopSimulation() {
        wsStore.send({command: "stop"});
        stateStore.handleSimulationEnded();
    }

    function reconnectWebSocket() {
        cancelPendingStart();
        wsStore.disconnect();
        wsStore.connect(stateStore.updateSimulationState, handleSimulationEnded, cancelPendingStart);
    }

    function handleSimulationEnded() {
        stateStore.handleSimulationEnded();
        if (onSimulationEndedCallback) {
            onSimulationEndedCallback();
        }
    }

    // ---
    // data retrieval
    // ---
    function exportDataAsCSV() {
        // If the CSV data for the current step is already cached, return it immediately
        if (
            stateStore.cachedCsvData !== null &&
            stateStore.cachedCsvStep === stateStore.currentStep
        ) {
            return Promise.resolve(stateStore.cachedCsvData);
        }

        // An in-flight export must not be cached for a different simulation run.
        const requestedRun = stateStore.csvRunVersion;
        const requestedStep = stateStore.currentStep;

        // If not cached, request the CSV data from the backend and cache it for future requests
        return new Promise((resolve, reject) => {

            const timeoutId = setTimeout(() => {
                console.error(`CSV export request timeout after ${CSV_EXPORT_TIMEOUT_IN_MILLIS / ONE_SECOND_IN_MILLIS} seconds`);
                reject(new Error("Request timeout: No response from server"));
            }, CSV_EXPORT_TIMEOUT_IN_MILLIS);

            wsStore.registerResponseHandler("export_data", (response) => {
                clearTimeout(timeoutId);

                if (response.status === "success") {
                    if (stateStore.csvRunVersion !== requestedRun) {
                        reject(new Error("Simulation changed during CSV export. Export again."));
                        return;
                    }
                    if (stateStore.currentStep === requestedStep) {
                        stateStore.cachedCsvData = response.data;
                        stateStore.cachedCsvStep = requestedStep;
                    }
                    resolve(response.data);
                } else {
                    console.warn("CSV export error:", response.message);
                    reject(new Error(response.message));
                }
            });

            wsStore.send({ command: "export_data" });
        });
    }

    // ---
    // validation
    // ---
    /**
     * Validates if all houses in the scenario are reachable by at least one selected car route.
     * Shows an info toast if unreachable houses are found.
     * @returns {boolean} true if all houses are reachable, false if some are unreachable
     */
    function validateHousesReachability() {
        const payload = paramStore.simulationStartPayload;
        
        if (!payload || !payload.cars || !payload.scenario?.houses) {
            return true;
        }

        // Get all selected car routes
        const selectedRoutes = new Set(
            payload.cars.map(car => car.routeName).filter(Boolean)
        );

        // Check if any house has no overlap with selected routes
        const unreachableHouses = payload.scenario.houses.filter(house => {
            // A house is unreachable if none of its routeNames match any selected car route
            return !house.routeNames?.some(routeName => selectedRoutes.has(routeName));
        });

        if (unreachableHouses.length > 0) {
            toast.info(languageStore.getToastMessage("info.UNREACHABLE_HOUSES"));
            return false;
        }

        return true;
    }

    // ---
    // exporting composable
    // ---
    return {
        startSimulation,
        stopSimulation,
        pauseSimulation,
        resumeSimulation,
        reconnectWebSocket,
        validateHousesReachability,
        exportDataAsCSV,
    };
}
