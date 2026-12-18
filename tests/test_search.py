import pytest

from flowerplot import Algorithm, Board, Status, search
from flowerplot.cases import CASES

from .reference import assert_feasible


@pytest.mark.parametrize("algorithm", Algorithm)
@pytest.mark.parametrize("name", CASES)
def test_algorithm_matrix(name, algorithm, record_result, request):
    board = CASES[name]
    if algorithm == Algorithm.EXHAUSTIVE and len(board.cells) > 9:
        pytest.skip(
            f"Exhaustive search requires 3**{len(board.cells)} layouts; unsupported above 9 cells"
        )
    extended = request.config.getoption("--extended")
    override = request.config.getoption("--search-budget")
    if override is not None:
        budget = override
    elif algorithm == Algorithm.EXHAUSTIVE:
        budget = 15.0
    elif algorithm == Algorithm.CP_SAT:
        budget = 120.0 if extended else 30.0
    else:
        budget = 60.0 if extended else 10.0
    result = search(board, algorithm, time_limit=budget)
    record_result(name, algorithm, result, budget)
    assert_feasible(result, board)
    assert result.elapsed < budget + 3
    assert result.score > 0
    if algorithm == Algorithm.EXHAUSTIVE:
        assert result.status == Status.OPTIMAL
    elif algorithm == Algorithm.CP_SAT:
        assert result.status in (Status.OPTIMAL, Status.FEASIBLE)
        assert result.seed_score is not None
        assert result.score >= result.seed_score
    elif algorithm == Algorithm.GREEDY or len(board.cells) <= 16:
        assert result.status == Status.HEURISTIC
    else:
        assert result.status in (Status.HEURISTIC, Status.TIME_LIMIT)


@pytest.mark.parametrize("board", [Board((2, 3)), CASES["3x3-full"], CASES["3x3-partial"]])
def test_exact_solvers_agree(board):
    exhaustive = search(board, Algorithm.EXHAUSTIVE, time_limit=15)
    cp_sat = search(board, Algorithm.CP_SAT, time_limit=5)
    assert exhaustive.status == cp_sat.status == Status.OPTIMAL
    assert cp_sat.score == pytest.approx(exhaustive.score)
    assert cp_sat.best_bound == pytest.approx(cp_sat.score)
    for algorithm in (Algorithm.GREEDY, Algorithm.MULTISTART, Algorithm.LOOKAHEAD):
        heuristic = search(board, algorithm, time_limit=5)
        assert_feasible(heuristic, board)
        assert heuristic.score <= exhaustive.score


@pytest.mark.parametrize("algorithm", Algorithm)
@pytest.mark.parametrize(
    "board",
    [Board((1, 1)), Board((1, 2)), Board.from_pattern("X"), Board.from_pattern("XXX\nX.X\nXXX")],
)
def test_degenerate_boards(board, algorithm):
    result = search(board, algorithm)
    assert_feasible(result, board)
    assert result.score == 0
    assert result.status in (Status.OPTIMAL, Status.HEURISTIC)


@pytest.mark.parametrize(
    "algorithm", [Algorithm.EXHAUSTIVE, Algorithm.GREEDY, Algorithm.MULTISTART, Algorithm.LOOKAHEAD]
)
def test_deadline_returns_feasible_layout(algorithm):
    board = Board((3, 3))
    result = search(board, algorithm, time_limit=1e-9)
    assert result.status == Status.TIME_LIMIT
    assert_feasible(result, board)


def test_cp_sat_no_incumbent_is_explicit():
    board = Board((3, 3))
    result = search(board, Algorithm.CP_SAT, time_limit=1e-9)
    assert result.status == Status.UNKNOWN
    assert result.best_bound is None
    assert_feasible(result, board)


@pytest.mark.parametrize("budget", [float("inf"), float("nan"), -1, 0])
def test_invalid_time_limits(budget):
    with pytest.raises(ValueError, match="finite and positive"):
        search(Board((3, 3)), time_limit=budget)


def test_invalid_search_options():
    board = Board.from_pattern("X..\n...\n...")
    for kwargs, message in [
        ({"algorithm": "typo"}, "Unknown algorithm"),
        ({"algorithm": Algorithm.EXHAUSTIVE, "start_type": "B"}, "start_type"),
        ({"seed": (1, 1)}, "only to"),
        ({"algorithm": Algorithm.GREEDY, "seed": (0, 0)}, "Seed"),
        ({"start_type": "C"}, "start_type"),
    ]:
        with pytest.raises(ValueError, match=message):
            search(board, **kwargs)
    with pytest.raises(ValueError, match="9 usable"):
        search(Board((4, 4)), Algorithm.EXHAUSTIVE)


def test_seed_type_b():
    board = Board((3, 3))
    result = search(board, Algorithm.GREEDY, seed=(2, 2), start_type="B")
    assert (2, 2) in result.layout.flowers_b
    assert_feasible(result, board)


@pytest.mark.parametrize("algorithm", [Algorithm.GREEDY, Algorithm.MULTISTART, Algorithm.LOOKAHEAD])
def test_greedy_ties_are_deterministic(algorithm):
    board = Board((3, 3))
    assert search(board, algorithm).layout == search(board, algorithm).layout
