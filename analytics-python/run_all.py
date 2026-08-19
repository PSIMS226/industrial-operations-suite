"""
run_all.py — Run all three analytics scripts in one command.

Handy for demos: one command regenerates every chart and prints every
report in sequence.

RUN
  python run_all.py
"""

import predictive_maintenance
import downtime_analysis
import production_kpi_analysis


def main():
    print("\n" + "#" * 78)
    print("#  INDUSTRIAL OPERATIONS SUITE — ANALYTICS PIPELINE")
    print("#" * 78)

    predictive_maintenance.main()
    downtime_analysis.main()
    production_kpi_analysis.main()

    print("#" * 78)
    print("#  PIPELINE COMPLETE — charts written to analytics-python/output/")
    print("#" * 78 + "\n")


if __name__ == "__main__":
    main()
