"""Immutable board geometry and exact breeding probabilities."""

from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property
from math import lcm
from types import MappingProxyType
from typing import Literal

Position = tuple[int, int]
Flower = Literal["A", "B"]


def probability(a: int, b: int) -> Fraction:
    if type(a) is not int or type(b) is not int or a < 0 or b < 0:
        raise ValueError("Neighbor counts must be nonnegative integers")
    if a + b > 8:
        raise ValueError("A cell has at most eight neighbors")
    if not a or not b:
        return Fraction(0)
    return Fraction(3 * a * b, 5 * (a + b) * (a + b - 1))


_PROBABILITIES = {(a, b): probability(a, b) for a in range(9) for b in range(9 - a)}
SCORE_SCALE = lcm(*(value.denominator for value in _PROBABILITIES.values()))
SCORE_TABLE = MappingProxyType(
    {key: int(value * SCORE_SCALE) for key, value in _PROBABILITIES.items()}
)


def _positions(values) -> frozenset[Position]:
    try:
        positions = tuple(tuple(p) for p in values)
    except TypeError as error:
        raise ValueError("Positions must be integer (row, column) pairs") from error
    if any(len(p) != 2 or any(type(n) is not int for n in p) for p in positions):
        raise ValueError("Positions must be integer (row, column) pairs")
    if len(set(positions)) != len(positions):
        raise ValueError("Duplicate positions")
    return frozenset(positions)


@dataclass(frozen=True)
class Board:
    size: tuple[int, int]
    blocked: frozenset[Position] = frozenset()

    def __post_init__(self):
        try:
            size = tuple(self.size)
        except TypeError as error:
            raise ValueError("Board size must contain two positive integers") from error
        if len(size) != 2 or any(type(n) is not int or n <= 0 for n in size):
            raise ValueError("Board size must contain two positive integers")
        object.__setattr__(self, "size", size)
        blocked = _positions(self.blocked)
        for row, col in blocked:
            if not (0 <= row < size[0] and 0 <= col < size[1]):
                raise ValueError(f"Blocked position outside board: {(row, col)}")
        object.__setattr__(self, "blocked", blocked)

    @classmethod
    def from_pattern(cls, pattern: str) -> "Board":
        rows = tuple(line.strip() for line in pattern.strip().splitlines())
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("Board pattern must be a nonempty rectangle")
        if any(symbol not in ".X" for row in rows for symbol in row):
            raise ValueError("Board patterns use '.' for usable cells and 'X' for blocked cells")
        return cls(
            (len(rows), len(rows[0])),
            frozenset(
                (r, c)
                for r, row in enumerate(rows)
                for c, symbol in enumerate(row)
                if symbol == "X"
            ),
        )

    @cached_property
    def cells(self) -> tuple[Position, ...]:
        return tuple(
            (r, c)
            for r in range(self.size[0])
            for c in range(self.size[1])
            if (r, c) not in self.blocked
        )

    @cached_property
    def indices(self):
        return MappingProxyType({position: i for i, position in enumerate(self.cells)})

    @cached_property
    def neighbors(self) -> tuple[tuple[int, ...], ...]:
        return tuple(
            tuple(
                self.indices[(r, c)]
                for r in range(max(0, row - 1), min(self.size[0], row + 2))
                for c in range(max(0, col - 1), min(self.size[1], col + 2))
                if (r, c) != (row, col) and (r, c) in self.indices
            )
            for row, col in self.cells
        )


@dataclass(frozen=True)
class Evaluation:
    counts_a: tuple[int, ...]
    counts_b: tuple[int, ...]
    probabilities: tuple[int, ...]

    @cached_property
    def total(self) -> int:
        return sum(self.probabilities)


@dataclass(frozen=True)
class Layout:
    board: Board
    flowers_a: frozenset[Position] = frozenset()
    flowers_b: frozenset[Position] = frozenset()

    def __post_init__(self):
        a, b = _positions(self.flowers_a), _positions(self.flowers_b)
        if a & b:
            raise ValueError("Flower types cannot overlap")
        if any(p not in self.board.indices for p in a | b):
            raise ValueError("Flowers must occupy usable board cells")
        object.__setattr__(self, "flowers_a", a)
        object.__setattr__(self, "flowers_b", b)

    @cached_property
    def empty(self) -> tuple[Position, ...]:
        occupied = self.flowers_a | self.flowers_b
        return tuple(p for p in self.board.cells if p not in occupied)

    @cached_property
    def evaluation(self) -> Evaluation:
        a, b = [0] * len(self.board.cells), [0] * len(self.board.cells)
        for flowers, counts in ((self.flowers_a, a), (self.flowers_b, b)):
            for p in flowers:
                for neighbor in self.board.neighbors[self.board.indices[p]]:
                    counts[neighbor] += 1
        occupied = self.flowers_a | self.flowers_b
        units = tuple(
            SCORE_TABLE[a[i], b[i]] if p not in occupied else 0
            for i, p in enumerate(self.board.cells)
        )
        return Evaluation(tuple(a), tuple(b), units)

    @property
    def score_units(self) -> int:
        return self.evaluation.total

    @property
    def score(self) -> float:
        return self.score_units / SCORE_SCALE

    @property
    def normalized_score(self) -> float:
        return self.score / len(self.board.cells) if self.board.cells else 0.0

    def plant(self, position: Position, flower: Flower) -> "Layout":
        if flower not in ("A", "B"):
            raise ValueError("Flower type must be A or B")
        if position not in self.empty:
            raise ValueError("Planting position must be empty and usable")
        next_layout = Layout(
            self.board,
            self.flowers_a | {position} if flower == "A" else self.flowers_a,
            self.flowers_b | {position} if flower == "B" else self.flowers_b,
        )
        a, b = list(self.evaluation.counts_a), list(self.evaluation.counts_b)
        units = list(self.evaluation.probabilities)
        index = self.board.indices[position]
        counts = a if flower == "A" else b
        occupied = next_layout.flowers_a | next_layout.flowers_b
        units[index] = 0
        # Only the planted cell and its neighbors can change their probability.
        for neighbor in self.board.neighbors[index]:
            counts[neighbor] += 1
            units[neighbor] = (
                SCORE_TABLE[a[neighbor], b[neighbor]]
                if self.board.cells[neighbor] not in occupied
                else 0
            )
        next_layout.__dict__["evaluation"] = Evaluation(tuple(a), tuple(b), tuple(units))
        return next_layout
