from math import isfinite

import pytest

from flowerplot.cases import CASES
from flowerplot.render import format_layout

from .reporting import SearchReport, format_comparisons


def pytest_addoption(parser):
    parser.addoption(
        "--extended", action="store_true", help="Use longer search budgets on every plot"
    )
    parser.addoption(
        "--search-budget",
        type=float,
        help="Override the search budget in seconds for every algorithm/plot matrix case",
    )


def pytest_configure(config):
    budget = config.getoption("--search-budget")
    if budget is not None and (not isfinite(budget) or budget <= 0):
        raise pytest.UsageError("--search-budget must be finite and positive")


@pytest.fixture
def record_result(record_property):
    def record(name, algorithm, result, budget):
        for key, value in {
            "case_name": name,
            "algorithm": algorithm,
            "solver_status": result.status,
            "score": result.score,
            "elapsed": result.elapsed,
            "time_budget": budget,
            "best_bound": result.best_bound,
            "seed_score": result.seed_score,
            "backend_status": result.backend_status,
        }.items():
            record_property(key, value)
        record_property("layout", format_layout(result.layout))

    return record


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    params = getattr(getattr(item, "callspec", None), "params", {})
    if "name" in params and "algorithm" in params:
        # Skipped cases never reach the result fixture, so label them here too.
        report.user_properties.extend(
            [("case_name", params["name"]), ("algorithm", params["algorithm"])]
        )


def pytest_terminal_summary(terminalreporter):
    reports = []
    for outcome in ("passed", "failed", "error", "skipped"):
        for report in terminalreporter.stats.get(outcome, []):
            data = dict(report.user_properties)
            if "case_name" in data:
                reason = ""
                if report.skipped:
                    reason = (
                        report.longrepr[2]
                        if isinstance(report.longrepr, tuple)
                        else str(report.longrepr)
                    )
                    reason = reason.removeprefix("Skipped: ")
                reports.append(
                    SearchReport(
                        case=data["case_name"],
                        algorithm=str(data["algorithm"]),
                        outcome=outcome,
                        status=str(data.get("solver_status", "-")),
                        score=data.get("score"),
                        elapsed=data.get("elapsed"),
                        budget=data.get("time_budget"),
                        bound=data.get("best_bound"),
                        layout=data.get("layout", ""),
                        skip_reason=reason,
                        seed_score=data.get("seed_score"),
                        backend_status=data.get("backend_status"),
                    )
                )
    if not reports:
        return
    terminalreporter.section("Algorithm comparisons by grid and layout")
    for line in format_comparisons(reports, CASES).splitlines():
        terminalreporter.write_line(line)
