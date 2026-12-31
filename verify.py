
import argparse
import json
import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(PROJECT_DIR, "data", "instance-departement.json")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")


def attended_groups(group_ids, groups, errors):
    result = set()
    for gid in group_ids:
        group = next((g for g in groups if g["id"] == gid), None)
        if group is None:
            errors.append(f"Unknown group: {gid}")
            continue
        children = [g["id"] for g in groups if g.get("parent") == gid]
        result.update(children or [gid])
    return result


def get_precedences(data):
    result = []
    for item in data.get("precedences", []):
        if isinstance(item, dict):
            result.append((
                item.get("avant", item.get("seance_avant")),
                item.get("apres", item.get("seance_apres")),
            ))
        else:
            result.append((item[0], item[1]))
    return result


def verify(data, solution):
    days = data["jours"]
    slots_count = data["creneaux_par_jour"]
    sessions = data["seances"]
    groups = data["groupes"]
    session_by_id = {s["id"]: s for s in sessions}
    room_by_id = {r["id"]: r for r in data["salles"]}
    teacher_by_id = {t.get("id", t.get("nom")): t for t in data["enseignants"]}
    errors = []
    assignments = {}

    for item in solution:
        sid = item.get("seance")
        if sid not in session_by_id:
            errors.append(f"Unknown session: {sid}")
            continue
        assignments.setdefault(sid, []).append(item)

    for sid in session_by_id:
        count = len(assignments.get(sid, []))
        if count == 0:
            errors.append(f"Session not scheduled: {sid}")
        elif count > 1:
            errors.append(f"Session scheduled more than once: {sid}")

    valid_assignments = []
    for item in solution:
        sid = item.get("seance")
        if sid not in session_by_id:
            continue
        session = session_by_id[sid]
        day, slot, room_id = (
            item.get("jour"), item.get("creneau"), item.get("salle")
        )
        if day not in days:
            errors.append(f"Invalid day for {sid}: {day}")
            continue
        if not isinstance(slot, int) or not 0 <= slot < slots_count:
            errors.append(f"Invalid slot for {sid}: {slot}")
            continue
        if room_id not in room_by_id:
            errors.append(f"Invalid room for {sid}: {room_id}")
            continue

        valid_assignments.append(item)
        room = room_by_id[room_id]
        if room["type"] != session["type_salle"]:
            errors.append(f"Wrong room type for {sid}: {room_id}")

        members = attended_groups(session["groupes"], groups, errors)
        student_count = sum(
            g["effectif"] for g in groups if g["id"] in members
        )
        if room["capacite"] < student_count:
            errors.append(f"Insufficient room capacity for {sid}: {room_id}")

        teacher_id = session["enseignant"]
        teacher = teacher_by_id.get(teacher_id)
        if teacher is None:
            errors.append(f"Unknown teacher for {sid}: {teacher_id}")
        elif [days.index(day), slot] in teacher.get("indisponibilites", []):
            errors.append(f"Teacher unavailable for {sid}: {teacher_id}")

    room_usage = {}
    teacher_usage = {}
    group_usage = {}
    for item in valid_assignments:
        sid = item["seance"]
        session = session_by_id[sid]
        key = (item["jour"], item["creneau"])
        room_key = key + (item["salle"],)
        if room_key in room_usage:
            errors.append(f"Room conflict: {room_usage[room_key]} and {sid}")
        else:
            room_usage[room_key] = sid

        teacher_key = (session["enseignant"], key)
        if teacher_key in teacher_usage:
            errors.append(
                f"Teacher conflict: {teacher_usage[teacher_key]} and {sid}"
            )
        else:
            teacher_usage[teacher_key] = sid

        for gid in attended_groups(session["groupes"], groups, errors):
            group_key = (gid, key)
            if group_key in group_usage:
                errors.append(f"Group conflict: {group_usage[group_key]} and {sid}")
            else:
                group_usage[group_key] = sid

    precedences = get_precedences(data)
    for before, after in precedences:
        if before not in assignments or after not in assignments:
            errors.append(
                f"Precedence references an unscheduled session: {before}, {after}"
            )
            continue
        if len(assignments[before]) != 1 or len(assignments[after]) != 1:
            continue
        first, second = assignments[before][0], assignments[after][0]
        if first["jour"] not in days or second["jour"] not in days:
            continue
        if not (
            isinstance(first["creneau"], int)
            and 0 <= first["creneau"] < slots_count
            and isinstance(second["creneau"], int)
            and 0 <= second["creneau"] < slots_count
        ):
            continue
        first_time = days.index(first["jour"]) * slots_count + first["creneau"]
        second_time = days.index(second["jour"]) * slots_count + second["creneau"]
        if first_time >= second_time:
            errors.append(f"Precedence violated: {before} must be before {after}")

    return errors, len(valid_assignments), len(precedences)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--instance", default=DATA_FILE)
    parser.add_argument("--output-dir", default=OUTPUT_DIR)
    parser.add_argument("--solution")
    args = parser.parse_args()
    solution_file = args.solution or os.path.join(
        args.output_dir, "repaired-solution.json"
    )
    with open(args.instance, "r", encoding="utf-8") as f:
        data = json.load(f)
    with open(solution_file, "r", encoding="utf-8") as f:
        solution = json.load(f)

    errors, scheduled_count, precedence_count = verify(data, solution)
    print("Total sessions:", len(data["seances"]))
    print("Scheduled sessions:", scheduled_count)
    print("Precedence constraints:", precedence_count)
    if errors:
        print("\nVERIFICATION FAILED")
        print("Number of errors:", len(errors))
        for error in errors:
            print("-", error)
        return 1
    else:
        print("\nVERIFICATION PASSED")
        print("All hard constraints are respected.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
