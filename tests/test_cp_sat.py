import pytest
from ortools.sat.python import cp_model

from flowerplot import Algorithm, Board, Layout, Status, search
from flowerplot.cases import CASES

from .reference import assert_feasible


@pytest.mark.parametrize(
    "name,floor",
    [("8x8-partial", 7.0), ("7x13-partial", 8.0), ("10x10-full", 18.0), ("10x14-partial", 18.0)],
)
def test_short_budget_retains_a_useful_seed(name, floor):
    board = CASES[name]
    result = search(board, Algorithm.CP_SAT, time_limit=2)
    assert_feasible(result, board)
    assert result.seed_score is not None
    assert result.score >= result.seed_score >= floor
    assert result.status in (Status.OPTIMAL, Status.FEASIBLE)
    assert result.backend_status in (Status.OPTIMAL, Status.FEASIBLE, Status.UNKNOWN)
    assert result.elapsed < 2.5


def test_given_incumbent_is_not_discarded_when_budget_expires():
    board = Board((3, 3))
    initial = Layout(board, [(0, 0)], [(0, 2)])
    result = search(board, Algorithm.CP_SAT, initial_layout=initial, time_limit=1e-9)
    assert result.layout == initial
    assert result.score == result.seed_score == initial.score
    assert result.status == Status.FEASIBLE
    assert result.backend_status == Status.UNKNOWN
    assert result.best_bound is None


def test_supplied_color_order_is_valid_after_symmetry_breaking():
    board = Board((3, 3))
    initial = Layout(board, [(1, 1)], [(0, 0), (2, 2)])
    result = search(board, Algorithm.CP_SAT, initial_layout=initial, time_limit=2)
    assert_feasible(result, board)
    assert result.status == Status.OPTIMAL
    assert result.score >= initial.score


def test_seed_is_still_reported_when_backend_finds_no_incumbent(monkeypatch):
    monkeypatch.setattr(cp_model.CpSolver, "solve", lambda self, model: cp_model.UNKNOWN)
    result = search(Board((3, 3)), Algorithm.CP_SAT, time_limit=2)
    assert result.status == Status.FEASIBLE
    assert result.backend_status == Status.UNKNOWN
    assert result.score == result.seed_score == 1.6
    assert result.best_bound is None


def test_initial_layout_options_are_validated():
    board = Board((3, 3))
    with pytest.raises(ValueError, match="only to CP-SAT"):
        search(board, Algorithm.GREEDY, initial_layout=Layout(board))
    with pytest.raises(ValueError, match="search board"):
        search(board, Algorithm.CP_SAT, initial_layout=Layout(Board((2, 3))))


def test_solver_receives_requested_workers_and_progress_logging(monkeypatch):
    original_solve = cp_model.CpSolver.solve
    parameters = []

    def capture(self, model):
        parameters.append((self.parameters.num_search_workers, self.parameters.log_search_progress))
        return original_solve(self, model)

    monkeypatch.setattr(cp_model.CpSolver, "solve", capture)
    result = search(Board((3, 3)), Algorithm.CP_SAT, cp_sat_workers=2, log_search_progress=True)
    assert parameters == [(2, True)]
    assert result.status == Status.OPTIMAL
    assert result.score == pytest.approx(1.6)
    assert result.best_bound == pytest.approx(result.score)


@pytest.mark.parametrize("workers", [0, -1, 1.5, True])
def test_invalid_worker_count(workers):
    with pytest.raises(ValueError, match="positive integer"):
        search(Board((3, 3)), Algorithm.CP_SAT, cp_sat_workers=workers)


@pytest.mark.parametrize("options", [{"cp_sat_workers": 2}, {"log_search_progress": True}])
def test_cp_sat_options_rejected_by_other_algorithms(options):
    with pytest.raises(ValueError, match="only to CP-SAT"):
        search(Board((3, 3)), Algorithm.GREEDY, **options)
