from dataclasses import replace

from flowerplot import Board

from .reporting import SearchReport, format_comparisons


def sample(algorithm="greedy", **kwargs):
    return replace(
        SearchReport(
            "3x3-full", algorithm, "passed", "HEURISTIC", score=1.6, elapsed=0.1, budget=2.0
        ),
        **kwargs,
    )


def test_rank_by_score_then_runtime_and_align_numeric_columns():
    reports = [
        sample("greedy", score=1.4, elapsed=0.01),
        sample("cp-sat", elapsed=1.5, status="OPTIMAL", bound=1.6),
        sample("lookahead", elapsed=0.2),
    ]
    text = format_comparisons(reports, {"3x3-full": Board((3, 3))})
    rows = [
        line for line in text.splitlines() if line.startswith(("greedy ", "cp-sat ", "lookahead "))
    ]
    assert [row.split()[0] for row in rows] == ["lookahead", "cp-sat", "greedy"]
    assert rows[0].split() == [
        "lookahead",
        "1.600000",
        "0.000000",
        "0.200000",
        "2.000",
        "HEURISTIC",
        "PASSED",
    ]
    assert rows[2].split()[2] == "0.200000"
    assert (
        len({row.index(value) for row, value in zip(rows, ("1.600000", "1.600000", "1.400000"))})
        == 1
    )
    assert len({row.index(value) for row, value in zip(rows, ("0.200", "1.500", "0.010"))}) == 1
    assert "cp-sat upper bound: 1.600000" in text


def test_grid_order_is_numeric_with_separate_layout_groups():
    boards = {
        "10x10-full": Board((10, 10)),
        "3x3-partial": Board.from_pattern("X..\n...\n..."),
        "3x3-full": Board((3, 3)),
        "8x8-full": Board((8, 8)),
    }
    reports = [replace(sample(), case=name) for name in boards]
    text = format_comparisons(reports, boards)
    headers = [line for line in text.splitlines() if " | " in line]
    assert headers == [
        "3 x 3 | 3x3-full | 9 usable, 0 blocked",
        "3 x 3 | 3x3-partial | 8 usable, 1 blocked",
        "8 x 8 | 8x8-full | 64 usable, 0 blocked",
        "10 x 10 | 10x10-full | 100 usable, 0 blocked",
    ]


def test_skip_reason_stays_beside_its_board_and_follows_executed_results():
    skipped = SearchReport("3x3-full", "exhaustive", "skipped", skip_reason="Outside routine cap")
    text = format_comparisons([skipped, sample()], {"3x3-full": Board((3, 3))})
    assert text.index("greedy ") < text.index("exhaustive ")
    assert "Skipped exhaustive: Outside routine cap" in text
    row = next(line for line in text.splitlines() if line.startswith("exhaustive "))
    assert row.split() == ["exhaustive", "-", "-", "-", "-", "-", "SKIPPED"]


def test_combined_suites_keep_execution_over_skip_and_failure_over_pass():
    skipped = SearchReport("3x3-full", "greedy", "skipped", skip_reason="Covered by routine suite")
    text = format_comparisons(
        [skipped, sample(), sample(outcome="failed")], {"3x3-full": Board((3, 3))}
    )
    rows = [line for line in text.splitlines() if line.startswith("greedy ")]
    assert len(rows) == 1
    assert rows[0].endswith("FAILED")
    assert "Covered by routine" not in text


def test_identical_layouts_share_a_panel_and_different_layouts_are_side_by_side():
    first = ". A .\n. B .\n. A .\nTotal score: 1.600000; normalized: 0.177778"
    second = ". . .\nB A B\n. . .\nTotal score: 1.600000; normalized: 0.177778"
    text = format_comparisons(
        [
            sample(layout=first),
            sample("multistart", layout=first, elapsed=0.2),
            sample("cp-sat", layout=second, elapsed=0.3),
        ],
        {"3x3-full": Board((3, 3))},
    )
    placements = text.split("Placements ", 1)[1]
    assert "greedy / multistart    cp-sat" in placements
    header = next(line for line in placements.splitlines() if line.startswith("greedy /"))
    grid_row = next(line for line in placements.splitlines() if line.startswith(". B ."))
    assert grid_row.index("B A B") == header.index("cp-sat")
    assert "Total score:" not in placements
    assert all(not line.endswith(" ") for line in text.splitlines())


def test_wide_boards_wrap_panels_into_batches():
    board = Board((2, 25))
    reports = [
        replace(sample(algorithm, layout=" ".join([symbol] * 25)), case="wide")
        for algorithm, symbol in (("greedy", "A"), ("cp-sat", "B"), ("lookahead", "."))
    ]
    text = format_comparisons(reports, {"wide": board})
    assert "A A A" in text and "B B B" in text
    assert max(map(len, text.splitlines())) <= 100


def test_all_skipped_group_has_no_fake_scores_or_placements():
    text = format_comparisons(
        [SearchReport("3x3-full", "cp-sat", "skipped", skip_reason="Cap")],
        {"3x3-full": Board((3, 3))},
    )
    assert "SKIPPED" in text
    assert "Placements" not in text
    assert "0.000000" not in text


def test_seeded_result_exposes_backend_status_and_actual_gain():
    report = sample(
        "cp-sat", score=20.0, status="FEASIBLE", seed_score=20.0, backend_status="UNKNOWN"
    )
    text = format_comparisons([report], {"3x3-full": Board((3, 3))})
    assert "FEASIBLE" in text
    assert "cp-sat seed: 20.000000; improvement: +0.000000; backend: UNKNOWN" in text
