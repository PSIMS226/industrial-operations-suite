"""
production_kpi_analysis.py — OEE performance and shift comparison.

WHAT IT DOES
Analyzes every production run against the OEE standard:

    OEE = Availability x Performance x Quality

Then breaks results down by shift, by machine, and by product to answer
the question every plant manager asks: where exactly are we losing
effectiveness, and is it a people problem, a machine problem, or a
quality problem?

BENCHMARKS USED (standard manufacturing thresholds)
    85%+   world class
    65-85% typical
    <65%   needs improvement

OUTPUT
  - OEE summary, shift comparison, machine ranking in terminal
  - output/production_kpi_analysis.png (3-panel figure)

RUN
  python production_kpi_analysis.py
"""

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from db import get_engine, check_connection, ensure_output_dir, apply_theme, THEME, OUTPUT_DIR

WORLD_CLASS_OEE = 0.85
TYPICAL_OEE     = 0.65


def load_production(engine):
    """Pull every production log joined to the machine that ran it."""
    return pd.read_sql("""
        SELECT p.id,
               p.product_name,
               p.product_code,
               p.shift_name,
               p.operator_name,
               p.period_start,
               p.period_end,
               p.target_units,
               p.produced_units,
               p.defective_units,
               p.scrap_units,
               p.planned_downtime_minutes,
               p.unplanned_downtime_minutes,
               p.availability,
               p.performance,
               p.quality,
               p.oee,
               e.name           AS equipment_name,
               e.equipment_code
        FROM production_logs p
        LEFT JOIN equipment e ON e.id = p.equipment_id
        ORDER BY p.period_start
    """, engine)


def enrich(df):
    """Add the derived columns the report and charts need."""

    numeric_cols = ["target_units", "produced_units", "defective_units", "scrap_units",
                    "planned_downtime_minutes", "unplanned_downtime_minutes",
                    "availability", "performance", "quality", "oee"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["period_start"] = pd.to_datetime(df["period_start"])

    # Attainment: did the run hit its target unit count?
    df["attainment"] = np.where(df["target_units"] > 0,
                                df["produced_units"] / df["target_units"],
                                0)

    # Defect rate as a share of what was actually produced
    df["defect_rate"] = np.where(df["produced_units"] > 0,
                                 df["defective_units"] / df["produced_units"],
                                 0)

    # Good units = produced minus everything rejected
    df["good_units"] = df["produced_units"] - df["defective_units"] - df["scrap_units"]

    # Short label used on the x-axis of the trend chart
    df["run_label"] = (df["period_start"].dt.strftime("%m/%d") + "\n" + df["shift_name"])

    return df


def oee_band(value):
    """Map an OEE decimal to its benchmark band."""
    if value >= WORLD_CLASS_OEE:
        return "WORLD CLASS"
    if value >= TYPICAL_OEE:
        return "TYPICAL"
    return "NEEDS WORK"


def print_report(df):
    """Print overall KPIs, then break performance down three ways."""

    print("\n" + "=" * 78)
    print("  PRODUCTION KPI ANALYSIS — OEE PERFORMANCE")
    print("=" * 78)

    # ── Overall ──────────────────────────────────────────────
    avg_oee   = df["oee"].mean()
    avg_avail = df["availability"].mean()
    avg_perf  = df["performance"].mean()
    avg_qual  = df["quality"].mean()

    total_target   = df["target_units"].sum()
    total_produced = df["produced_units"].sum()
    total_defects  = df["defective_units"].sum()
    total_good     = df["good_units"].sum()

    print(f"\n  Production runs analyzed:  {len(df)}")
    print(f"  Date range:                {df['period_start'].min():%Y-%m-%d} "
          f"to {df['period_start'].max():%Y-%m-%d}")

    print(f"\n  {'OVERALL OEE':<24}{avg_oee*100:>6.1f}%   [{oee_band(avg_oee)}]")
    print(f"  {'  Availability':<24}{avg_avail*100:>6.1f}%")
    print(f"  {'  Performance':<24}{avg_perf*100:>6.1f}%")
    print(f"  {'  Quality':<24}{avg_qual*100:>6.1f}%")

    print(f"\n  {'Target units':<24}{total_target:>8,.0f}")
    print(f"  {'Produced units':<24}{total_produced:>8,.0f}")
    print(f"  {'Good units':<24}{total_good:>8,.0f}")
    print(f"  {'Defective units':<24}{total_defects:>8,.0f}")
    print(f"  {'Overall attainment':<24}{total_produced/total_target*100:>7.1f}%")
    print(f"  {'Overall defect rate':<24}{total_defects/total_produced*100:>7.2f}%")

    # ── Which OEE component is the weakest link? ─────────────
    components = {"Availability": avg_avail, "Performance": avg_perf, "Quality": avg_qual}
    weakest = min(components, key=components.get)
    print(f"\n  BIGGEST OEE DRAG: {weakest} at {components[weakest]*100:.1f}%")
    if weakest == "Availability":
        print("    -> Time is being lost to downtime. Focus on maintenance and changeovers.")
    elif weakest == "Performance":
        print("    -> Machines run slower than rated. Focus on cycle time and minor stops.")
    else:
        print("    -> Too much scrap and rework. Focus on process control and tooling.")

    # ── By shift ─────────────────────────────────────────────
    by_shift = (df.groupby("shift_name", as_index=False)
                  .agg(runs=("id", "count"),
                       avg_oee=("oee", "mean"),
                       produced=("produced_units", "sum"),
                       defects=("defective_units", "sum"),
                       downtime=("unplanned_downtime_minutes", "sum"))
                  .sort_values("avg_oee", ascending=False))

    print("\n" + "-" * 78)
    print("  PERFORMANCE BY SHIFT")
    print("-" * 78)
    print(f"{'SHIFT':<12}{'RUNS':>6}{'AVG OEE':>10}{'PRODUCED':>11}{'DEFECTS':>9}{'UNPLND DT':>11}")
    print("-" * 78)
    for _, row in by_shift.iterrows():
        print(f"{row['shift_name']:<12}{int(row['runs']):>6}{row['avg_oee']*100:>9.1f}%"
              f"{row['produced']:>11,.0f}{int(row['defects']):>9}{int(row['downtime']):>10} m")

    if len(by_shift) > 1:
        best, worst = by_shift.iloc[0], by_shift.iloc[-1]
        gap = (best["avg_oee"] - worst["avg_oee"]) * 100
        print(f"\n  Shift gap: {best['shift_name']} outperforms {worst['shift_name']} "
              f"by {gap:.1f} OEE points.")
        if gap > 10:
            print("    -> A gap this wide usually points to training, staffing, or")
            print("       handoff procedure differences rather than the machines.")

    # ── By machine ───────────────────────────────────────────
    by_machine = (df.groupby(["equipment_name", "equipment_code"], as_index=False)
                    .agg(runs=("id", "count"),
                         avg_oee=("oee", "mean"),
                         avg_attain=("attainment", "mean"),
                         defect_rate=("defect_rate", "mean"))
                    .sort_values("avg_oee", ascending=False))

    print("\n" + "-" * 78)
    print("  PERFORMANCE BY MACHINE")
    print("-" * 78)
    print(f"{'EQUIPMENT':<24}{'CODE':<10}{'RUNS':>6}{'AVG OEE':>10}{'ATTAIN':>9}{'DEFECT':>9}")
    print("-" * 78)
    for _, row in by_machine.iterrows():
        name = row["equipment_name"] if pd.notna(row["equipment_name"]) else "(unassigned)"
        code = row["equipment_code"] if pd.notna(row["equipment_code"]) else "-"
        print(f"{str(name)[:23]:<24}{str(code)[:9]:<10}{int(row['runs']):>6}"
              f"{row['avg_oee']*100:>9.1f}%{row['avg_attain']*100:>8.1f}%"
              f"{row['defect_rate']*100:>8.2f}%")

    # ── Runs below benchmark ─────────────────────────────────
    underperformers = df[df["oee"] < TYPICAL_OEE]
    print("\n" + "-" * 78)
    if not underperformers.empty:
        print(f"  RUNS BELOW {TYPICAL_OEE*100:.0f}% OEE — INVESTIGATE:")
        for _, row in underperformers.iterrows():
            machine = row["equipment_name"] if pd.notna(row["equipment_name"]) else "unknown"
            print(f"    * {row['period_start']:%Y-%m-%d} {row['shift_name']} on {machine} — "
                  f"OEE {row['oee']*100:.1f}% "
                  f"({int(row['unplanned_downtime_minutes'])} min unplanned downtime)")
    else:
        print("  All production runs met or exceeded the 65% OEE benchmark.")

    print()


def save_chart(df):
    """Three panels: OEE trend, shift comparison, OEE component breakdown."""

    ensure_output_dir()
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(17, 5.5))

    # ── Panel 1: OEE trend across runs ───────────────────────
    x = range(len(df))
    ax1.plot(x, df["oee"] * 100, color=THEME["accent"],
             marker="o", linewidth=2, markersize=6)
    ax1.axhline(WORLD_CLASS_OEE * 100, color=THEME["success"],
                linestyle="--", linewidth=1, alpha=0.8, label="World class (85%)")
    ax1.axhline(TYPICAL_OEE * 100, color=THEME["danger"],
                linestyle="--", linewidth=1, alpha=0.8, label="Minimum (65%)")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(df["run_label"], fontsize=7)
    ax1.set_ylim(0, 105)
    ax1.set_ylabel("OEE (%)")
    ax1.set_title("OEE Trend by Production Run", fontsize=12, fontweight="bold", pad=12)
    legend = ax1.legend(fontsize=7, facecolor=THEME["surface"], edgecolor=THEME["muted"])
    for text in legend.get_texts():
        text.set_color(THEME["text"])

    # ── Panel 2: average OEE by shift ────────────────────────
    by_shift = (df.groupby("shift_name", as_index=False)
                  .agg(avg_oee=("oee", "mean"))
                  .sort_values("avg_oee", ascending=False))

    shift_colors = [THEME["success"] if v >= WORLD_CLASS_OEE
                    else THEME["accent"] if v >= TYPICAL_OEE
                    else THEME["danger"]
                    for v in by_shift["avg_oee"]]

    bars = ax2.bar(by_shift["shift_name"], by_shift["avg_oee"] * 100,
                   color=shift_colors, width=0.55)
    for bar, val in zip(bars, by_shift["avg_oee"]):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                 f"{val*100:.1f}%", ha="center",
                 color=THEME["text"], fontsize=9, fontweight="bold")

    ax2.axhline(TYPICAL_OEE * 100, color=THEME["danger"],
                linestyle="--", linewidth=1, alpha=0.6)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Average OEE (%)")
    ax2.set_title("OEE by Shift", fontsize=12, fontweight="bold", pad=12)

    # ── Panel 3: the three OEE components ────────────────────
    comp_labels = ["Availability", "Performance", "Quality", "OEE"]
    comp_values = [df["availability"].mean() * 100,
                   df["performance"].mean() * 100,
                   df["quality"].mean() * 100,
                   df["oee"].mean() * 100]
    comp_colors = [THEME["accent2"], THEME["accent2"], THEME["accent2"], THEME["accent"]]

    bars = ax3.bar(comp_labels, comp_values, color=comp_colors, width=0.55)
    for bar, val in zip(bars, comp_values):
        ax3.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                 f"{val:.1f}%", ha="center",
                 color=THEME["text"], fontsize=9, fontweight="bold")

    ax3.set_ylim(0, 110)
    ax3.set_ylabel("Percent")
    ax3.set_title("OEE Component Breakdown", fontsize=12, fontweight="bold", pad=12)

    apply_theme(fig, [ax1, ax2, ax3])
    fig.tight_layout()

    path = f"{OUTPUT_DIR}/production_kpi_analysis.png"
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"  Chart saved: {path}\n")


def main():
    engine = get_engine()
    check_connection(engine)

    df = load_production(engine)

    if df.empty:
        print("\n[WARN] No production logs found. Load sample_data.sql first.\n")
        return

    df = enrich(df)
    print_report(df)
    save_chart(df)


if __name__ == "__main__":
    main()
