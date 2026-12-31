import json, random
import os, random

def generate(n_promos=4, seed=42):
    rng = random.Random(seed)
    k = max(1, n_promos // 4)
    rooms = ([{"id": f"AMPHI-{i+1}", "type": "amphi", "capacite": 150} for i in range(2*k)]
           + [{"id": f"TD-{i+1}", "type": "salle_td", "capacite": 40} for i in range(3*k)]
           + [{"id": f"LAB-{i+1}", "type": "laboratoire", "capacite": 24} for i in range(3*k)])
    teachers = []
    for i in range(14*k):
        slots = rng.sample([[d, t] for d in range(5) for t in range(5)], 3)
        teachers.append({
            "id": f"ENS{i+1:02d}",
            "indisponibilites": slots,
            "preferences": {"eviter_dernier_creneau": i % 3 == 0},
        })
    load = {t["id"]: 0 for t in teachers}

    def teacher():
        tid = min(load, key=lambda t: (load[t], rng.random()))
        load[tid] += 1
        return tid

    groups, sessions, prec = [], [], []
    for p in range(1, n_promos + 1):
        P, g1, g2 = f"P{p}", f"P{p}-G1", f"P{p}-G2"
        groups += [{"id": P, "effectif": 48, "parent": None},
                   {"id": g1, "effectif": 24, "parent": P},
                   {"id": g2, "effectif": 24, "parent": P}]

        def add(mod, typ, grp, ens, suffix=""):
            sid = f"{P}-{mod}-{typ}{suffix}"
            sessions.append({"id": sid, "module": f"{P}-{mod}", "type": typ,
                             "groupes": [grp], "enseignant": ens, "duree": 1,
                             "type_salle": {
                                 "CM": "amphi",
                                 "TD": "salle_td",
                                 "TP": "laboratoire",
                             }[typ]})
            return sid

        for m in range(1, 7):                      # 6 modules par promotion
            mod = f"M{m}"
            ens = teacher()
            cm = add(mod, "CM", P, ens)
            if m <= 4:                             # TP
                for g, s in ((g1, "-G1"), (g2, "-G2")):
                    add(mod, "TP", g, ens, s)
            if m >= 4:                             # TD
                for g, s in ((g1, "-G1"), (g2, "-G2")):
                    add(mod, "TD", g, ens, s)
            if m == 1:
                prec.append({"avant": cm, "apres": f"{P}-{mod}-TP-G1"})
    return {"jours": ["dim", "lun", "mar", "mer", "jeu"], "creneaux_par_jour": 5,
            "salles": rooms, "groupes": groups, "enseignants": teachers,
            "seances": sessions, "precedences": prec}

if __name__ == "__main__":
    instance_file = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "data",
        "instance-grande.json",
    )
    with open(instance_file, "w", encoding="utf-8") as f:
        json.dump(generate(), f, indent=2)
