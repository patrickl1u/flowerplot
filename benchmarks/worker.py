"""Isolated historical-code runner; stdout is a small JSON protocol."""

import argparse
import ast
import contextlib
import json
import os
import random
import signal
import sys
from pathlib import Path
from time import perf_counter

LEGACY_ALGORITHMS = {
    "exhaustive": "threaded_bruteforce",
    "greedy": "greedy_forward",
    "multistart": "greedy_forward_overlap",
    "lookahead": "greedy_forward_place_any",
}


def original_notebook(source: Path):
    notebook = json.loads((source / "jupyter/cp-sat.ipynb").read_text())
    code = next(
        "".join(cell["source"])
        for cell in reversed(notebook["cells"])
        if "def solve_tiling" in "".join(cell["source"])
        and not "".join(cell["source"]).startswith("#")
    )
    captured = {}

    def capture(solver, status, grid):
        captured["status"] = solver.StatusName(status)
        if captured["status"] in ("OPTIMAL", "FEASIBLE"):
            captured["a"] = [p for p, variable in grid.items() if solver.Value(variable) == 1]
            captured["b"] = [p for p, variable in grid.items() if solver.Value(variable) == 2]

    class Instrument(ast.NodeTransformer):
        def visit_Assign(self, node):
            if not isinstance(node.value, ast.Call) or not isinstance(
                node.value.func, ast.Attribute
            ):
                return node
            if node.value.func.attr == "CpSolver":
                # Only runtime/worker settings change; retain the original formulation.
                return [
                    node,
                    *ast.parse("""
solver.parameters.max_time_in_seconds = max(0, deadline - clock())
solver.parameters.num_search_workers = 1
solver.parameters.random_seed = 0
""").body,
                ]
            if node.value.func.attr == "Solve":
                return [node, *ast.parse("capture(solver, status, grid)").body]
            return node

    namespace = {"__name__": "historical_benchmark", "capture": capture, "clock": perf_counter}
    tree = ast.fix_missing_locations(Instrument().visit(ast.parse(code)))
    exec(compile(tree, "historical_cp_sat", "exec"), namespace)  # noqa: S102 - versioned source

    def run(payload):
        namespace["deadline"] = perf_counter() + payload["budget"]
        namespace["solve_tiling"](*payload["size"], [tuple(p) for p in payload["blocked"]])
        return dict(captured)

    return run


def prepare(source: Path, algorithm: str):
    sys.path.insert(0, str(source))
    if algorithm == "cp-sat":
        # Exclude dependency import time equally for every revision.
        from ortools.sat.python import cp_model  # noqa: F401
    if (source / "flowerplot/result.py").exists():
        from flowerplot import Board, search

        def run(payload):
            board = Board(tuple(payload["size"]), payload["blocked"])
            seed = tuple(payload["seed"]) if algorithm == "greedy" else None
            result = search(board, algorithm, time_limit=payload["budget"], seed=seed)
            return {
                "status": str(result.status),
                "a": list(result.layout.flowers_a),
                "b": list(result.layout.flowers_b),
                "seed_score": getattr(result, "seed_score", None),
                "backend_status": getattr(result, "backend_status", None),
            }

        return run
    if algorithm == "cp-sat":
        return original_notebook(source)
    import flowerplot

    best = {}
    original_init = flowerplot.flowerplot.__init__

    def tracked_init(plot, *args, **kwargs):
        original_init(plot, *args, **kwargs)
        if plot.score_sum > best.get("score", -1):
            best.update(score=plot.score_sum, a=list(plot.obj_a_locs), b=list(plot.obj_b_locs))

    flowerplot.flowerplot.__init__ = tracked_init

    class HistoricalDeadline(Exception):
        pass

    def deadline(signum, frame):
        raise HistoricalDeadline

    def run(payload):
        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL, payload["budget"])
        try:
            results = flowerplot.solve(
                tuple(payload["size"]),
                [tuple(p) for p in payload["blocked"]],
                algo=LEGACY_ALGORITHMS[algorithm],
                start_seed_location=tuple(payload["seed"]),
                start_move_type="A",
            )
            plot = results[0][3]
            return {
                "status": "CAPPED" if algorithm == "exhaustive" else "HEURISTIC",
                "a": list(plot.obj_a_locs),
                "b": list(plot.obj_b_locs),
            }
        except HistoricalDeadline:
            return {"status": "TIME_LIMIT", **best}
        except Exception as error:  # noqa: BLE001 - expose old failures alongside evaluated candidates
            return {"status": "ERROR", "error": f"{type(error).__name__}: {error}", **best}
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)

    return run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--algorithm", required=True)
    args = parser.parse_args()
    random.seed(0)
    run = prepare(args.source, args.algorithm)
    print("READY", flush=True)
    payload = json.loads(sys.stdin.read())
    started = perf_counter()
    try:
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            data = run(payload)
    except Exception as error:  # noqa: BLE001 - report historical failures without hiding them
        data = {"status": "ERROR", "error": f"{type(error).__name__}: {error}"}
    data["elapsed"] = perf_counter() - started
    print(json.dumps(data), flush=True)


if __name__ == "__main__":
    main()
