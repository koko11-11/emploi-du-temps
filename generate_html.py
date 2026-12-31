import json
import os

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_FILE = os.path.join(PROJECT_DIR, "templates", "timetable.html")


def generate_html(data, solution, output_file):
    with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
        template = f.read()
    marker = "__TIMETABLE_DATA__"
    if marker not in template:
        raise ValueError(f"Template marker not found: {marker}")

    session_by_id = {session["id"]: session for session in data["seances"]}
    sessions = []
    for assignment in solution:
        session = session_by_id[assignment["seance"]]
        sessions.append({
            "id": session["id"],
            "module": session.get("module", session["id"]),
            "type": session["type"],
            "groups": session["groupes"],
            "teacher": session["enseignant"],
            "day": assignment["jour"],
            "slot": assignment["creneau"],
            "room": assignment["salle"],
        })

    payload = json.dumps({
        "days": data["jours"],
        "slotsPerDay": data["creneaux_par_jour"],
        "groups": [
            {"id": group["id"], "parent": group.get("parent")}
            for group in data["groupes"]
        ],
        "teachers": [
            {"id": teacher.get("id", teacher.get("nom"))}
            for teacher in data["enseignants"]
        ],
        "sessions": sessions,
    }, ensure_ascii=False).replace("<", "\\u003c")
    os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(template.replace(marker, payload))
    return output_file
