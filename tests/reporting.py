"""Human-readable algorithm comparisons for pytest and test logs."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from textwrap import wrap

from flowerplot import Board


@dataclass(frozen=True)
class SearchReport:
    case: str
    algorithm: str
    outcome: str
    status: str = "-"
    score: float | None = None
    elapsed: float | None = None
    budget: float | None = None
    bound: float | None = None
    layout: str = ""
    skip_reason: str = ""
    seed_score: float | None = None
    backend_status: str | None = None


def _table(rows: list[list[str]]) -> list[str]:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    numeric = {1, 2, 3, 4}

    def line(row):
        return "  ".join(
            value.rjust(width) if i in numeric else value.ljust(width)
            for i, (value, width) in enumerate(zip(row, widths))
        ).rstrip()

    return [line(rows[0]), "  ".join("-" * width for width in widths), *map(line, rows[1:])]


def _layouts(reports: list[SearchReport], width: int = 100) -> list[str]:
    panels: dict[str, list[str]] = defaultdict(list)
    for report in reports:
        if report.layout:
            grid = "\n".join(
                line for line in report.layout.splitlines() if not line.startswith("Total score:")
            )
            panels[grid].append(report.algorithm)
    lines = []
    batch: list[list[str]] = []

    def flush():
        if not batch:
            return
        sizes = [max(map(len, panel)) for panel in batch]
        for row in range(max(map(len, batch))):
            lines.append(
                "    ".join(
                    (panel[row] if row < len(panel) else "").ljust(size)
                    for panel, size in zip(batch, sizes)
                ).rstrip()
            )
        lines.append("")
        batch.clear()

    for grid, algorithms in panels.items():
        # Identical placements share a panel, keeping comparisons compact.
        panel = [" / ".join(algorithms), *grid.splitlines()]
        proposed = sum(max(map(len, existing)) for existing in [*batch, panel]) + 4 * len(batch)
        if batch and proposed > width:
            flush()
        batch.append(panel)
    flush()
    return lines


def format_comparisons(reports: Iterable[SearchReport], boards: Mapping[str, Board]) -> str:
    # A combined run may skip a pair in one suite and execute it in the other.
    # Keep the executed result, and preserve failures over successful outcomes.
    outcomes = {"skipped": 0, "passed": 1, "failed": 2, "error": 3}
    unique: dict[tuple[str, str], SearchReport] = {}
    for report in reports:
        key = (report.case, report.algorithm)
        previous = unique.get(key)
        if previous is None or (outcomes[report.outcome], report.score is not None) > (
            outcomes[previous.outcome],
            previous.score is not None,
        ):
            unique[key] = report
    grouped: dict[str, list[SearchReport]] = defaultdict(list)
    for report in unique.values():
        grouped[report.case].append(report)
    lines = [
        "Grouped by grid size and board layout; highest score first, then shortest runtime.",
        "Gap = best observed score minus score in this run; it is not an optimality gap.",
        "Runtime and budget are seconds. Layouts: . empty, A/B flowers, X blocked.",
        "",
    ]
    for case in sorted(grouped, key=lambda name: (*boards[name].size, name)):
        board = boards[case]
        title = (
            f"{board.size[0]} x {board.size[1]} | {case} | "
            f"{len(board.cells)} usable, {len(board.blocked)} blocked"
        )
        lines.extend([title, "=" * len(title)])
        ordered = sorted(
            grouped[case],
            key=lambda report: (
                report.score is None,
                -report.score if report.score is not None else 0,
                report.elapsed if report.elapsed is not None else float("inf"),
                report.algorithm,
            ),
        )
        scores = [report.score for report in ordered if report.score is not None]
        best = max(scores) if scores else None
        table = [["Algorithm", "Score", "Gap", "Runtime", "Budget", "Solver", "Test"]]
        for report in ordered:
            table.append(
                [
                    report.algorithm,
                    f"{report.score:.6f}" if report.score is not None else "-",
                    f"{best - report.score:.6f}" if report.score is not None else "-",
                    f"{report.elapsed:.6f}" if report.elapsed is not None else "-",
                    f"{report.budget:.3f}" if report.budget is not None else "-",
                    report.status,
                    report.outcome.upper(),
                ]
            )
        lines.extend(_table(table))
        for report in ordered:
            if report.bound is not None:
                lines.append(f"  {report.algorithm} upper bound: {report.bound:.6f}")
            if report.seed_score is not None:
                lines.append(
                    f"  {report.algorithm} seed: {report.seed_score:.6f}; "
                    f"improvement: {report.score - report.seed_score:+.6f}; "
                    f"backend: {report.backend_status}"
                )
        skipped = [report for report in ordered if report.skip_reason]
        if skipped:
            lines.append("")
            for report in skipped:
                lines.extend(
                    wrap(
                        f"Skipped {report.algorithm}: {report.skip_reason.removeprefix(f'{report.algorithm}: ')}",
                        width=100,
                        initial_indent="  ",
                        subsequent_indent="    ",
                    )
                )
        if any(report.layout for report in ordered):
            lines.extend(
                ["", "Placements (same order as the table; identical layouts share a panel):"]
            )
            lines.extend(_layouts(ordered))
        lines.append("")
    return "\n".join(lines).rstrip()
