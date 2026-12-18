# Changes and algorithm history

This document records the changes from the original imported implementations to
the current package. The benchmark baseline is the original snapshot vendored in
`benchmarks/original/` (the original NumPy search code and the standalone
OR-Tools CP-SAT notebook).
Comparisons use exactly two versions: `original` and `latest`.

## Greedy v1-v3 and their current names

| Original implementation | Current algorithm name | Search policy |
| --- | --- | --- |
| Greedy v1: `algo_greedy_forward_search` | `greedy` | Start at one cell, alternate A/B, and choose the highest-scoring next placement. |
| Greedy v2: `algo_greedy_forward_search_v2` | `multistart` | Run the alternating policy from every usable starting cell and retain the best result. |
| Greedy v3: `algo_greedy_forward_search_v3` | `lookahead` | Try every starting cell, consider either flower type, and use a two-move evaluation when choosing a move. |

These are three distinct policies. Multi-start and lookahead are the descendants
of v2 and v3; they do not replace all three versions with a single algorithm.
The CLI and Python API expose all three names. `--seed` selects the start for
`greedy`; the other two policies try all usable starting cells. `--start-type`
selects the initial flower type for each policy.

The rewrite preserves those broad policies, with deliberate behavior changes:

- Ties are deterministic rather than random.
- V1 now considers every empty usable cell, replacing its radius-10 neighborhood
  and fixed 26-move limit.
- V3's move selection was simplified. The original evaluated the top two moves
  per flower type and conditionally reinserted candidates using score differences.
  Current `lookahead` takes the top two immediate candidates across both types,
  then ranks each by its score plus the best opposite-type second-move score.
  It commits the first move and evaluates again on the next iteration.
- All three policies retain the best layout among evaluated candidates, including
  lookahead candidates, even if it is outside the eventually selected trajectory.
- A shared deadline returns the best known layout when the budget runs out.

These changes can alter placements and scores. In particular, current lookahead
is a rewritten v3 policy, not an exact reproduction of its original heuristic.

The other mappings are original brute force to `exhaustive`, and the original
OR-Tools notebook to `cp-sat`. Current exhaustive search enumerates all states
on boards with at most nine usable cells. The original restricted the number
of flowers, so its completion is reported as `CAPPED`, not proof of optimality.

## Bug fixes

- **Exhausted move lists:** v1 could index `next_moves[0]` after exhausting a
  small board because of its hard-coded move count. Current policies iterate
  over actual empty cells and stop cleanly.
- **Blocked-cell counting:** v2/v3 filtered blocked cells from `positions` and
  subtracted them again when calculating remaining moves. On the 7x13 partial
  plot, 45 usable cells minus 46 blocked cells gave a negative counter; decrementing
  it could never reach zero. Current searches use the actual empty positions.
- **Empty-list detection:** v2 used `if next_move is []`, checking the wrong
  variable and comparing identity with a newly created list. Empty candidates
  were not detected. The new iteration structure avoids this failure.
- **Starting flower type:** v1 created an A flower regardless of the requested
  initial type; v2/v3 overwrote the requested type with A. Current policies honor
  the supplied type, including B.
- **Score consistency:** original brute force returned a normalized score while
  greedy returned a total. All search results now expose the total, with
  normalization available separately on the layout.
- **Input handling:** duplicate, overlapping, blocked, and out-of-bounds placements
  are rejected. Fully blocked boards do not divide by zero. The malformed original
  3x3 example's blocked-cell representation is corrected in shared case definitions.
- **Timing:** runtime is measured for each search call, replacing timing based on
  the original module's import-time `START_TIME`.

The old diagnostic `get_grid_total_squares_influenced()` also counted cells with
zero breeding probability. That helper was removed with the legacy API. This
was a diagnostic issue; it does not establish an error in the breeding formula.

## Shared model and performance improvements

- Immutable `Board` and `Layout` objects replace mutable script state. Algorithms
  return typed `SearchResult` objects with explicit status and runtime.
- Geometry and neighbor lists are cached. Planting a flower updates scores only
  for the affected cell and its neighbors.
- Every solver shares exact integer probability weights derived from fractions.
  The original CP-SAT notebook rounded weights to 1/1000; current CP-SAT optimizes
  the same exact objective used to score Python search results.
- Solver, rendering, case definitions, and CLI code live in separate modules.
  The duplicated wrappers, legacy compatibility API, and notebook solver copies
  were removed. Notebooks now call the installed package.
- Packaging, application dependencies, linting, and test configuration live in
  `pyproject.toml`; `flowerplot` is the installed command.

## CP-SAT solution quality

Large plots could spend their short budgets without finding useful placements.
The solver now starts with a bounded multistart seed: at most 0.25 seconds or
15% of the remaining budget. It provides complete variable hints and imposes an
objective lower bound at the seed score. A caller can also supply an
`initial_layout`, which is validated and retained if solving runs out of time.

The model uses unconditional probability tables with scores gated by whether a
tile is empty, degree-specific variable domains and score bounds, and A/B
symmetry breaking. Seed colors are swapped when needed to satisfy that symmetry.
These changes improve the starting solution and reduce unnecessary model work;
they do not guarantee a proof of optimality within a finite budget.

Results expose `seed_score` and the actual `backend_status`. An overall
`FEASIBLE` result can retain a heuristic seed even when the backend is `UNKNOWN`.
Logs print the seed, score improvement, and backend status to make this visible.

## Tests, comparisons, and readable logs

Tests use an independent scoring oracle, check exact solvers against each other
on small boards, and cover incremental scoring, validation, deadlines, CLI output,
and notebook examples. Every named plot, including both 100-cell layouts, runs
in the regular and extended matrices. Only exhaustive enumeration above nine
usable cells is skipped because it requires `3**N` assignments.

Test logs group results by numeric grid dimensions and layout, sort algorithms
by score descending and runtime ascending, and align score, runtime, budget,
status, and outcome columns. Placement grids appear side by side. Reports are
printed directly to the terminal without requiring artifact files.

Historical comparisons run original and latest in sequential isolated processes
with equal budgets, matching starting seeds, and one CP-SAT worker. Every returned
placement is validated and rescored using the current exact model. The harness
records original greedy candidates so it can return a real partial result at the
deadline. Original exceptions remain `ERROR`; increasing time cannot fix them.
See [benchmark methodology](../benchmarks/README.md) for details.
