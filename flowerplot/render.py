"""Plain-text presentation shared by the CLI and test reports."""

from .model import SCORE_SCALE, Layout


def format_layout(layout: Layout) -> str:
    symbols = {p: "X" for p in layout.board.blocked}
    symbols.update({p: "A" for p in layout.flowers_a})
    symbols.update({p: "B" for p in layout.flowers_b})
    rows, cols = layout.board.size
    lines = [" ".join(symbols.get((r, c), ".") for c in range(cols)) for r in range(rows)]
    lines.append(f"Total score: {layout.score:.6f}; normalized: {layout.normalized_score:.6f}")
    return "\n".join(lines)


def format_influence(layout: Layout) -> str:
    board, evaluation = layout.board, layout.evaluation
    lines = []
    for label, values, probability in (
        ("Type A neighbors", evaluation.counts_a, False),
        ("Type B neighbors", evaluation.counts_b, False),
        ("Breeding probability", evaluation.probabilities, True),
    ):
        lines.append(label + ":")
        for row in range(board.size[0]):
            cells = []
            for col in range(board.size[1]):
                index = board.indices.get((row, col))
                if index is None:
                    cells.append("X")
                else:
                    value = values[index]
                    cells.append(f"{value / SCORE_SCALE:.3f}" if probability else str(value))
            lines.append(" ".join(cells))
    return "\n".join(lines)
