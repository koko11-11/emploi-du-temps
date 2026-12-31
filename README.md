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
│   ├── timetable.html
│   ├── repaired-solution.json
│   └── repaired-timetable.html
├── templates/
│   └── timetable.html
├── generate_html.py
├── generate_instance.py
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

Run all commands from the project directory:

```powershell
cd D:\informatique\master2\python\timetable-planner
```

## Generate a timetable

Run the main solver with the default instance and output directory:

```powershell
python model.py
```

It reads `data/instance-departement.json` and writes `output/solution.json` and
`output/timetable.html`. To use another instance and keep its results separate:

```powershell
python model.py --instance data\instance-grande.json --output-dir output\grande
```

The supplied generator creates the large instance:

```powershell
python generate_instance.py
```

## Repair a timetable

Use the repair workflow after changing constraints such as teacher
unavailability. Keep the matching `solution.json` in the output directory as
the baseline:

```powershell
python repair.py
```

For a separate instance:

```powershell
python repair.py --instance data\instance-grande.json --output-dir output\grande
```

The repair process is performed in two stages:

1. Minimize the number of moved sessions.
2. Optimize scheduling preferences while preserving the best move count found.

The repaired schedule and its HTML timetable are written to
`repaired-solution.json` and `repaired-timetable.html` in the selected output
directory.

> Do not run `model.py` after changing constraints before running `repair.py`
> if you need to preserve the original schedule as the repair baseline.
> `model.py` replaces `output/solution.json` with a new schedule.

## Verify a repaired timetable

Run with the default instance and repaired solution:

```powershell
python verify.py
```

To select another instance, output directory, or solution file:

```powershell
python verify.py --instance data\instance-grande.json --output-dir output\grande
python verify.py --instance data\instance-grande.json --solution output\grande\solution.json
```

The verifier checks the selected solution and reports whether:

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
- `enseignants`: teachers, unavailable day/slot pairs, and optional
  `preferences`, such as `{"eviter_dernier_creneau": true}`.
- `seances`: sessions, with module, teacher, groups, duration, type, and
  required room type in `type_salle`.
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

The HTML template at `templates/timetable.html` is used to automatically
generate a selectable timetable by group and teacher after each successful
solve or repair.

## Technologies

- Python
- Google OR-Tools CP-SAT
- JSON
- HTML, CSS, and JavaScript
