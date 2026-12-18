"""Command-line interface for named-board searches."""

import argparse

from .cases import CASES
from .render import format_influence, format_layout
from .result import Algorithm, Status
from .search import search


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Search flower layouts with a bounded runtime")
    parser.add_argument("--case", choices=sorted(CASES), default="3x3-full")
    parser.add_argument("--algorithm", choices=list(Algorithm), default=Algorithm.MULTISTART)
    parser.add_argument("--time-limit", type=float, default=10.0)
    parser.add_argument(
        "--require-optimal", action="store_true", help="Fail unless CP-SAT proves optimality"
    )
    parser.add_argument("--cp-sat-workers", type=int, default=1)
    parser.add_argument(
        "--solver-log", action="store_true", help="Print CP-SAT search and bound progress"
    )
    parser.add_argument(
        "--seed",
        type=int,
        nargs=2,
        metavar=("ROW", "COLUMN"),
        help="Starting cell for --algorithm greedy",
    )
    parser.add_argument("--start-type", choices=("A", "B"), default="A")
    parser.add_argument(
        "--debug", action="store_true", help="Show neighbor counts and breeding probabilities"
    )
    args = parser.parse_args(argv)
    if args.require_optimal and args.algorithm != Algorithm.CP_SAT:
        parser.error("--require-optimal applies only to CP-SAT")
    print(
        f"Case: {args.case}; algorithm: {args.algorithm}; budget: {args.time_limit:g}s; "
        f"require optimal: {args.require_optimal}",
        flush=True,
    )
    try:
        result = search(
            CASES[args.case],
            args.algorithm,
            time_limit=args.time_limit,
            seed=tuple(args.seed) if args.seed else None,
            start_type=args.start_type,
            cp_sat_workers=args.cp_sat_workers,
            log_search_progress=args.solver_log,
        )
    except ValueError as error:
        parser.error(str(error))
    print(format_layout(result.layout))
    print(f"Status: {result.status}; time: {result.elapsed:.3f}s")
    if result.best_bound is not None:
        print(f"Upper bound: {result.best_bound:.6f}")
        print(f"Optimality gap (absolute): {max(0.0, result.best_bound - result.score):.6f}")
    if result.seed_score is not None:
        print(
            f"Seed score: {result.seed_score:.6f}; improvement: {result.score - result.seed_score:+.6f}; "
            f"CP-SAT backend: {result.backend_status}"
        )
    if args.debug:
        print(format_influence(result.layout))
    if args.require_optimal and result.status != Status.OPTIMAL:
        parser.exit(1, "Optimality was not proved; the result above is not a completed proof.\n")
