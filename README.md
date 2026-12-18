# FlowerPlot

Optimize flower placement in Hello Kitty Island Adventure. The package shares
one exact probability model across exhaustive search, greedy policies, and
OR-Tools CP-SAT. Blocked cells cannot hold flowers or receive a breeding score.
Only empty cells score, using the counts of A/B flowers in their eight neighbors.

## Quick start with Docker Compose

The simplest way to run everything is Docker Compose; nothing else needs to be
installed.

```sh
docker compose build
docker compose run --rm test        # ruff, format check, and the full pytest suite
docker compose run --rm solve --case 5x5-full --algorithm cp-sat --time-limit 30
docker compose run --rm benchmark --time-limit 30   # original vs latest algorithms
```

Pass extra pytest options through `PYTEST_ARGS`, for example
`PYTEST_ARGS=--extended docker compose run --rm test`. Containers run with no
network access.

## Local install (without Docker)

Python 3.12 or newer:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
```

Use `python -m pip install .` for the application without development tools.
Dependencies, command entry points, and test/lint configuration live in
`pyproject.toml`.

## Search from the terminal

```sh
flowerplot --case 3x3-full --algorithm exhaustive
flowerplot --case 8x8-partial --algorithm multistart --time-limit 5
flowerplot --case 10x14-partial --algorithm cp-sat --time-limit 30 --debug
flowerplot --case 5x5-full --algorithm greedy --seed 1 0 --start-type B
```

`python -m flowerplot` runs the same CLI. `--help` lists all named boards and
algorithms. `--debug` prints neighbor counts and breeding probabilities.
Invalid options produce a command-line error with an explanation.

## Python API

```python
from flowerplot import Algorithm, Board, Layout, search
from flowerplot.render import format_layout

board = Board.from_pattern("...\n.X.\n...")
layout = Layout(board, flowers_a=[(0, 0)], flowers_b=[(0, 2)])
print(format_layout(layout))

result = search(board, Algorithm.CP_SAT, time_limit=5)
print(result.status, result.score, result.best_bound)
print(format_layout(result.layout))
```

`Board((rows, columns), blocked=[(row, column), ...])` also constructs a board.
Coordinates are zero-based. Boards and layouts are immutable; `layout.plant(p,
"A")` returns a new layout. Overlapping, duplicate, blocked, and out-of-bounds
placements are rejected. `layout.score` is the total breeding probability;
`layout.normalized_score` divides that total by the number of usable cells.

Boards cache their usable cells and neighbor topology. Layouts cache exact
integer probability weights, and planting updates the affected neighborhood.
`probability(a, b)` exposes the underlying probability as a `Fraction`. Every
solver uses the same table and common integer scale, including CP-SAT, so
rounding cannot change which layout has the best score.

CP-SAT starts with a bounded multistart seed (at most 0.25 seconds or 15% of
the remaining budget), supplies a complete hint, and constrains the objective
to retain at least that score. The model uses unconditional probability tables,
degree-specific domains, and A/B symmetry breaking. You can also supply a known
placement with `search(board, "cp-sat", initial_layout=layout, time_limit=5)`.
The result never discards that feasible placement for a worse solution.

## Solvers and budgets

| Algorithm | Behavior |
| --- | --- |
| `exhaustive` | Enumerates every empty/A/B assignment; limited to nine usable cells |
| `greedy` | Alternates A/B from one starting cell and takes the best next placement |
| `multistart` | Runs the alternating greedy policy from every usable starting cell |
| `lookahead` | Tries every seed and either flower type, evaluating the two best immediate candidates with an opposite-type next move |
| `cp-sat` | Uses OR-Tools to optimize the exact shared objective; one worker by default |

Greedy ties are deterministic. `--seed` applies to `greedy`; multi-start policies
try every usable starting cell. `--start-type` selects the initial flower for
greedy policies and does not apply to exact solvers.

Each result contains an immutable layout, a `Status`, elapsed seconds, and an
upper bound when available. All backends share a wall-clock budget that includes
backend loading and model construction. They check the deadline between units
of work; CP-SAT receives the remaining budget when solving starts. Finishing the
current operation and constructing the result can add a small overhead.

- `OPTIMAL`: exhaustive enumeration finished or CP-SAT proved optimality.
- `HEURISTIC`: the greedy policy completed its attempts, without an optimality proof.
- `TIME_LIMIT`: a Python search stopped early and returned its best layout.
- `FEASIBLE`: a seeded or CP-SAT placement is available without an optimality proof.
- `UNKNOWN`: the budget expired before a seed or CP-SAT incumbent was available.
  The returned empty layout is feasible, and no upper bound is reported.

CP-SAT results also expose `seed_score` and `backend_status`. The CLI output shows the seed score, improvement, and actual backend status so a retained
heuristic seed is distinguishable from a solver-found improvement. A backend
`UNKNOWN` can still return a valid seeded result with overall status `FEASIBLE`.

## Tests

```sh
python -m pytest                      # regular budgets
python -m pytest --extended           # longer budgets on every plot
python -m pytest --search-budget 600 --timeout 630   # ten minutes per search
ruff check .
ruff format --check .
```

Tests check all 729 layouts on a 2x3 board against an independent scoring
oracle, compare CP-SAT and exhaustive optima, validate incremental scoring on
every named board, and cover immutable state, blocked boards, invalid input,
deadlines, rendering, and CLI errors.

The test output groups comparisons by numeric grid dimensions and named board
layout. Each group has an aligned table sorted by score descending, then runtime
ascending, with score, gap from the best observed score, runtime, budget, solver
status, and test outcome. The gap compares algorithms within this run; it does
not imply a proven optimum. Placement grids appear side by side beneath their
comparison. Layouts use `.` for empty, `A`/`B` for flowers, and `X` for blocked.

| Algorithm | Default | `--extended` |
| --- | --- | --- |
| `exhaustive` | 15 s, up to 9 usable cells | 15 s, up to 9 usable cells |
| `greedy` / `multistart` / `lookahead` | 10 s per board | 60 s per board |
| `cp-sat` | 30 s per board | 120 s per board |

Only exhaustive enumeration above nine usable cells is skipped (`3**N` layouts).
Large bounded heuristics may return `TIME_LIMIT`; CP-SAT must retain at least its
seed score. Unexpected test hangs fail after 180 seconds per test.

To require a CP-SAT optimality proof on a plot:

```sh
flowerplot --case 5x5-full --algorithm cp-sat --time-limit 20700 --cp-sat-workers 8 --solver-log --require-optimal
```

`--require-optimal` exits with status 1 if no proof was obtained. Python callers
can set `cp_sat_workers` and `log_search_progress` on `search()`.

## Results

These were produced on 2026-12-17 with `docker compose` (Docker 29.1.3, Compose
2.40.3) on Linux 6.8, a 4-vCPU QEMU virtual CPU, Python 3.12 (image `python:3.12-slim`),
OR-Tools from `ortools>=9.11,<10`. Runtimes of time-limited searches depend on
machine load; compare rows within one run only.

### Test suite

```sh
docker compose run --rm test
```

`ruff check` and `ruff format --check` passed; pytest reported
**165 passed, 8 skipped in 189 s** (the 8 skips are exhaustive search on boards
above nine usable cells). The longer 600-second-per-search profile
(`--search-budget 600`) was not run for this export.

Best score per named board with the default budgets (from the test run; `*` = proven optimal
by CP-SAT or exhaustive search, otherwise the best layout found within its budget):

| Board | Usable cells | exhaustive | greedy | multistart | lookahead | cp-sat |
| --- | --- | --- | --- | --- | --- | --- |
| 3x3-full | 9 | 1.60 * | 0.88 | 1.60 | 1.60 | 1.60 * |
| 3x3-partial | 8 | 1.40 * | 1.30 | 1.40 | 1.40 | 1.40 * |
| 4x4-full | 16 | skipped | 2.60 | 2.60 | 2.80 | 2.80 * |
| 4x5-full | 20 | skipped | 3.60 | 3.60 | 3.50 | 3.60 * |
| 5x4-full | 20 | skipped | 3.40 | 3.50 | 3.40 | 3.60 * |
| 5x5-full | 25 | skipped | 5.10 | 5.10 | 5.10 | 5.10 * |
| 7x13-partial | 45 | skipped | 8.20 | 8.70 | 9.00 | 9.60 (feasible) |
| 8x8-partial | 40 | skipped | 6.80 | 7.60 | 7.60 | 8.10 (feasible) |
| 10x10-full | 100 | skipped | 18.30 | 19.78 (time limit) | 19.88 (time limit) | 19.00 (feasible) |
| 10x14-partial | 100 | skipped | 18.20 | 20.20 (time limit) | 20.20 (time limit) | 19.10 (feasible) |

### Single solve

```sh
docker compose run --rm solve --case 5x5-full --algorithm cp-sat --time-limit 30
```

```text
Case: 5x5-full; algorithm: cp-sat; budget: 30s; require optimal: False
A B . A B
. . . . .
. . . . .
A B . A B
. . . . .
Total score: 5.100000; normalized: 0.204000
Status: OPTIMAL; time: 2.223s
Upper bound: 5.100000
Optimality gap (absolute): 0.000000
Seed score: 5.100000; improvement: +0.000000; CP-SAT backend: OPTIMAL
```

### Original vs latest

```sh
docker compose run --rm benchmark --time-limit 30 --output benchmarks/results/original-vs-latest.json
```

Every named board and all five algorithms, 30 seconds per implementation and
plot, one repetition, run on 2026-12-17 in a temporary container (Python 3.12.16,
OR-Tools 9.15.6755). The full table is in
[benchmarks/results/original-vs-latest.txt](benchmarks/results/original-vs-latest.txt)
(rendered from the raw [JSON](benchmarks/results/original-vs-latest.json)).
See [benchmarks/README.md](benchmarks/README.md) for methodology.

| Status | Latest | Original |
| --- | --- | --- |
| `OPTIMAL` | 8 | 6 |
| `FEASIBLE` (CP-SAT, no proof) | 4 | 4 |
| `HEURISTIC` (policy finished) | 28 | 17 |
| `TIME_LIMIT` (stopped at budget) | 2 | 6 |
| `ERROR` (original code raised) | 0 | 7 |
| `CAPPED` (original exhaustive, flower-count limited) | 0 | 2 |

## Structure

- `flowerplot/model.py`: immutable geometry, layout evaluation, and exact probabilities.
- `flowerplot/search.py` and `result.py`: public search API and typed results.
- `flowerplot/solvers/`: exhaustive, greedy, and CP-SAT implementations with shared budget tracking.
- `flowerplot/render.py`: plain-text layouts and influence tables.
- `flowerplot/cases.py`: ten named boards, with partial boards defined as readable patterns.
- `flowerplot/cli.py`: the installed `flowerplot` command.
- `tests/`: independent oracle, solver matrices, domain tests, and presentation checks.
- `benchmarks/`: original-vs-latest comparison harness; `benchmarks/original/` holds the vendored original sources.
- `Dockerfile`, `compose.yaml`: the Docker Compose workflow described above.

See [Changes and algorithm history](docs/changes.md) for the v1-v3 greedy mapping,
bug fixes, and intentional behavior changes.

## Origin

The original search code and standalone CP-SAT notebook are kept in
`benchmarks/original/` as the comparison baseline.

## License

MIT; see [LICENSE](LICENSE).
