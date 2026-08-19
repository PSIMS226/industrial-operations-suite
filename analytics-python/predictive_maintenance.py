"""
predictive_maintenance.py — Equipment failure risk scoring.

WHAT IT DOES
Reads equipment, downtime, and work order history from PostgreSQL and
assigns each machine a risk score from 0-100. Machines that break down
often, are overdue for service, or have a pile of open corrective work
orders score high and get flagged for proactive maintenance.

WHY IT MATTERS
Reactive maintenance (fix it after it breaks) is the most expensive way
to run a plant. This is the analysis that turns raw event logs into a
ranked "service these first" list.

OUTPUT
  - Ranked risk table printed to the terminal
  - output/predictive_maintenance.png (horizontal bar chart)

RUN
  python predictive_maintenance.py
"""

import pandas as pd
import matplotlib
matplotlib.use("Agg")          # render to file, no GUI window needed
import matplotlib.pyplot as plt

from db import get_engine, check_connection, ensure_output_dir, apply_theme, THEME, OUTPUT_DIR

# ── Risk model weights ───────────────────────────────────────
# Each factor contributes up to this many points toward a 100-point score.
# Tuning these is how you'd adapt the model to a specific plant's priorities.
W_BREAKDOWN_FREQ   = 35   # how often it goes down unexpectedly
W_DOWNTIME_MINUTES = 25   # how much total time is lost when it does
W_MAINT_OVERDUE    = 25   # how far past its service interval it is
W_OPEN_WORK_ORDERS = 15   # unresolved corrective/emergency work orders

# Thresholds for the printed risk label
HIGH_RISK_CUTOFF   = 60
MEDIUM_RISK_CUTOFF = 30


def load_data(engine):
    """
    Pull the three tables this analysis needs.

    We aggregate in SQL where it's cheap (counts and sums) and do the
    scoring math in pandas where it's easier to read and tune.
    """

    # One row per machine with its maintenance schedule
    equipment = pd.read_sql("""
        SELECT id,
               name,
               equipment_code,
               type,
               location,
               status,
               last_maintenance_date,
               next_maintenance_due,
               maintenance_interval_days
        FROM equipment
    """, engine)

    # Unplanned breakdowns only — planned maintenance isn't a failure signal
    downtime = pd.read_sql("""
        SELECT equipment_id,
               COUNT(*)                              AS breakdown_count,
               COALESCE(SUM(duration_minutes), 0)    AS total_downtime_minutes
        FROM downtime_events
        WHERE category IN ('UNPLANNED_BREAKDOWN', 'UTILITY_FAILURE', 'PROCESS_ISSUE')
        GROUP BY equipment_id
    """, engine)

    # Corrective + emergency work still sitting open is a live warning sign
    work_orders = pd.read_sql("""
        SELECT equipment_id,
               COUNT(*) AS open_corrective_wos
        FROM work_orders
        WHERE status IN ('OPEN', 'IN_PROGRESS', 'ON_HOLD')
          AND type   IN ('CORRECTIVE', 'EMERGENCY')
        GROUP BY equipment_id
    """, engine)

    return equipment, downtime, work_orders


def build_risk_table(equipment, downtime, work_orders):
    """
    Merge the three datasets and compute a 0-100 risk score per machine.

    Each factor is normalized against the worst performer in the fleet,
    so the score is relative: "which of MY machines needs attention most",
    not an absolute industry benchmark.
    """

    # Left join keeps machines with zero breakdowns (they're the good ones)
    df = (equipment
          .merge(downtime,    left_on="id", right_on="equipment_id", how="left")
          .merge(work_orders, left_on="id", right_on="equipment_id", how="left"))

    # Machines with no history get 0, not NaN
    df["breakdown_count"]        = df["breakdown_count"].fillna(0)
    df["total_downtime_minutes"] = df["total_downtime_minutes"].fillna(0)
    df["open_corrective_wos"]    = df["open_corrective_wos"].fillna(0)

    # ── Days overdue for scheduled maintenance ───────────────
    # Negative means it's not due yet; we clip those to 0 so being early
    # doesn't earn negative risk.
    today = pd.Timestamp.now().normalize()
    df["next_maintenance_due"] = pd.to_datetime(df["next_maintenance_due"])
    df["days_overdue"] = (today - df["next_maintenance_due"]).dt.days.clip(lower=0).fillna(0)

    def normalize(series):
        """Scale a column to 0-1 against its own max. Guards divide-by-zero."""
        top = series.max()
        return series / top if top and top > 0 else series * 0

    # ── Weighted risk score ──────────────────────────────────
    df["risk_score"] = (
        normalize(df["breakdown_count"])        * W_BREAKDOWN_FREQ +
        normalize(df["total_downtime_minutes"]) * W_DOWNTIME_MINUTES +
        normalize(df["days_overdue"])           * W_MAINT_OVERDUE +
        normalize(df["open_corrective_wos"])    * W_OPEN_WORK_ORDERS
    ).round(1)

    # A machine already OFFLINE is by definition the top priority
    df.loc[df["status"] == "OFFLINE", "risk_score"] = 100.0

    def label(score):
        if score >= HIGH_RISK_CUTOFF:
            return "HIGH"
        if score >= MEDIUM_RISK_CUTOFF:
            return "MEDIUM"
        return "LOW"

    df["risk_level"] = df["risk_score"].apply(label)

    return df.sort_values("risk_score", ascending=False).reset_index(drop=True)


def print_report(df):
    """Print a readable ranked table plus a short recommendation list."""

    print("\n" + "=" * 78)
    print("  PREDICTIVE MAINTENANCE — EQUIPMENT RISK RANKING")
    print("=" * 78)

    header = f"{'RANK':<5}{'EQUIPMENT':<22}{'CODE':<10}{'SCORE':>7}  {'LEVEL':<8}{'DRIVERS'}"
    print(header)
    print("-" * 78)

    for i, row in df.iterrows():
        # Build a short human explanation of WHY it scored what it did
        drivers = []
        if row["breakdown_count"] > 0:
            drivers.append(f"{int(row['breakdown_count'])} breakdown(s)")
        if row["total_downtime_minutes"] > 0:
            drivers.append(f"{int(row['total_downtime_minutes'])} min lost")
        if row["days_overdue"] > 0:
            drivers.append(f"{int(row['days_overdue'])}d overdue")
        if row["open_corrective_wos"] > 0:
            drivers.append(f"{int(row['open_corrective_wos'])} open WO")
        if row["status"] == "OFFLINE":
            drivers.insert(0, "CURRENTLY OFFLINE")

        driver_text = ", ".join(drivers) if drivers else "no issues on record"

        print(f"{i + 1:<5}{row['name'][:21]:<22}{str(row['equipment_code'])[:9]:<10}"
              f"{row['risk_score']:>7.1f}  {row['risk_level']:<8}{driver_text}")

    print("-" * 78)

    # ── Actionable summary ───────────────────────────────────
    high = df[df["risk_level"] == "HIGH"]
    med  = df[df["risk_level"] == "MEDIUM"]

    print(f"\n  Fleet size:      {len(df)} machines")
    print(f"  High risk:       {len(high)}")
    print(f"  Medium risk:     {len(med)}")
    print(f"  Low risk:        {len(df) - len(high) - len(med)}")

    if not high.empty:
        print("\n  RECOMMENDED ACTION — schedule these first:")
        for _, row in high.iterrows():
            print(f"    * {row['name']} ({row['equipment_code']}) "
                  f"in {row['location']} — score {row['risk_score']:.1f}")
    else:
        print("\n  No machines currently in the high-risk band.")

    print()


def save_chart(df):
    """Horizontal bar chart, colored by risk level, saved as a PNG."""

    ensure_output_dir()

    # Reverse so the highest risk sits at the top of a horizontal chart
    plot_df = df.iloc[::-1]

    colors = plot_df["risk_level"].map({
        "HIGH":   THEME["danger"],
        "MEDIUM": THEME["accent2"],
        "LOW":    THEME["success"],
    })

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.barh(plot_df["name"], plot_df["risk_score"], color=colors, height=0.65)

    # Print the numeric score at the end of each bar
    for bar, score in zip(bars, plot_df["risk_score"]):
        ax.text(bar.get_width() + 1.5,
                bar.get_y() + bar.get_height() / 2,
                f"{score:.0f}",
                va="center", color=THEME["text"], fontsize=9, fontweight="bold")

    ax.set_xlim(0, 108)
    ax.set_xlabel("Risk Score (0-100)")
    ax.set_title("Predictive Maintenance — Equipment Failure Risk", fontsize=13, fontweight="bold", pad=14)

    # Threshold markers so a viewer sees where the bands start
    ax.axvline(MEDIUM_RISK_CUTOFF, color=THEME["accent2"], linestyle=":", linewidth=1, alpha=0.7)
    ax.axvline(HIGH_RISK_CUTOFF,   color=THEME["danger"],  linestyle=":", linewidth=1, alpha=0.7)

    apply_theme(fig, [ax])
    fig.tight_layout()

    path = f"{OUTPUT_DIR}/predictive_maintenance.png"
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"  Chart saved: {path}\n")


def main():
    engine = get_engine()
    check_connection(engine)

    equipment, downtime, work_orders = load_data(engine)

    if equipment.empty:
        print("\n[WARN] No equipment rows found. Load sample_data.sql first.\n")
        return

    risk = build_risk_table(equipment, downtime, work_orders)
    print_report(risk)
    save_chart(risk)


if __name__ == "__main__":
    main()
