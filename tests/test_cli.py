import pytest

from flowerplot import Board, Layout, SearchResult, Status
from flowerplot.cli import main
from flowerplot.render import format_influence, format_layout


def test_cli(capsys):
    main(["--case", "3x3-full", "--algorithm", "cp-sat", "--time-limit", "2", "--debug"])
    output = capsys.readouterr().out
    assert "Status: OPTIMAL" in output
    assert "Total score: 1.600000" in output
    assert "Breeding probability:" in output


@pytest.mark.parametrize(
    "args,reason",
    [
        (["--algorithm", "exhaustive", "--case", "4x4-full"], "9 usable"),
        (["--time-limit", "-1"], "finite and positive"),
        (["--algorithm", "cp-sat", "--seed", "1", "1"], "only to"),
        (["--require-optimal"], "only to CP-SAT"),
    ],
)
def test_cli_errors_are_readable(args, reason, capsys):
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2
    assert reason in capsys.readouterr().err


@pytest.mark.parametrize("status", [Status.OPTIMAL, Status.FEASIBLE, Status.UNKNOWN])
def test_optimality_required_cli_exit_status(monkeypatch, capsys, status):
    result = SearchResult(Layout(Board((3, 3))), status, 1.0, 1.6)
    monkeypatch.setattr("flowerplot.cli.search", lambda *args, **kwargs: result)
    args = ["--algorithm", "cp-sat", "--require-optimal"]
    if status == Status.OPTIMAL:
        main(args)
    else:
        with pytest.raises(SystemExit) as error:
            main(args)
        assert error.value.code == 1
    output = capsys.readouterr()
    assert f"Status: {status}" in output.out
    assert "Upper bound:" in output.out
    assert "Optimality gap (absolute):" in output.out
    assert ("Optimality was not proved" in output.err) == (status != Status.OPTIMAL)


def test_layout_rendering():
    layout = Layout(Board.from_pattern(".X.\n..."), [(0, 0)], [(0, 2)])
    assert format_layout(layout) == "A X B\n. . .\nTotal score: 0.300000; normalized: 0.060000"
    assert format_influence(layout).endswith("0.000 X 0.000\n0.000 0.300 0.000")
