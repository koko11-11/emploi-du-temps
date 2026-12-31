
import argparse
import json
import os
import time
from ortools.sat.python import cp_model
from model import load_data, build_model, save_solution
from model import print_solver_stats

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")
MAX_TOTAL_TIME = 230


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--instance", default=os.path.join(
        PROJECT_DIR, "data", "instance-departement.json"
    ))
    parser.add_argument("--output-dir", default=OUTPUT_DIR)
    args = parser.parse_args()
    started = time.monotonic()
    original_file = os.path.join(args.output_dir, "solution.json")
    repaired_file = os.path.join(args.output_dir, "repaired-solution.json")
    data = load_data(args.instance)

    if not os.path.isfile(original_file):
        raise FileNotFoundError(
            f"Initial schedule not found: {original_file}. "
            "Generate it first by running model.py."
        )

    with open(original_file, "r", encoding="utf-8") as f:
        original = json.load(f)

    model, x, cost, moved_vars = build_model(
        data,
        original=original
    )

    solver = cp_model.CpSolver()
    remaining = MAX_TOTAL_TIME - (time.monotonic() - started)
    if remaining <= 0:
        raise TimeoutError("Repair model construction exhausted the time budget.")
    solver.parameters.max_time_in_seconds = min(115, remaining)

    moved_count = sum(moved_vars)
    model.Minimize(moved_count)

    status = solver.Solve(model)
    print("Move minimization:")
    print_solver_stats(solver, status, "Moved-session objective")

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("No feasible repaired schedule.")
        return

    best_moved = sum(solver.Value(v) for v in moved_vars)
    print("Moved sessions:", best_moved)
    model.Add(moved_count == best_moved)
    model.Minimize(cost)

    remaining = MAX_TOTAL_TIME - (time.monotonic() - started)
    if remaining <= 0:
        raise TimeoutError("Repair time budget exhausted before preference optimization.")
    solver.parameters.max_time_in_seconds = remaining
    status = solver.Solve(model)
    print("Preference optimization:")
    print_solver_stats(solver, status, "Preference cost")

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("Could not optimize preferences.")
        return

    repaired = save_solution(
        data,
        solver,
        x,
        filename=repaired_file
    )
    from generate_html import generate_html
    html_path = generate_html(
        data,
        repaired,
        os.path.join(args.output_dir, "repaired-timetable.html"),
    )

    print("Repair completed!")
    print("Total sessions:", len(repaired))
    print("Saved to:", repaired_file)
    print("HTML timetable saved to:", html_path)


if __name__ == "__main__":
    main()
