"""Exact enumeration for small boards without retaining intermediate layouts."""

from itertools import product

from ..model import Layout
from ..result import Status
from .context import SearchContext

MAX_CELLS = 9


def solve(context: SearchContext):
    cells = context.board.cells
    for states in product(range(3), repeat=len(cells)):
        context.check_budget()
        layout = Layout(
            context.board,
            frozenset(p for p, state in zip(cells, states) if state == 1),
            frozenset(p for p, state in zip(cells, states) if state == 2),
        )
        context.consider(layout)
    return context.finish(Status.OPTIMAL, context.best.score)
