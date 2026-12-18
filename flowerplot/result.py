"""Solver identities and results independent of any backend."""

from dataclasses import dataclass
from enum import StrEnum

from .model import Layout


class Algorithm(StrEnum):
    EXHAUSTIVE = "exhaustive"
    GREEDY = "greedy"
    MULTISTART = "multistart"
    LOOKAHEAD = "lookahead"
    CP_SAT = "cp-sat"


class Status(StrEnum):
    OPTIMAL = "OPTIMAL"
    HEURISTIC = "HEURISTIC"
    TIME_LIMIT = "TIME_LIMIT"
    FEASIBLE = "FEASIBLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SearchResult:
    layout: Layout
    status: Status
    elapsed: float
    best_bound: float | None = None
    seed_score: float | None = None
    backend_status: Status | None = None

    @property
    def score(self) -> float:
        return self.layout.score
