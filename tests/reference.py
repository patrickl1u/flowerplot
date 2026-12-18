"""Independent exact scoring oracle used only by tests."""

from fractions import Fraction

from flowerplot import Board, Layout


def reference_score(board: Board, a, b) -> Fraction:
    total = Fraction(0)
    for row in range(board.size[0]):
        for col in range(board.size[1]):
            position = (row, col)
            if position in board.blocked or position in a or position in b:
                continue
            count_a = sum(max(abs(row - r), abs(col - c)) == 1 for r, c in a)
            count_b = sum(max(abs(row - r), abs(col - c)) == 1 for r, c in b)
            count = count_a + count_b
            if count_a and count_b:
                total += Fraction(3 * count_a * count_b, 5 * count * (count - 1))
    return total


def assert_feasible(result, board):
    import pytest

    layout = result.layout
    assert layout.board == board
    assert not layout.flowers_a & layout.flowers_b
    assert layout.flowers_a | layout.flowers_b <= set(board.cells)
    assert result.score == pytest.approx(
        float(reference_score(board, layout.flowers_a, layout.flowers_b))
    )
    assert result.score >= 0
    if result.best_bound is not None:
        assert result.best_bound + 1e-8 >= result.score
    assert Layout(board, layout.flowers_a, layout.flowers_b).evaluation == layout.evaluation
