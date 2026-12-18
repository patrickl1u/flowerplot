from dataclasses import FrozenInstanceError
from fractions import Fraction
from itertools import product

import pytest

from flowerplot import Board, Layout, probability
from flowerplot.cases import CASES

from .reference import reference_score


@pytest.mark.parametrize("name", CASES)
def test_named_board_scores(name):
    board = CASES[name]
    a, b = board.cells[::5], board.cells[1::5]
    layout = Layout(board, a, b)
    assert layout.score == pytest.approx(float(reference_score(board, a, b)))
    assert layout.normalized_score == pytest.approx(layout.score / len(board.cells))


def test_every_two_by_three_layout():
    board = Board((2, 3))
    for states in product(range(3), repeat=6):
        a = [p for p, value in zip(board.cells, states) if value == 1]
        b = [p for p, value in zip(board.cells, states) if value == 2]
        assert Layout(board, a, b).score == pytest.approx(float(reference_score(board, a, b)))


@pytest.mark.parametrize("name", CASES)
def test_incremental_scores_match_independent_evaluation(name):
    board = CASES[name]
    layout = Layout(board)
    for i, position in enumerate(board.cells):
        previous_score = layout.score
        candidate = layout.plant(position, "A" if i % 2 else "B")
        assert layout.score == previous_score
        assert (
            candidate.evaluation
            == Layout(board, candidate.flowers_a, candidate.flowers_b).evaluation
        )
        assert candidate.score == pytest.approx(
            float(reference_score(board, candidate.flowers_a, candidate.flowers_b))
        )
        layout = candidate
    assert layout.score == 0


def test_incremental_branches_are_independent():
    parent = Layout(Board((3, 3))).plant((0, 0), "A")
    first = parent.plant((0, 2), "B")
    second = parent.plant((2, 2), "B")
    assert parent.flowers_b == frozenset()
    assert parent.score == 0
    assert first.flowers_b == {(0, 2)}
    assert second.flowers_b == {(2, 2)}
    assert first.score == pytest.approx(0.6)
    assert second.score == pytest.approx(0.3)


def test_exact_probabilities():
    assert probability(1, 1) == Fraction(3, 10)
    assert probability(2, 2) == Fraction(1, 5)
    assert probability(0, 8) == 0


@pytest.mark.parametrize("a,b", [(-1, 1), (1.5, 1), (True, 1), (5, 4)])
def test_invalid_neighbor_counts(a, b):
    with pytest.raises(ValueError):
        probability(a, b)


@pytest.mark.parametrize(
    "size,blocked",
    [
        ((0, 3), []),
        ((True, 3), []),
        (3, []),
        ((3, 3), [(3, 0)]),
        ((3, 3), [(0, 0), (0, 0)]),
        ((3, 3), [0, 0]),
    ],
)
def test_invalid_boards(size, blocked):
    with pytest.raises(ValueError):
        Board(size, blocked)


@pytest.mark.parametrize(
    "a,b",
    [
        ([(0, 0)], [(0, 0)]),
        ([(1, 1)], []),
        ([(-1, 0)], []),
        ([(0, 0), (0, 0)], []),
        ([(0.0, 0)], []),
    ],
)
def test_invalid_layouts(a, b):
    with pytest.raises(ValueError):
        Layout(Board((3, 3), [(1, 1)]), a, b)


@pytest.mark.parametrize("pattern", ["", ".\n..", ".?", ".\n\n."])
def test_invalid_patterns(pattern):
    with pytest.raises(ValueError):
        Board.from_pattern(pattern)


def test_pattern_and_neighbors():
    board = Board.from_pattern(".X.\n...\n...")
    assert board.size == (3, 3)
    assert board.blocked == {(0, 1)}
    assert tuple(board.cells[i] for i in board.neighbors[board.indices[(0, 0)]]) == ((1, 0), (1, 1))


def test_immutable_inputs_and_topology():
    blocked, a = [(0, 0)], [(0, 1)]
    board = Board((3, 3), blocked)
    layout = Layout(board, a)
    blocked.clear()
    a.clear()
    assert board.blocked == {(0, 0)}
    assert layout.flowers_a == {(0, 1)}
    with pytest.raises(FrozenInstanceError):
        layout.flowers_a = frozenset()
    with pytest.raises(TypeError):
        board.indices[(0, 0)] = 100


def test_planting_guards():
    layout = Layout(Board((3, 3), [(0, 0)])).plant((1, 1), "A")
    for position, kind in [((0, 0), "B"), ((1, 1), "B"), ((3, 0), "A"), ((0, 1), "C")]:
        with pytest.raises(ValueError):
            layout.plant(position, kind)


def test_fully_blocked_board():
    layout = Layout(Board.from_pattern("X"))
    assert layout.score == layout.normalized_score == 0
    assert layout.empty == ()


def test_case_counts():
    assert len(CASES["10x14-partial"].cells) == 100
    assert len(CASES["7x13-partial"].cells) == 45
    assert len(CASES["8x8-partial"].cells) == 40
