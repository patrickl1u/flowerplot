"""Shared search budget and best-layout tracking."""

from dataclasses import dataclass, field
from time import monotonic

from ..model import Board, Flower, Layout, Position
from ..result import SearchResult, Status


class BudgetExpired(Exception):
    pass


@dataclass
class SearchContext:
    board: Board
    time_limit: float
    seed: Position | None
    start_type: Flower
    cp_sat_workers: int = 1
    log_search_progress: bool = False
    started: float = field(default_factory=monotonic)
    best: Layout = field(init=False)
    seed_score: float | None = field(default=None, init=False)
    backend_status: Status | None = field(default=None, init=False)

    def __post_init__(self):
        self.best = Layout(self.board)

    @property
    def remaining(self) -> float:
        return max(0.0, self.time_limit - (monotonic() - self.started))

    def check_budget(self):
        if self.remaining <= 0:
            raise BudgetExpired

    def consider(self, layout: Layout):
        if layout.score_units > self.best.score_units:
            self.best = layout

    def finish(self, status: Status, bound: float | None = None) -> SearchResult:
        return SearchResult(
            self.best,
            status,
            monotonic() - self.started,
            bound,
            self.seed_score,
            self.backend_status,
        )
