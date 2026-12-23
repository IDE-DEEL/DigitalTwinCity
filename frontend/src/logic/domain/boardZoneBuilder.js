import { HOUSE_INSTANCES } from "./houseInstances.js";
import { TILE_LANES } from "./laneCoords.js";
import { CARDINALS, normalizeDegree, rotateCardinalDirection } from "../utils/rotation.js";

// The variant prefix identifies the original physical tile, not its current
// position on the map. All houses count, even outside the delivery scenario.
const housesByTileOrigin = new Map();
for (const house of HOUSE_INSTANCES) {
    const origin = `${house.tileX}.${house.tileY}`;
    const ids = housesByTileOrigin.get(origin) ?? [];
    housesByTileOrigin.set(origin, [...ids, house.id]);
}

/**
 * Serialize the current physical board layout for backend zone construction.
 * Coordinates and connection directions use the same SVG convention as routes.
 * An unloaded map is unknown, not an empty measured city.
 */
export function buildBoardTiles(mapData) {
    if (!Array.isArray(mapData)) throw new Error("Invalid board layout.");
    if (!mapData.length) return null;

    const tiles = [];
    const variants = new Set();
    const positions = new Set();
    const houseIds = new Set();

    for (const tile of mapData) {
        if (tile?.type === "empty") continue;
        const { variant, type, x, y } = tile ?? {};
        const origin = typeof variant === "string" ? variant.match(/^(\d+\.\d+)-/)?.[1] : null;
        const lanes = TILE_LANES[type]?.lanes;
        if (!origin || !lanes || !Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0) {
            throw new Error("Board tile is missing valid identity, type or position.");
        }

        const position = `${x},${y}`;
        if (variants.has(variant) || positions.has(position)) {
            throw new Error("Duplicate board tile identity or position.");
        }
        variants.add(variant);
        positions.add(position);

        const angle = tile.rotation ?? 0;
        if (typeof angle !== "number" || !Number.isFinite(angle)) {
            throw new Error("Invalid board tile rotation.");
        }
        const rotation = normalizeDegree(angle);
        const directions = new Set(lanes.flatMap(lane => [
            rotateCardinalDirection(lane.from, rotation),
            rotateCardinalDirection(lane.to, rotation),
        ]));
        const connections = CARDINALS.filter(direction => directions.has(direction));
        if (!connections.length) throw new Error("Board tile has no known road connections.");

        const ids = [...(housesByTileOrigin.get(origin) ?? [])];
        for (const id of ids) {
            if (houseIds.has(id)) throw new Error("Duplicate physical house identity.");
            houseIds.add(id);
        }

        tiles.push({ variant, type, x, y, rotation, connections, houseIds: ids });
    }

    return tiles.length ? tiles : null;
}
