
import json
import os
from ortools.sat.python import cp_model
from model import load_data, build_model, save_solution

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
ORIGINAL_FILE = os.path.join(PROJECT_DIR, "output", "solution.json")
REPAIRED_FILE = os.path.join(PROJECT_DIR, "output", "repaired-solution.json")


def main():
    data = load_data()

    if not os.path.isfile(ORIGINAL_FILE):
        raise FileNotFoundError(
            f"Initial schedule not found: {ORIGINAL_FILE}. "
            "Generate it first by running model.py."
        )

    with open(ORIGINAL_FILE, "r", encoding="utf-8") as f:
        original = json.load(f)

    model, x, cost, moved_vars = build_model(
        data,
        original=original
    )

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 300

    moved_count = sum(moved_vars)
    model.Minimize(moved_count)

    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("No feasible repaired schedule.")
        print("Status:", solver.StatusName(status))
        return

    best_moved = sum(solver.Value(v) for v in moved_vars)
    print("Minimum moved sessions:", best_moved)
    model.Add(moved_count == best_moved)
    model.Minimize(cost)

    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        print("Could not optimize preferences.")
        print("Status:", solver.StatusName(status))
        return

    repaired = save_solution(
        data,
        solver,
        x,
        filename=REPAIRED_FILE
    )
    from generate_html import generate_html
    html_path = generate_html(
        solution_file=REPAIRED_FILE,
        output_file=os.path.join(
            PROJECT_DIR,
            "output",
            "repaired-timetable.html",
        ),
    )

    print("Repair completed!")
    print("Moved sessions:", best_moved)
    print("Total sessions:", len(repaired))
    print("Preference cost:", solver.ObjectiveValue())
    print("Saved to:", REPAIRED_FILE)
    print("HTML timetable saved to:", html_path)


if __name__ == "__main__":
    main()
