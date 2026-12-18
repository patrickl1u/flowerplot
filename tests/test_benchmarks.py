import json

from benchmarks import compare
from benchmarks.worker import original_notebook
from flowerplot import Board


def test_comparison_is_only_original_vs_latest(monkeypatch, tmp_path, capsys):
    revisions = []
    sources = []

    def fake_snapshot(revision, destination):
        revisions.append(revision)
        return "a" * 40

    def fake_worker(source, algorithm, board, budget):
        sources.append(source)
        return {"status": "HEURISTIC", "score": 1.6, "elapsed": 0.01}

    monkeypatch.setattr(compare, "snapshot", fake_snapshot)
    monkeypatch.setattr(compare, "run_worker", fake_worker)
    monkeypatch.setattr(compare, "git", lambda *args: "b" * 40 if args[0] == "rev-parse" else "")
    output = tmp_path / "results.json"
    compare.main(["--case", "3x3-full", "--algorithm", "greedy", "--output", str(output)])
    result = json.loads(output.read_text())
    assert revisions == ["vendored-original"]
    assert list(result["revisions"]) == ["original", "latest"]
    assert [row["implementation"] for row in result["results"]] == ["original", "latest"]
    assert len(sources) == 2
    assert sources[-1] == compare.ROOT
    assert "latest" in capsys.readouterr().out


def test_current_worker_returns_a_rescored_layout():
    result = compare.run_worker(compare.ROOT, "greedy", Board((3, 3)), 0.1)
    assert result["status"] == "HEURISTIC"
    assert result["score"] == 1.6
    assert result["elapsed"] < 0.1


def test_invalid_historical_layout_is_reported(monkeypatch, tmp_path):
    worker = tmp_path / "fake_worker.py"
    worker.write_text("""import json, sys
print("READY", flush=True)
json.loads(sys.stdin.read())
print(json.dumps({"status": "FEASIBLE", "a": [[0, 0]], "b": [[0, 0]], "elapsed": 0.01}))
""")
    monkeypatch.setattr(compare, "WORKER", worker)
    result = compare.run_worker(tmp_path, "cp-sat", Board((3, 3)), 0.1)
    assert result["status"] == "INVALID"
    assert "overlap" in result["error"]
    assert "score" not in result


def test_unresponsive_worker_is_terminated_without_a_fake_score(monkeypatch, tmp_path):
    monkeypatch.setattr(compare, "WORKER_SHUTDOWN_GRACE", 0.05)
    worker = tmp_path / "fake_worker.py"
    worker.write_text("""import json, sys, time
print("READY", flush=True)
json.loads(sys.stdin.read())
time.sleep(5)
""")
    monkeypatch.setattr(compare, "WORKER", worker)
    result = compare.run_worker(tmp_path, "cp-sat", Board((3, 3)), 0.01)
    assert result["status"] == "TIMEOUT"
    assert "score" not in result
    assert result["elapsed"] < 1


def test_worker_can_return_a_result_during_shutdown_grace(monkeypatch, tmp_path):
    worker = tmp_path / "fake_worker.py"
    worker.write_text("""import json, sys, time
print("READY", flush=True)
json.loads(sys.stdin.read())
time.sleep(0.4)
print(json.dumps({"status": "TIME_LIMIT", "a": [], "b": [], "elapsed": 0.01}))
""")
    monkeypatch.setattr(compare, "WORKER", worker)
    result = compare.run_worker(tmp_path, "greedy", Board((3, 3)), 0.01)
    assert result["status"] == "TIME_LIMIT"
    assert result["score"] == 0


def test_notebook_adapter_bounds_solver_and_captures_actual_positions(tmp_path):
    code = """from ortools.sat.python import cp_model
def solve_tiling(n, m, blocked):
    model = cp_model.CpModel()
    grid = {(0, 0): model.NewIntVar(1, 1, "A"), (0, 1): model.NewIntVar(2, 2, "B")}
    solver = cp_model.CpSolver()
    status = solver.Solve(model)
if __name__ == "__main__":
    raise RuntimeError("Do not run the original unbounded example")
"""
    folder = tmp_path / "jupyter"
    folder.mkdir()
    (folder / "cp-sat.ipynb").write_text(json.dumps({"cells": [{"source": code.splitlines(True)}]}))
    run = original_notebook(tmp_path)
    result = run({"size": (1, 2), "blocked": [], "budget": 0.1})
    assert result["status"] == "OPTIMAL"
    assert result["a"] == [(0, 0)]
    assert result["b"] == [(0, 1)]


def test_vendored_original_source_can_be_snapshotted(tmp_path):
    assert compare.snapshot("vendored-original", tmp_path) == "vendored-original"
    assert (tmp_path / "flowerplot.py").exists()
    assert (tmp_path / "jupyter/cp-sat.ipynb").exists()
    assert not (tmp_path / "flowerplot").exists()
