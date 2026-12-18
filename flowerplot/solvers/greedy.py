"""Deterministic greedy policies sharing move generation and incremental scoring."""

from dataclasses import dataclass

from ..model import Flower, Layout
from ..result import Algorithm, Status
from .context import SearchContext


@dataclass(frozen=True)
class Move:
    layout: Layout
    flower: Flower


def candidates(context: SearchContext, layout: Layout, kinds: tuple[Flower, ...]):
    moves = []
    for position in layout.empty:
        for kind in kinds:
            context.check_budget()
            candidate = layout.plant(position, kind)
            context.consider(candidate)
            moves.append(Move(candidate, kind))
    return sorted(moves, key=lambda move: move.layout.score_units, reverse=True)


def choose_lookahead(context: SearchContext, moves: list[Move]) -> Move:
    best, best_score = moves[0], -1
    for move in moves[:2]:
        opposite = "B" if move.flower == "A" else "A"
        following = candidates(context, move.layout, (opposite,))
        score = move.layout.score_units
        if following:
            score += following[0].layout.score_units
        if score > best_score:
            best, best_score = move, score
    return best


def solve(context: SearchContext, algorithm: Algorithm):
    seeds = context.board.cells
    if algorithm == Algorithm.GREEDY and seeds:
        seeds = (context.seed if context.seed is not None else seeds[0],)
    for seed in seeds:
        context.check_budget()
        layout = Layout(context.board).plant(seed, context.start_type)
        kind = "B" if context.start_type == "A" else "A"
        while layout.empty:
            kinds = ("A", "B") if algorithm == Algorithm.LOOKAHEAD else (kind,)
            moves = candidates(context, layout, kinds)
            chosen = (
                choose_lookahead(context, moves) if algorithm == Algorithm.LOOKAHEAD else moves[0]
            )
            layout = chosen.layout
            kind = "B" if chosen.flower == "A" else "A"
    return context.finish(Status.HEURISTIC)
