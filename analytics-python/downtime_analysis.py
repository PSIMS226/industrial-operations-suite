"""
downtime_analysis.py — Where is production time actually being lost?

WHAT IT DOES
Aggregates every downtime event by cause category and by machine, then
runs a Pareto analysis to identify the small number of causes responsible
for the majority of lost minutes.

WHY IT MATTERS
The Pareto principle holds hard in manufacturing: usually 2-3 failure
categories drive 80% of downtime. Fixing those first has far more impact
than spreading effort evenly. This script names them.

OUTPUT
  - Category breakdown, Pareto ranking, and per-machine table in terminal
  - output/downtime_analysis.png (2-panel: Pareto chart + machine bar chart)

RUN
  python downtime_analysis.py
"""

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from db import get_engine, check_connection, ensure_output_dir, apply_theme, THEME, OUTPUT_DIR

# Planned maintenance is expected downtime — it's tracked separately from
# the unplanned losses that actually hurt.
PLANNED_CATEGORIES = ["PLANNED_MAINTENANCE", "CHANGEOVER"]


def load_downtime(engine):
    """
    Pull every downtime event joined to its machine name.

    Ongoing events (end_time IS NULL) have no duration yet, so we estimate
    elapsed minutes to now — an in-progress outage still counts as lost time.
    """
    return pd.read_sql("""
        SELECT d.id,
               d.category,
               d.reason,
               d.root_cause,
               d.start_time,
               d.end_time,
               COALESCE(
                   d.duration_minutes,
                   EXTRACT(EPOCH FROM (NOW() - d.start_time)) / 60
               )::numeric AS duration_minutes,
               d.status,
               e.name           AS equipment_name,
               e.equipment_code,
               e.location
        FROM downtime_events d
        LEFT JOIN equipment e ON e.id = d.equipment_id
    """, engine)


def build_pareto(df):
    """
    Group by cause category, sort descending, add a running cumulative %.

    The cumulative column is what makes it a Pareto rather than a plain
    bar chart — it shows how few categories it takes to reach 80%.
    """
    pareto = (df.groupby("category", as_index=False)
                .agg(events=("id", "count"),
                     total_minutes=("duration_minutes", "sum"))
                .sort_values("total_minutes", ascending=False)
                .reset_index(drop=True))

    total = pareto["total_minutes"].sum()
    pareto["pct_of_total"] = (pareto["total_minutes"] / total * 100).round(1)
    pareto["cumulative_pct"] = pareto["pct_of_total"].cumsum().round(1)

    # Readable labels for the chart — UNPLANNED_BREAKDOWN -> Unplanned Breakdown
    pareto["label"] = pareto["category"].str.replace("_", " ").str.title()

    return pareto


def build_by_machine(df):
    """Total lost minutes and event count per machine, worst first."""
    return (df.groupby(["equipment_name", "equipment_code"], as_index=False)
              .agg(events=("id", "count"),
                   total_minutes=("duration_minutes", "sum"),
                   avg_minutes=("duration_minutes", "mean"))
              .sort_values("total_minutes", ascending=False)
              .reset_index(drop=True))


def print_report(df, pareto, by_machine):
    """Print the three views: totals, Pareto by cause, breakdown by machine."""

    total_min = df["duration_minutes"].sum()
    planned   = df[df["category"].isin(PLANNED_CATEGORIES)]["duration_minutes"].sum()
    unplanned = total_min - planned
    ongoing   = df[df["end_time"].isna()]

    print("\n" + "=" * 78)
    print("  DOWNTIME ANALYSIS")
    print("=" * 78)

    print(f"\n  Total events logged:      {len(df)}")
    print(f"  Total downtime:           {total_min:,.0f} minutes ({total_min/60:,.1f} hours)")
    print(f"  Planned (maint/changeover): {planned:,.0f} min ({planned/total_min*100:.1f}%)")
    print(f"  Unplanned (losses):         {unplanned:,.0f} min ({unplanned/total_min*100:.1f}%)")
    print(f"  Currently ongoing:        {len(ongoing)} event(s)")

    # ── Pareto by cause ──────────────────────────────────────
    print("\n" + "-" * 78)
    print("  PARETO — LOST TIME BY CAUSE CATEGORY")
    print("-" * 78)
    print(f"{'CAUSE':<28}{'EVENTS':>7}{'MINUTES':>10}{'% TOTAL':>9}{'CUMULATIVE':>12}")
    print("-" * 78)

    for _, row in pareto.iterrows():
        print(f"{row['label'][:27]:<28}{int(row['events']):>7}{row['total_minutes']:>10,.0f}"
              f"{row['pct_of_total']:>8.1f}%{row['cumulative_pct']:>11.1f}%")

    # The vital few: categories needed to cross 80% of all lost time
    vital_few = pareto[pareto["cumulative_pct"] <= 80]
    if vital_few.empty:                       # first category alone exceeds 80%
        vital_few = pareto.head(1)

    print("-" * 78)
    print(f"\n  THE VITAL FEW — {len(vital_few)} of {len(pareto)} categories drive "
          f"{vital_few['pct_of_total'].sum():.0f}% of all downtime:")
    for _, row in vital_few.iterrows():
        print(f"    * {row['label']} — {row['total_minutes']:,.0f} min "
              f"across {int(row['events'])} event(s)")

    # ── By machine ───────────────────────────────────────────
    print("\n" + "-" * 78)
    print("  LOST TIME BY MACHINE")
    print("-" * 78)
    print(f"{'EQUIPMENT':<24}{'CODE':<10}{'EVENTS':>7}{'TOTAL MIN':>11}{'AVG MIN':>10}")
    print("-" * 78)

    for _, row in by_machine.iterrows():
        name = row["equipment_name"] if pd.notna(row["equipment_name"]) else "(unassigned)"
        code = row["equipment_code"] if pd.notna(row["equipment_code"]) else "-"
        print(f"{str(name)[:23]:<24}{str(code)[:9]:<10}{int(row['events']):>7}"
              f"{row['total_minutes']:>11,.0f}{row['avg_minutes']:>10,.0f}")

    print("-" * 78)

    # ── Root causes worth acting on ──────────────────────────
    root_causes = df[df["root_cause"].notna() & (df["root_cause"] != "")]
    if not root_causes.empty:
        print("\n  DOCUMENTED ROOT CAUSES:")
        for _, row in root_causes.iterrows():
            machine = row["equipment_name"] if pd.notna(row["equipment_name"]) else "unknown"
            print(f"    * [{machine}] {row['root_cause']}")

    if not ongoing.empty:
        print("\n  ONGOING — NOT YET RESOLVED:")
        for _, row in ongoing.iterrows():
            machine = row["equipment_name"] if pd.notna(row["equipment_name"]) else "unknown"
            print(f"    * {machine}: {row['reason']} "
                  f"({row['duration_minutes']:,.0f} min and counting)")

    print()


def save_chart(pareto, by_machine):
    """Two-panel figure: Pareto chart on the left, machine ranking on the right."""

    ensure_output_dir()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))

    # ── Panel 1: Pareto (bars = minutes, line = cumulative %) ──
    x = range(len(pareto))
    ax1.bar(x, pareto["total_minutes"], color=THEME["accent"], width=0.6)
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(pareto["label"], rotation=35, ha="right", fontsize=8)
    ax1.set_ylabel("Downtime (minutes)")
    ax1.set_title("Pareto — Lost Time by Cause", fontsize=12, fontweight="bold", pad=12)

    # Twin axis shares the x but has its own 0-100% scale
    ax1b = ax1.twinx()
    ax1b.plot(x, pareto["cumulative_pct"], color=THEME["danger"],
              marker="o", linewidth=2, markersize=5)
    ax1b.axhline(80, color=THEME["success"], linestyle="--", linewidth=1, alpha=0.8)
    ax1b.set_ylim(0, 105)
    ax1b.set_ylabel("Cumulative %", color=THEME["text"])
    ax1b.tick_params(colors=THEME["text"], labelsize=9)
    ax1b.grid(False)
    for spine in ax1b.spines.values():
        spine.set_color(THEME["muted"])

    # ── Panel 2: minutes lost per machine ──────────────────────
    machines = by_machine.iloc[::-1]      # reverse for horizontal bars
    names = [n if pd.notna(n) else "(unassigned)" for n in machines["equipment_name"]]
    bars = ax2.barh(names, machines["total_minutes"], color=THEME["accent2"], height=0.6)

    for bar, mins in zip(bars, machines["total_minutes"]):
        ax2.text(bar.get_width() + machines["total_minutes"].max() * 0.02,
                 bar.get_y() + bar.get_height() / 2,
                 f"{mins:,.0f}",
                 va="center", color=THEME["text"], fontsize=9)

    ax2.set_xlabel("Downtime (minutes)")
    ax2.set_title("Lost Time by Machine", fontsize=12, fontweight="bold", pad=12)
    ax2.set_xlim(0, machines["total_minutes"].max() * 1.15)

    apply_theme(fig, [ax1, ax2])
    fig.tight_layout()

    path = f"{OUTPUT_DIR}/downtime_analysis.png"
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"  Chart saved: {path}\n")


def main():
    engine = get_engine()
    check_connection(engine)

    df = load_downtime(engine)

    if df.empty:
        print("\n[WARN] No downtime events found. Load sample_data.sql first.\n")
        return

    df["duration_minutes"] = pd.to_numeric(df["duration_minutes"], errors="coerce").fillna(0)

    pareto     = build_pareto(df)
    by_machine = build_by_machine(df)

    print_report(df, pareto, by_machine)
    save_chart(pareto, by_machine)


if __name__ == "__main__":
    main()
