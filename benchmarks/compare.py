"""Compare the imported original algorithms against the latest implementations."""

import argparse
import json
import platform
import selectors
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import ortools

from flowerplot import Algorithm, Layout
from flowerplot.cases import CASES

ROOT = Path(__file__).resolve().parents[1]
WORKER = Path(__file__).with_name("worker.py")
ORIGINAL_SOURCE = Path(__file__).with_name("original")
ORIGINAL_REVISION = "vendored-original"
WORKER_STARTUP_TIMEOUT = 60
WORKER_SHUTDOWN_GRACE = 5.0


def git(*args):
    """Run git in the checkout; returns '' when this is not a git checkout."""
    try:
        return subprocess.check_output(
            ["git", "-C", str(ROOT), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def snapshot(label: str, destination: Path):
    """Copy the vendored original sources into ``destination``."""
    shutil.copytree(ORIGINAL_SOURCE, destination, dirs_exist_ok=True)
    return label


def run_worker(source, algorithm, board, budget):
    payload = {
        "size": board.size,
        "blocked": sorted(board.blocked),
        "budget": budget,
        "seed": (1, 0) if (1, 0) in board.cells else board.cells[0] if board.cells else None,
    }
    process = subprocess.Popen(
        [sys.executable, "-I", str(WORKER), "--source", str(source), "--algorithm", algorithm],
        cwd=source,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            if not selector.select(timeout=WORKER_STARTUP_TIMEOUT):
                raise RuntimeError(
                    f"Worker dependency imports exceeded {WORKER_STARTUP_TIMEOUT} seconds"
                )
        ready = process.stdout.readline().strip()
        if ready != "READY":
            _, error = process.communicate(timeout=1)
            raise RuntimeError(f"Worker startup failed: {error[-500:]}")
        started = perf_counter()
        try:
            output, error = process.communicate(
                json.dumps(payload), timeout=budget + WORKER_SHUTDOWN_GRACE
            )
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            return {
                "status": "TIMEOUT",
                "elapsed": perf_counter() - started,
                "note": f"Worker did not return a layout within the budget plus {WORKER_SHUTDOWN_GRACE:g}s process grace",
            }
        if process.returncode:
            raise RuntimeError(error[-500:])
        result = json.loads(output)
        if "a" in result:
            try:
                layout = Layout(board, result.pop("a"), result.pop("b"))
                result["score"] = layout.score
            except ValueError as error:
                result.pop("score", None)
                result.update(status="INVALID", error=str(error))
        return result
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", nargs="+", choices=CASES, default=list(CASES))
    parser.add_argument("--algorithm", nargs="+", choices=list(Algorithm), default=list(Algorithm))
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional raw JSON results; all comparisons also print to stdout",
    )
    args = parser.parse_args(argv)
    if not 0 < args.time_limit < float("inf") or args.repeat < 1:
        parser.error("time-limit must be finite and positive; repeat must be at least one")
    data = {
        "created_at": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ortools": ortools.__version__,
        "budget": args.time_limit,
        "repetitions": args.repeat,
        "revisions": {},
        "results": [],
    }
    print(
        "Sequential workers; identical boards and starting seed; one CP-SAT worker and random seed 0."
    )
    print("Imports excluded. Every returned layout is rescored using the current exact model.")
    print(
        f"Original greedy searches record their best evaluated layout at the deadline; process grace is {WORKER_SHUTDOWN_GRACE:g}s."
    )
    print("Original exhaustive search is flower-count-limited (CAPPED), not a proof of optimality.")
    print(
        "Original CP-SAT optimizes rounded scores; all displayed scores use the exact current model."
    )
    with tempfile.TemporaryDirectory(prefix="flowerplot-original-") as directory:
        original = Path(directory) / "original"
        original.mkdir()
        data["revisions"]["original"] = snapshot(ORIGINAL_REVISION, original)
        data["revisions"]["latest"] = git("rev-parse", "HEAD") or "working-tree"
        sources = {"original": original, "latest": ROOT}
        data["working_tree_dirty"] = bool(git("status", "--porcelain"))
        for name in sorted(args.case, key=lambda name: (*CASES[name].size, name)):
            board = CASES[name]
            print(
                f"\n{name} | {len(board.cells)} usable, {len(board.blocked)} blocked | {args.time_limit:.3f}s budget",
                flush=True,
            )
            print(
                f"{'Implementation':<14} {'Algorithm':<11} {'Score':>10} {'Runtime (s)':>12} {'Status':<10}",
                flush=True,
            )
            print("-" * 63, flush=True)
            for algorithm in args.algorithm:
                if algorithm == Algorithm.EXHAUSTIVE and len(board.cells) > 9:
                    print(
                        f"  Skipped exhaustive: 3**{len(board.cells)} layouts exceeds the nine-cell limit.",
                        flush=True,
                    )
                    continue
                for label, source in sources.items():
                    for repetition in range(args.repeat):
                        try:
                            result = run_worker(source, algorithm, board, args.time_limit)
                        except RuntimeError as error:
                            result = {"status": "ERROR", "error": str(error)}
                        row = {
                            "case": name,
                            "algorithm": str(algorithm),
                            "implementation": label,
                            "repetition": repetition + 1,
                            **result,
                        }
                        data["results"].append(row)
                        score = f"{row['score']:.6f}" if "score" in row else "-"
                        elapsed = f"{row['elapsed']:.6f}" if "elapsed" in row else "-"
                        print(
                            f"{label:<14} {algorithm:<11} {score:>10} {elapsed:>12} {row['status']:<10}",
                            flush=True,
                        )
                        if row.get("seed_score") is not None:
                            print(
                                f"  seed {row['seed_score']:.6f}; gain {row['score'] - row['seed_score']:+.6f}; backend {row['backend_status']}",
                                flush=True,
                            )
                        if row.get("error"):
                            print(f"  {row['error']}", flush=True)
    if args.output:
        args.output.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
