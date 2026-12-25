
import json

DATA_FILE = "data/instance-departement.json"
SOLUTION_FILE = "output/repaired-solution.json"

with open(DATA_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

with open(SOLUTION_FILE, "r", encoding="utf-8") as f:
    solution = json.load(f)

days = data["jours"]
slots_count = data["creneaux_par_jour"]
sessions = data["seances"]
rooms = data["salles"]
groups = data["groupes"]
teachers = data["enseignants"]

session_by_id = {s["id"]: s for s in sessions}
room_by_id = {r["id"]: r for r in rooms}
teacher_by_id = {
    t.get("id", t.get("nom")): t for t in teachers
}

errors = []
assignments = {}

def attended_groups(group_ids):
    result = set()

    for gid in group_ids:
        group = next(
            (g for g in groups if g["id"] == gid),
            None
        )

        if group is None:
            errors.append(f"Unknown group: {gid}")
            continue

        children = [
            g["id"] for g in groups
            if g.get("parent") == gid
        ]

        if children:
            result.update(children)
        else:
            result.add(gid)

    return result


def get_precedences():
    result = []

    for item in data.get("precedences", []):
        if isinstance(item, dict):
            before = item.get(
                "avant", item.get("seance_avant")
            )
            after = item.get(
                "apres", item.get("seance_apres")
            )
            result.append((before, after))
        else:
            result.append((item[0], item[1]))

    return result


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
    day = item.get("jour")
    slot = item.get("creneau")
    room_id = item.get("salle")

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
expected_types = {
    "CM": "amphi",
    "TD": "salle_td",
    "TP": "laboratoire"
}

session_type = session["type"].strip().upper()
room_type = room["type"].strip().lower()

expected_type = expected_types.get(
    session_type, session_type.lower()
)

if room_type != expected_type:
    errors.append(
        f"Wrong room type for {sid}: {room_id}"
    )

    if room["type"] != expected_type:
        errors.append(
            f"Wrong room type for {sid}: {room_id}"
        )

    members = attended_groups(session["groupes"])

    student_count = sum(
        g["effectif"]
        for g in groups
        if g["id"] in members
    )

    if room["capacite"] < student_count:
        errors.append(
            f"Insufficient room capacity for {sid}: {room_id}"
        )

    teacher_id = session["enseignant"]
    teacher = teacher_by_id.get(teacher_id)

    if teacher is None:
        errors.append(f"Unknown teacher for {sid}: {teacher_id}")
    else:
        if [days.index(day), slot] in teacher.get(
            "indisponibilites", []
        ):
            errors.append(
                f"Teacher unavailable for {sid}: {teacher_id}"
            )


room_usage = {}

for item in valid_assignments:
    key = (
        item["jour"],
        item["creneau"],
        item["salle"]
    )

    if key in room_usage:
        errors.append(
            f"Room conflict: {room_usage[key]} and {item['seance']}"
        )
    else:
        room_usage[key] = item["seance"]


teacher_usage = {}
group_usage = {}

for item in valid_assignments:
    sid = item["seance"]
    session = session_by_id[sid]
    key = (item["jour"], item["creneau"])

    teacher_id = session["enseignant"]
    teacher_key = (teacher_id, key)

    if teacher_key in teacher_usage:
        errors.append(
            f"Teacher conflict: {teacher_usage[teacher_key]} and {sid}"
        )
    else:
        teacher_usage[teacher_key] = sid

    for gid in attended_groups(session["groupes"]):
        group_key = (gid, key)

        if group_key in group_usage:
            errors.append(
                f"Group conflict: {group_usage[group_key]} and {sid}"
            )
        else:
            group_usage[group_key] = sid


for before, after in get_precedences():
    if before not in assignments or after not in assignments:
        errors.append(
            f"Precedence references an unscheduled session: {before}, {after}"
        )
        continue

    if len(assignments[before]) != 1 or len(assignments[after]) != 1:
        continue

    first = assignments[before][0]
    second = assignments[after][0]

    first_time = (
        days.index(first["jour"]) * slots_count
        + first["creneau"]
    )

    second_time = (
        days.index(second["jour"]) * slots_count
        + second["creneau"]
    )

    if first_time >= second_time:
        errors.append(
            f"Precedence violated: {before} must be before {after}"
        )


print("Total sessions:", len(sessions))
print("Scheduled sessions:", len(valid_assignments))
print("Precedence constraints:", len(get_precedences()))

if errors:
    print("\nVERIFICATION FAILED")
    print("Number of errors:", len(errors))

    for error in errors:
        print("-", error)
else:
    print("\nVERIFICATION PASSED")
    print("All hard constraints are respected.")
