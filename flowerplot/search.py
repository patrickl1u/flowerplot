"""Public search API with input validation, backend dispatch, and budget handling."""

from math import isfinite

from .model import Board, Flower, Layout, Position
from .result import Algorithm, SearchResult, Status
from .solvers.context import BudgetExpired, SearchContext
from .solvers.exhaustive import MAX_CELLS


def search(
    board: Board,
    algorithm: Algorithm | str = Algorithm.MULTISTART,
    *,
    time_limit: float = 10.0,
    seed: Position | None = None,
    start_type: Flower = "A",
    initial_layout: Layout | None = None,
    cp_sat_workers: int = 1,
    log_search_progress: bool = False,
) -> SearchResult:
    try:
        algorithm = Algorithm(algorithm)
    except ValueError as error:
        raise ValueError(f"Unknown algorithm: {algorithm}") from error
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("time_limit must be finite and positive")
    if type(cp_sat_workers) is not int or cp_sat_workers < 1:
        raise ValueError("cp_sat_workers must be a positive integer")
    if algorithm != Algorithm.CP_SAT and (cp_sat_workers != 1 or log_search_progress):
        raise ValueError("cp_sat_workers and log_search_progress apply only to CP-SAT")
    if start_type not in ("A", "B"):
        raise ValueError("start_type must be A or B")
    if seed is not None:
        if algorithm != Algorithm.GREEDY:
            raise ValueError("A seed applies only to the single-start greedy algorithm")
        if seed not in board.indices:
            raise ValueError("Seed must be a usable cell")
    if start_type != "A" and algorithm in (Algorithm.CP_SAT, Algorithm.EXHAUSTIVE):
        raise ValueError("start_type applies only to greedy algorithms")
    if initial_layout is not None:
        if algorithm != Algorithm.CP_SAT:
            raise ValueError("initial_layout applies only to CP-SAT")
        if initial_layout.board != board:
            raise ValueError("initial_layout must use the search board")
    if algorithm == Algorithm.EXHAUSTIVE and len(board.cells) > MAX_CELLS:
        raise ValueError(f"Exhaustive search is limited to {MAX_CELLS} usable cells (3**N layouts)")
    context = SearchContext(
        board, time_limit, seed, start_type, cp_sat_workers, log_search_progress
    )
    if initial_layout is not None:
        context.best = initial_layout
        context.seed_score = initial_layout.score
    try:
        if algorithm == Algorithm.CP_SAT:
            from .solvers.cp_sat import solve

            return solve(context)
        if algorithm == Algorithm.EXHAUSTIVE:
            from .solvers.exhaustive import solve

            return solve(context)
        from .solvers.greedy import solve

        return solve(context, algorithm)
    except BudgetExpired:
        status = Status.TIME_LIMIT
        if algorithm == Algorithm.CP_SAT:
            context.backend_status = Status.UNKNOWN
            status = Status.FEASIBLE if context.seed_score is not None else Status.UNKNOWN
        return context.finish(status)
