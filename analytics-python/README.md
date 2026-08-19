# Python Analytics

Three analysis scripts that read the same PostgreSQL database the Spring
Boot API uses. Each prints a report to the terminal and saves a chart to
`output/`.

The React dashboard answers *what is happening right now*. These scripts
answer *what patterns are in the history and what should we do about it*.

---

## Scripts

| Script | What it answers |
|---|---|
| `predictive_maintenance.py` | Which machines are most likely to fail next? |
| `downtime_analysis.py` | Which failure causes drive the most lost time? |
| `production_kpi_analysis.py` | Where are we losing OEE — availability, speed, or quality? |
| `run_all.py` | Runs all three in sequence |

---

## Setup

### 1. Install dependencies

```bash
cd analytics-python
pip install -r requirements.txt
```

### 2. Set your database password

The scripts read the password from an environment variable so no secret
is committed to the repo.

**Windows (PowerShell):**
```powershell
$env:DB_PASSWORD="your_password"
```

**Mac / Linux:**
```bash
export DB_PASSWORD="your_password"
```

This only lasts for the current terminal session — set it again in a new
terminal, or add it to your shell profile to make it permanent.

### 3. Run

```bash
python run_all.py
```

Or run one at a time:

```bash
python predictive_maintenance.py
python downtime_analysis.py
python production_kpi_analysis.py
```

Charts land in `analytics-python/output/`.

**Note:** PostgreSQL must be running. The Spring Boot app does *not* need
to be running — these scripts talk to the database directly.

---

## What Each Script Does

### predictive_maintenance.py

Scores every machine 0–100 on failure risk using four weighted factors:

| Factor | Weight |
|---|---|
| Unplanned breakdown frequency | 35 |
| Total downtime minutes | 25 |
| Days past scheduled maintenance | 25 |
| Open corrective/emergency work orders | 15 |

Each factor is normalized against the worst performer in the fleet, so
the score answers "which of *my* machines needs attention most" rather
than comparing against an industry absolute. Machines already `OFFLINE`
are pinned to 100.

Output: ranked table with the specific drivers behind each score, plus a
color-coded horizontal bar chart.

### downtime_analysis.py

Runs a **Pareto analysis** on downtime causes — the manufacturing
principle that a small number of causes drive most of the lost time. The
script identifies the "vital few" categories that cross 80% cumulative.

Also separates planned downtime (maintenance, changeovers — expected)
from unplanned (breakdowns, material shortages — actual losses), and
estimates elapsed time for events that are still ongoing.

Output: category Pareto, per-machine ranking, documented root causes,
and a two-panel chart.

### production_kpi_analysis.py

Analyzes production runs against the OEE standard:

```
OEE = Availability × Performance × Quality
```

Benchmarks used are the industry-standard bands: 85%+ world class,
65–85% typical, below 65% needs improvement.

The most useful thing it does is identify **which of the three components
is the weakest link**, because the fix is completely different for each:

- Low availability → downtime problem → maintenance and changeovers
- Low performance → speed problem → cycle times and minor stops
- Low quality → scrap problem → process control and tooling

Also compares shifts against each other, which surfaces training and
staffing gaps that machine-level analysis misses.

Output: overall KPIs, shift comparison, machine ranking, flagged
underperforming runs, and a three-panel chart.

---

## Sample Output

Running against the seeded sample data:

```
  PREDICTIVE MAINTENANCE — EQUIPMENT RISK RANKING
RANK EQUIPMENT             CODE        SCORE  LEVEL   DRIVERS
1    Cooling Pump P3       EQ-005      100.0  HIGH    CURRENTLY OFFLINE, 1 breakdown(s), 150 min lost
2    Robotic Welder R1     EQ-004       57.5  MEDIUM  1 breakdown(s), 45 min lost, 1 open WO
3    Packaging Line B      EQ-006       43.3  MEDIUM  1 breakdown(s), 50 min lost
```

```
  PERFORMANCE BY SHIFT
SHIFT         RUNS   AVG OEE   PRODUCED  DEFECTS  UNPLND DT
DAY              4     89.3%      1,673       26        45 m
EVENING          1     76.1%        175        4        50 m
NIGHT            1     62.0%        410       28        60 m

  Shift gap: DAY outperforms NIGHT by 27.3 OEE points.
```

---

## Troubleshooting

**`Could not connect to the database`**
PostgreSQL isn't running, or `DB_PASSWORD` isn't set in this terminal.

**`No equipment rows found`**
Sample data hasn't been loaded. Run `database/sample_data.sql` in pgAdmin.

**`ModuleNotFoundError: No module named 'psycopg2'`**
Run `pip install -r requirements.txt`. On some systems you may need
`pip install psycopg2-binary` specifically.
