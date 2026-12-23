"""Immutable, tile-based spatial zones for one simulation run."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import floor, isfinite
from types import MappingProxyType


SCHOOL_TILE_VARIANTS = frozenset({"4.3-straight", "4.4-curve"})
JUNCTION_TYPES = frozenset({"t_split", "cross_split", "roundabout", "t_split_in", "t_split_out"})
ROAD_TILE_TYPES = JUNCTION_TYPES | frozenset({
    "straight", "curve", "depot_down", "depot_middle", "depot_corner", "depot_right",
})
# The layout uses SVG coordinates: north decreases y.
DIRECTIONS = MappingProxyType({
    "N": (0, -1, "S"),
    "E": (1, 0, "W"),
    "S": (0, 1, "N"),
    "W": (-1, 0, "E"),
})


@dataclass(frozen=True)
class BoardTile:
    """One physical piece at its current SVG grid position."""

    variant: str
    type: str
    x: int
    y: int
    rotation: int
    connections: tuple[str, ...]
    house_ids: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.variant, str) or not self.variant.strip():
            raise ValueError("Board tile identity must be a non-empty string.")
        if not isinstance(self.type, str) or self.type not in ROAD_TILE_TYPES:
            raise ValueError("Unknown board road tile type.")
        if any(type(value) is not int or value < 0 for value in (self.x, self.y)):
            raise ValueError("Board tile coordinates must be non-negative integers.")
        if type(self.rotation) is not int or self.rotation not in (0, 90, 180, 270):
            raise ValueError("Invalid board tile rotation.")
        if (
            not isinstance(self.connections, (list, tuple))
            or not self.connections
            or any(not isinstance(item, str) or item not in DIRECTIONS for item in self.connections)
            or len(set(self.connections)) != len(self.connections)
        ):
            raise ValueError("Board tile connections must contain unique cardinal directions.")
        if (
            not isinstance(self.house_ids, (list, tuple))
            or any(not isinstance(item, str) or not item.strip() for item in self.house_ids)
            or len(set(self.house_ids)) != len(self.house_ids)
        ):
            raise ValueError("Board tile house IDs must be unique non-empty strings.")
        object.__setattr__(self, "connections", tuple(self.connections))
        object.__setattr__(self, "house_ids", tuple(self.house_ids))

    @classmethod
    def from_payload(cls, payload: Mapping) -> "BoardTile":
        keys = {"variant", "type", "x", "y", "rotation", "connections", "houseIds"}
        if not isinstance(payload, Mapping) or set(payload) != keys:
            raise ValueError("Invalid board tile fields.")
        return cls(
            variant=payload["variant"],
            type=payload["type"],
            x=payload["x"],
            y=payload["y"],
            rotation=payload["rotation"],
            connections=payload["connections"],
            house_ids=payload["houseIds"],
        )


@dataclass(frozen=True)
class BoardZones:
    """Classify road tiles using physical identity and their actual layout.

    The school area includes the two school pieces and their directly
    connected road neighbours. Residential exposure uses house-bearing
    road tiles as a pilot-level approximation.
    """

    map_rows: int
    tiles: tuple[BoardTile, ...]
    school_tiles: frozenset[str] = field(init=False)
    school_zone_tiles: frozenset[str] = field(init=False)
    residential_tiles: frozenset[str] = field(init=False)
    junction_tiles: frozenset[str] = field(init=False)
    _by_position: Mapping[tuple[int, int], BoardTile] = field(
        init=False, repr=False, compare=False,
    )

    def __post_init__(self):
        if type(self.map_rows) is not int or self.map_rows <= 0:
            raise ValueError("The map size must be a positive integer.")
        if not isinstance(self.tiles, (tuple, list)) or not self.tiles:
            raise ValueError("The board layout must contain at least one road tile.")

        tiles = tuple(self.tiles)
        positions = {}
        variants = set()
        houses = set()
        school = set()
        residential = set()
        junctions = set()

        for tile in tiles:
            if not isinstance(tile, BoardTile):
                raise ValueError("Invalid board tile.")
            position = (tile.x, tile.y)
            if tile.x >= self.map_rows or tile.y >= self.map_rows:
                raise ValueError("Board tile lies outside the map.")
            if position in positions or tile.variant in variants:
                raise ValueError("Duplicate board position or physical tile identity.")
            if houses.intersection(tile.house_ids):
                raise ValueError("A physical house may only occur on one board tile.")

            positions[position] = tile
            variants.add(tile.variant)
            houses.update(tile.house_ids)
            if tile.variant in SCHOOL_TILE_VARIANTS:
                school.add(tile.variant)
            if tile.house_ids:
                residential.add(tile.variant)
            if tile.type in JUNCTION_TYPES:
                junctions.add(tile.variant)

        school_zone = set(school)
        for tile in tiles:
            if tile.variant not in school:
                continue
            for direction in tile.connections:
                dx, dy, opposite = DIRECTIONS[direction]
                neighbour = positions.get((tile.x + dx, tile.y + dy))
                if neighbour is not None and opposite in neighbour.connections:
                    school_zone.add(neighbour.variant)

        object.__setattr__(self, "tiles", tiles)
        object.__setattr__(self, "school_tiles", frozenset(school))
        object.__setattr__(self, "school_zone_tiles", frozenset(school_zone))
        object.__setattr__(self, "residential_tiles", frozenset(residential))
        object.__setattr__(self, "junction_tiles", frozenset(junctions))
        object.__setattr__(self, "_by_position", MappingProxyType(positions))

    @classmethod
    def from_payload(cls, payload: list[dict] | None, *, map_rows: int) -> "BoardZones | None":
        """An omitted layout means unavailable spatial measurements."""
        if payload is None:
            return None
        if not isinstance(payload, list):
            raise ValueError("Board tiles must be a list.")
        return cls(map_rows, tuple(BoardTile.from_payload(item) for item in payload))

    def tile_at(self, x: float, y: float) -> BoardTile | None:
        """Find the road tile at an unrounded mathematical simulation position.

        SVG tile bounds are half-open: [x, x+1) and [y, y+1). The simulation
        y-axis points upward, so it must be inverted exactly once.
        """
        for coordinate in (x, y):
            if isinstance(coordinate, bool) or not isinstance(coordinate, (int, float)):
                return None
            try:
                if not isfinite(coordinate):
                    return None
            except OverflowError:
                return None
        svg_y = self.map_rows - y
        if not 0 <= x < self.map_rows or not 0 <= svg_y < self.map_rows:
            return None
        return self._by_position.get((floor(x), floor(svg_y)))
