"""CP-SAT with the same exact score table used by the Python solvers."""

from ortools.sat.python import cp_model

from ..model import SCORE_SCALE, SCORE_TABLE, Layout
from ..result import Algorithm, Status
from .context import BudgetExpired, SearchContext
from .greedy import solve as solve_greedy


def _seed(context: SearchContext):
    context.check_budget()
    warm = SearchContext(context.board, min(0.25, context.remaining * 0.15), None, "A")
    warm.best = context.best
    try:
        solve_greedy(warm, Algorithm.MULTISTART)
    except BudgetExpired:
        pass
    context.consider(warm.best)
    context.seed_score = context.best.score


def solve(context: SearchContext):
    context.check_budget()
    _seed(context)
    board = context.board
    seed = context.best
    if len(seed.flowers_a) < len(seed.flowers_b):
        seed = Layout(board, seed.flowers_b, seed.flowers_a)
    model = cp_model.CpModel()
    indicators = [
        [model.new_bool_var(f"cell_{i}_{state}") for state in range(3)]
        for i in range(len(board.cells))
    ]
    for states in indicators:
        model.add_exactly_one(states)
    # Swapping A/B leaves the score unchanged; keep one color-count ordering.
    model.add(sum(states[1] for states in indicators) >= sum(states[2] for states in indicators))
    for i, position in enumerate(board.cells):
        state = 1 if position in seed.flowers_a else 2 if position in seed.flowers_b else 0
        for value, indicator in enumerate(indicators[i]):
            model.add_hint(indicator, int(value == state))
    scores = []
    for i, neighbors in enumerate(board.neighbors):
        context.check_budget()
        a = model.new_int_var(0, len(neighbors), f"a_{i}")
        b = model.new_int_var(0, len(neighbors), f"b_{i}")
        model.add(a == sum(indicators[q][1] for q in neighbors))
        model.add(b == sum(indicators[q][2] for q in neighbors))
        table = [(a, b, value) for (a, b), value in SCORE_TABLE.items() if a + b <= len(neighbors)]
        maximum = max(value for _, _, value in table)
        raw = model.new_int_var(0, maximum, f"raw_{i}")
        score = model.new_int_var(0, maximum, f"score_{i}")
        # An unconditional table propagates counts even when a tile is occupied.
        model.add_allowed_assignments([a, b, raw], table)
        model.add(score == 0).only_enforce_if(indicators[i][0].Not())
        model.add(score == raw).only_enforce_if(indicators[i][0])
        count_a, count_b = seed.evaluation.counts_a[i], seed.evaluation.counts_b[i]
        for variable, value in (
            (a, count_a),
            (b, count_b),
            (raw, SCORE_TABLE[count_a, count_b]),
            (score, seed.evaluation.probabilities[i]),
        ):
            model.add_hint(variable, value)
        scores.append(score)
    model.add(sum(scores) >= seed.score_units)
    model.maximize(sum(scores))
    solver = cp_model.CpSolver()
    context.check_budget()
    solver.parameters.max_time_in_seconds = context.remaining
    solver.parameters.num_search_workers = context.cp_sat_workers
    solver.parameters.log_search_progress = context.log_search_progress
    solver.parameters.random_seed = 0
    status = solver.solve(model)
    context.backend_status = (
        Status(solver.status_name(status))
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE, cp_model.UNKNOWN)
        else None
    )
    if status == cp_model.MODEL_INVALID:
        raise RuntimeError(solver.solution_info())
    if status == cp_model.INFEASIBLE:
        raise RuntimeError("Placement model unexpectedly infeasible")
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        layout = Layout(
            board,
            frozenset(p for i, p in enumerate(board.cells) if solver.value(indicators[i][1])),
            frozenset(p for i, p in enumerate(board.cells) if solver.value(indicators[i][2])),
        )
        context.consider(layout)
        return context.finish(
            Status(solver.status_name(status)), solver.best_objective_bound / SCORE_SCALE
        )
    return context.finish(Status.FEASIBLE)
