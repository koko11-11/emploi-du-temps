
import argparse
import json
import os
import time
from itertools import combinations
from ortools.sat.python import cp_model

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(PROJECT_DIR, "data", "instance-departement.json")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")
MAX_SOLVE_TIME = 230

WEIGHTS = {
    "holes": 1000,
    "last_slot": 100,
    "over_three": 200,
    "same_module": 300
}


def load_data(filename=DATA_FILE):
    with open(filename, "r", encoding="utf-8") as f:
        return json.load(f)


def get_module(session):
    return session.get(
        "module",
        session.get("matiere", session["id"].split("-")[0])
    )


def get_teacher(data, teacher_id):
    for teacher in data["enseignants"]:
        if teacher.get("id", teacher.get("nom")) == teacher_id:
            return teacher
    return {}


def attended_groups(group_ids, groups):
    result = set()

    for gid in group_ids:
        group = next(g for g in groups if g["id"] == gid)
        children = [
            g["id"] for g in groups
            if g.get("parent") == gid
        ]

        if children:
            result.update(children)
        else:
            result.add(gid)

    return result


def get_precedences(data):
    result = []

    for item in data.get("precedences", []):
        if isinstance(item, dict):
            before = item.get("avant", item.get("seance_avant"))
            after = item.get("apres", item.get("seance_apres"))
            result.append((before, after))
        else:
            result.append((item[0], item[1]))

    return result


def build_model(data, original=None):
    model = cp_model.CpModel()

    days = data["jours"]
    slots_count = data["creneaux_par_jour"]
    sessions = data["seances"]
    rooms = data["salles"]
    groups = data["groupes"]

    session_ids = [s["id"] for s in sessions]
    session_by_id = {s["id"]: s for s in sessions}

    attendance = {
        s["id"]: attended_groups(s["groupes"], groups)
        for s in sessions
    }

    x = {}

    for s in sessions:
        sid = s["id"]

        for d in range(len(days)):
            for t in range(slots_count):
                for r in range(len(rooms)):
                    x[sid, d, t, r] = model.NewBoolVar(
                        f"x_{sid}_{d}_{t}_{r}"
                    )

        model.Add(
            sum(
                x[sid, d, t, r]
                for d in range(len(days))
                for t in range(slots_count)
                for r in range(len(rooms))
            ) == 1
        )

    # 1. Chaque séance reçoit un créneau et une salle
    # Déjà assuré par la contrainte d'affectation exactement une fois.

    # 2. Une salle accueille au plus une séance par créneau
    for d in range(len(days)):
        for t in range(slots_count):
            for r in range(len(rooms)):
                model.Add(
                    sum(
                        x[s["id"], d, t, r]
                        for s in sessions
                    ) <= 1
                )

    # 3. Un enseignant ne peut pas avoir deux séances simultanées
    for d in range(len(days)):
        for t in range(slots_count):
            for teacher in data["enseignants"]:
                tid = teacher.get("id", teacher.get("nom"))

                teacher_sessions = [
                    s for s in sessions
                    if s["enseignant"] == tid
                ]

                model.Add(
                    sum(
                        x[s["id"], d, t, r]
                        for s in teacher_sessions
                        for r in range(len(rooms))
                    ) <= 1
                )

    # 3. Un groupe, y compris les sous-groupes d'une promotion,
    # ne peut pas avoir deux séances simultanées
    all_groups = set()
    for members in attendance.values():
        all_groups.update(members)

    for d in range(len(days)):
        for t in range(slots_count):
            for gid in all_groups:
                group_sessions = [
                    s for s in sessions
                    if gid in attendance[s["id"]]
                ]

                model.Add(
                    sum(
                        x[s["id"], d, t, r]
                        for s in group_sessions
                        for r in range(len(rooms))
                    ) <= 1
                )

    # 4. Type et capacité des salles
    for s in sessions:
        sid = s["id"]
        expected_type = s["type_salle"]

        student_count = sum(
            g["effectif"]
            for g in groups
            if g["id"] in attendance[sid]
        )

        for r, room in enumerate(rooms):
            correct_type = room["type"] == expected_type
            enough_capacity = room["capacite"] >= student_count

            if not correct_type or not enough_capacity:
                for d in range(len(days)):
                    for t in range(slots_count):
                        model.Add(x[sid, d, t, r] == 0)

    # 5. Indisponibilités des enseignants
    for s in sessions:
        teacher = get_teacher(data, s["enseignant"])

        for unavailable in teacher.get("indisponibilites", []):
            d, t = unavailable

            if 0 <= d < len(days) and 0 <= t < slots_count:
                for r in range(len(rooms)):
                    model.Add(x[s["id"], d, t, r] == 0)

    # 6. Précédences dans la semaine
    for before, after in get_precedences(data):
        if before not in session_by_id or after not in session_by_id:
            raise ValueError(
                f"Précédence inconnue : {before} -> {after}"
            )

        before_time = sum(
            (d * slots_count + t) * x[before, d, t, r]
            for d in range(len(days))
            for t in range(slots_count)
            for r in range(len(rooms))
        )

        after_time = sum(
            (d * slots_count + t) * x[after, d, t, r]
            for d in range(len(days))
            for t in range(slots_count)
            for r in range(len(rooms))
        )

        model.Add(before_time < after_time)

    # Variables indiquant si une séance est placée un jour donné
    session_day = {}

    for s in sessions:
        sid = s["id"]

        for d in range(len(days)):
            var = model.NewBoolVar(f"session_day_{sid}_{d}")

            daily_sum = sum(
                x[sid, d, t, r]
                for t in range(slots_count)
                for r in range(len(rooms))
            )

            model.Add(daily_sum == var)
            session_day[sid, d] = var

    # Niveau 2 : fonction de coût
    hole_vars = []
    last_slot_vars = []
    excess_vars = []
    same_module_vars = []

    # Préférences : éviter le dernier créneau
    for s in sessions:
        teacher = get_teacher(data, s["enseignant"])

        preferences = teacher.get("preferences") or {}
        avoid_last = (
            preferences.get("eviter_dernier_creneau", False)
            if isinstance(preferences, dict)
            else False
        )

        if avoid_last:
            last_slot_vars.extend(
                x[s["id"], d, slots_count - 1, r]
                for d in range(len(days))
                for r in range(len(rooms))
            )

    # Trous et plus de trois séances par jour
    for gid in all_groups:
        group_sessions = [
            s for s in sessions
            if gid in attendance[s["id"]]
        ]

        for d in range(len(days)):
            occupied = []

            for t in range(slots_count):
                occ = model.NewBoolVar(f"occ_{gid}_{d}_{t}")

                current = sum(
                    x[s["id"], d, t, r]
                    for s in group_sessions
                    for r in range(len(rooms))
                )

                model.Add(current == occ)
                occupied.append(occ)

            # Un trou = créneau vide avec une séance avant et après
            for t in range(1, slots_count - 1):
                before = model.NewBoolVar(f"before_{gid}_{d}_{t}")
                after = model.NewBoolVar(f"after_{gid}_{d}_{t}")
                empty = model.NewBoolVar(f"empty_{gid}_{d}_{t}")
                hole = model.NewBoolVar(f"hole_{gid}_{d}_{t}")

                model.AddMaxEquality(before, occupied[:t])
                model.AddMaxEquality(after, occupied[t + 1:])

                model.Add(empty + occupied[t] == 1)

                model.AddBoolAnd(
                    [before, after, empty]
                ).OnlyEnforceIf(hole)

                model.AddBoolOr([
                    before.Not(),
                    after.Not(),
                    empty.Not(),
                    hole
                ])

                hole_vars.append(hole)

            # Pénalité pour chaque séance au-delà de trois
            count = sum(
                session_day[s["id"], d]
                for s in group_sessions
            )

            excess = model.NewIntVar(
                0, len(group_sessions), f"excess_{gid}_{d}"
            )

            model.AddMaxEquality(excess, [count - 3, 0])
            excess_vars.append(excess)

    # Deux séances du même module le même jour pour un groupe
    for s1, s2 in combinations(sessions, 2):
        common_groups = attendance[s1["id"]] & attendance[s2["id"]]

        if common_groups and get_module(s1) == get_module(s2):
            for d in range(len(days)):
                same_day = model.NewBoolVar(
                    f"same_module_{s1['id']}_{s2['id']}_{d}"
                )

                model.AddBoolAnd([
                    session_day[s1["id"], d],
                    session_day[s2["id"], d]
                ]).OnlyEnforceIf(same_day)

                model.AddBoolOr([
                    session_day[s1["id"], d].Not(),
                    session_day[s2["id"], d].Not(),
                    same_day
                ])

                same_module_vars.append(same_day)

    cost = (
        WEIGHTS["holes"] * sum(hole_vars)
        + WEIGHTS["last_slot"] * sum(last_slot_vars)
        + WEIGHTS["over_three"] * sum(excess_vars)
        + WEIGHTS["same_module"] * sum(same_module_vars)
    )

    # Niveau 3 : variable indiquant si une séance a changé
    moved_vars = []

    if original is not None:
        old_by_id = {item["seance"]: item for item in original}

        for s in sessions:
            sid = s["id"]

            if sid not in old_by_id:
                raise ValueError(f"Séance absente du planning initial : {sid}")

            old = old_by_id[sid]
            old_d = days.index(old["jour"])
            old_t = old["creneau"]
            old_r = next(
                i for i, room in enumerate(rooms)
                if room["id"] == old["salle"]
            )

            moved = model.NewBoolVar(f"moved_{sid}")

            model.Add(
                moved + x[sid, old_d, old_t, old_r] == 1
            )

            moved_vars.append(moved)

    return model, x, cost, moved_vars


def save_solution(data, solver, x, filename):
    result = []

    for s in data["seances"]:
        sid = s["id"]

        for d in range(len(data["jours"])):
            for t in range(data["creneaux_par_jour"]):
                for r, room in enumerate(data["salles"]):
                    if solver.Value(x[sid, d, t, r]):
                        result.append({
                            "seance": sid,
                            "jour": data["jours"][d],
                            "creneau": t,
                            "salle": room["id"]
                        })

    os.makedirs(os.path.dirname(filename), exist_ok=True)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=4)

    return result


def print_solver_stats(solver, status, cost_label="Cost"):
    print("Status:", solver.StatusName(status))
    print(
        f"{cost_label}:",
        solver.ObjectiveValue()
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        else "n/a"
    )
    print("WallTime:", solver.WallTime())
    print("NumConflicts:", solver.NumConflicts())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--instance", default=DATA_FILE)
    parser.add_argument("--output-dir", default=OUTPUT_DIR)
    args = parser.parse_args()

    started = time.monotonic()
    data = load_data(args.instance)
    model, x, cost, _ = build_model(data)

    model.Minimize(cost)

    solver = cp_model.CpSolver()
    remaining = MAX_SOLVE_TIME - (time.monotonic() - started)
    if remaining <= 0:
        raise TimeoutError("Model construction exhausted the solve time budget.")
    solver.parameters.max_time_in_seconds = remaining

    status = solver.Solve(model)
    print_solver_stats(solver, status)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        os.makedirs(args.output_dir, exist_ok=True)
        solution_file = os.path.join(args.output_dir, "solution.json")
        solution = save_solution(data, solver, x, filename=solution_file)
        from generate_html import generate_html
        html_path = generate_html(
            data,
            solution,
            os.path.join(args.output_dir, "timetable.html"),
        )

        print("Solution found!")
        print("Saved to:", solution_file)
        print("HTML timetable saved to:", html_path)
    else:
        print("No feasible solution found.")


if __name__ == "__main__":
    main()
