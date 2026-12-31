# University Timetable Planner

A Python timetable scheduling system for a university department. It uses
Google OR-Tools CP-SAT to assign sessions to days, time slots, and suitable
rooms while enforcing teacher, group, room, and precedence constraints.

The system can:

- Generate a complete timetable from a JSON instance.
- Respect room type and capacity requirements.
- Prevent teacher and group conflicts.
- Respect teacher unavailability.
- Enforce session precedence constraints.
- Repair an existing timetable with minimal session moves.
- Optimize common scheduling preferences, such as holes, last slots, and
  placing the same module on the same day.
- Verify the repaired schedule against the instance constraints.

## Project structure

```text
timetable-planner/
├── data/
│   └── instance-departement.json
├── output/
│   ├── solution.json
│   ├── repaired-solution.json
│   └── repaired-timetable.html
├── templates/
│   └── timetable.html
├── model.py
├── repair.py
├── verify.py
└── README.md
```

## Requirements

- Python 3
- Google OR-Tools

Install the dependency:

```powershell
python -m pip install ortools
```


## Generate a timetable

Run the main solver:

```powershell
python model.py
```

The command reads `data/instance-departement.json` and writes the generated
schedule to `output/solution.json`.

## Repair a timetable

Use the repair workflow after changing constraints such as teacher
unavailability. Keep the existing `output/solution.json` as the baseline:

```powershell
python repair.py
```

The repair process is performed in two stages:

1. Minimize the number of moved sessions.
2. Optimize scheduling preferences while preserving that minimum move count.

The repaired schedule is written to `output/repaired-solution.json`.


## Verify a repaired timetable

Run:

```powershell
python verify.py
```

The verifier checks `output/repaired-solution.json` and reports whether:

- Every session is scheduled exactly once.
- Session IDs and rooms are valid.
- Room types and capacities are suitable.
- Teachers and groups have no conflicts.
- Teacher unavailability is respected.
- Precedence constraints are respected.

## Input format

`data/instance-departement.json` contains the scheduling instance:

- `jours`: available weekdays.
- `creneaux_par_jour`: number of time slots per day.
- `salles`: room IDs, types, and capacities.
- `groupes`: groups and subgroups.
- `enseignants`: teachers and their unavailable day/slot pairs.
- `seances`: sessions, with module, teacher, groups, duration, type, and
  required room type.
- `precedences`: ordering constraints between sessions.

## Output format

Each entry in `output/solution.json` or
`output/repaired-solution.json` has this structure:

```json
{
  "seance": "MAE-CM",
  "jour": "dim",
  "creneau": 0,
  "salle": "AMPHI-1"
}
```

- `seance`: session ID.
- `jour`: day name from the input instance.
- `creneau`: zero-based time-slot index.
- `salle`: assigned room ID.

## For the large instance, the commands are:

python model.py --instance data/instance-grande.json --output-dir output/g

python repair.py --instance data/instance-grande.json --output-dir output/g

python verify.py --instance data/instance-grande.json --output-dir output/g

## HTML and large instance

`model.py` and `repair.py` generate HTML timetables automatically
(`generate_html.py`).

```powershell
python generate_instance.py
python model.py --instance data/instance-grande.json --output-dir output/g
python repair.py --instance data/instance-grande.json --output-dir output/g
python verify.py --instance data/instance-grande.json --output-dir output/g
```

Use `python verify.py --solution output/solution.json` to check the initial
timetable.

##  Use of AI and sources
We used two AI assistants.
•	Claude (Anthropic) revised it with us. It analysed the code, reported errors .
•	A second coding assistant, Copilot.
External source: the Google OR-Tools CP-SAT library.

