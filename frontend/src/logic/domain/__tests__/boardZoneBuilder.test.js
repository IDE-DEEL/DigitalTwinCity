import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "vitest";
import { buildBoardTiles } from "../boardZoneBuilder.js";

const original = JSON.parse(readFileSync(
    new URL("../../../../public/data/test-map4.json", import.meta.url), "utf8",
));

const sharedFixture = JSON.parse(readFileSync(
    new URL("../../../../../backend/tests/fixtures/me10_board_layout.json", import.meta.url), "utf8",
));

describe("board zone layout", () => {
    it("matches the shared backend contract for the standard board", () => {
        assert.deepEqual(buildBoardTiles(original), sharedFixture.original);
    });

    it("matches the shared backend contract after swapping and rotating physical pieces", () => {
        const rearranged = original.map(tile => {
            if (tile.variant === "4.3-straight") return { ...tile, x: 2, y: 2, rotation: 90 };
            if (tile.variant === "2.2-straight") return { ...tile, x: 4, y: 3 };
            return tile;
        });
        assert.deepEqual(buildBoardTiles(rearranged), sharedFixture.rearranged);
    });

    it("serializes the actual board and all physical houses", () => {
        const tiles = buildBoardTiles(original);
        assert.equal(tiles.length, original.length);
        const houses = tiles.flatMap(tile => tile.houseIds);
        assert.equal(houses.length, 31);
        assert.equal(new Set(houses).size, houses.length);
        assert.ok(tiles.some(tile => tile.variant === "4.3-straight"));
        assert.ok(tiles.some(tile => tile.variant === "4.4-curve"));
    });

    it("uses physical identities, not the original grid coordinates", () => {
        const school = original.find(tile => tile.variant === "4.3-straight");
        const house = original.find(tile => tile.variant.startsWith("2.2-"));
        const before = buildBoardTiles([school, house]);
        const after = buildBoardTiles([
            { ...school, x: 0, y: 1, rotation: school.rotation + 90 },
            { ...house, x: 5, y: 6 },
        ]);
        assert.equal(after[0].variant, before[0].variant);
        assert.equal(after[0].x, 0);
        assert.equal(after[0].y, 1);
        assert.notDeepEqual(after[0].connections, before[0].connections);
        assert.ok(before[1].houseIds.length > 0);
        assert.deepEqual(after[1].houseIds, before[1].houseIds);
        assert.equal(after[1].x, 5);
        assert.equal(after[1].y, 6);
    });

    it("makes a snapshot independent of the source map", () => {
        const source = [{ ...original[0] }];
        const snapshot = buildBoardTiles(source);
        source[0].x = 100;
        assert.notEqual(snapshot[0].x, source[0].x);
    });

    it("leaves an unloaded board unknown", () => {
        assert.equal(buildBoardTiles([]), null);
        assert.equal(buildBoardTiles([{ type: "empty" }]), null);
    });

    it("rejects malformed or duplicate tiles instead of inventing zones", () => {
        const first = original[0];
        assert.throws(() => buildBoardTiles([first, { ...first, x: 20 }]));
        assert.throws(() => buildBoardTiles([first, { ...original[1], x: first.x, y: first.y }]));
        assert.throws(() => buildBoardTiles([{ ...first, variant: "" }]));
        assert.throws(() => buildBoardTiles([{ ...first, rotation: NaN }]));
        assert.throws(() => buildBoardTiles([{ ...first, type: "unknown" }]));
    });
});
