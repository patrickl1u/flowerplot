# Original vs Latest

Run from the repository root after installing the development environment:

```sh
python -m benchmarks.compare
python -m benchmarks.compare --case 10x10-full 10x14-partial --algorithm cp-sat --time-limit 5 --repeat 3
python -m benchmarks.compare --output /tmp/comparison.json
```

All named plots and all five algorithms are included by default. Exhaustive
enumeration above nine usable cells is explicitly skipped; the other algorithms
run on the larger plots with bounded time. The default is 60 seconds per
implementation and plot, with one repetition. With Docker Compose:
`docker compose run --rm benchmark --time-limit 5`.

## Sources

| Label | Snapshot | Meaning |
| --- | --- | --- |
| `original` | `benchmarks/original/` | Original NumPy search code and standalone CP-SAT notebook |
| `latest` | Working checkout | Latest algorithms, with commit and dirty-state metadata recorded |

The original sources are vendored in `benchmarks/original/` (`flowerplot.py`
and `jupyter/cp-sat.ipynb`, outputs cleared); no Git history is required. There
are exactly two implementations per algorithm: original and latest.

The harness copies the vendored sources into a temporary directory and runs each
implementation in its own process. Production code does not import or maintain
the historical APIs.

## Fairness and interpretation

- Workers run sequentially in separate processes. Dependency imports occur
  before timing; board construction, search setup, model construction, and
  solving count toward the measured runtime.
- Every implementation receives the same board, time budget, starting flower
  type A, and starting cell `(1, 0)` when usable (otherwise the first usable
  cell). Multi-start algorithms retain their policy of trying all starts.
- Python's random seed is zero. Every CP-SAT version uses one worker and random
  seed zero. The original notebook is instrumented only to apply these settings,
  limit its runtime, and extract actual placements; its formulation is retained.
- Original greedy functions have no time limit or result checkpoint. The harness
  records their best evaluated candidate after layout construction and stops
  them at the deadline. `TIME_LIMIT` therefore describes a partial search, while
  `ERROR` preserves an original exception, possibly with an evaluated placement.
  This small recording overhead is part of their runtime.
- A parent-process timeout allows 5 seconds of shutdown grace after the search budget
  and up to 60 seconds for dependency imports before timing starts. An unresponsive
  worker is killed and reported as `TIMEOUT`, with no invented score.
- Every returned layout is validated and rescored using the current exact
  probability model. Historical normalized scores are not mixed with totals.
  Invalid placements are reported as `INVALID` without a score.
- Original exhaustive search caps the number of flowers, so its completion is
  `CAPPED`, not a global optimality proof. Original CP-SAT rounds its objective
  weights to 1/1000; its `OPTIMAL` status refers to that rounded objective.
- CP-SAT's current heuristic seed is inside the same total budget as the solve.
  Its seed score, gain, and actual backend status are printed explicitly.
- Runs limited by wall time vary with machine load. Use `--repeat` for multiple
  samples; the optional JSON records every sample, dependency versions, platform,
  source commits, budget, and checkout state.

Changing the benchmark budget can change both score and runtime. Compare rows
from the same run rather than treating results from different machines as
directly comparable.
