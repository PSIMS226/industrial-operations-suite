"""
db.py — Shared database connection helper.

Every analytics script imports get_engine() from this file instead of
building its own connection string. One place to change credentials.

The password is read from the DB_PASSWORD environment variable so no
secret is ever hard-coded into a file that gets pushed to GitHub.

Set it before running a script:
    Windows (PowerShell):  $env:DB_PASSWORD="your_password"
    Mac / Linux:           export DB_PASSWORD="your_password"
"""

import os
import sys
from sqlalchemy import create_engine

# ── Connection settings ──────────────────────────────────────
# These match application.properties in the Spring Boot backend.
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "industrial_ops")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "password")

# Where all generated charts get saved
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def get_engine():
    """
    Build and return a SQLAlchemy engine pointed at the industrial_ops database.

    SQLAlchemy sits on top of the psycopg2 driver and lets pandas read
    query results straight into a DataFrame with pd.read_sql().
    """
    url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url)


def ensure_output_dir():
    """Create the output/ folder if it doesn't exist yet."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    return OUTPUT_DIR


def check_connection(engine):
    """
    Fail fast with a readable message instead of a wall of stack trace
    if PostgreSQL isn't running or the password is wrong.
    """
    try:
        with engine.connect():
            pass
    except Exception as exc:
        print("\n[ERROR] Could not connect to the database.")
        print(f"        Tried: {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
        print("        Check that PostgreSQL is running and DB_PASSWORD is set.")
        print(f"        Detail: {exc}\n")
        sys.exit(1)


# ── Shared chart styling ─────────────────────────────────────
# Matches the warm amber industrial theme used in the React frontend
# so charts in the README look like they belong to the same product.
THEME = {
    "bg":       "#1a1208",   # deep warm brown page background
    "surface":  "#241a0a",   # chart plot area
    "accent":   "#f59e0b",   # amber — primary bars/lines
    "accent2":  "#fb923c",   # orange — secondary series
    "success":  "#84cc16",   # lime — good/at target
    "danger":   "#ef4444",   # red — problem/at risk
    "text":     "#fef3c7",   # warm cream text
    "muted":    "#92400e",   # dark amber gridlines
}


def apply_theme(fig, ax_list):
    """
    Apply the shared industrial theme to a matplotlib figure.

    Takes the figure and a list of axes so it works for both single-chart
    and multi-panel figures.
    """
    fig.patch.set_facecolor(THEME["bg"])
    for ax in ax_list:
        ax.set_facecolor(THEME["surface"])
        ax.tick_params(colors=THEME["text"], labelsize=9)
        ax.xaxis.label.set_color(THEME["text"])
        ax.yaxis.label.set_color(THEME["text"])
        ax.title.set_color(THEME["accent"])
        for spine in ax.spines.values():
            spine.set_color(THEME["muted"])
        ax.grid(True, color=THEME["muted"], alpha=0.25, linestyle="--", linewidth=0.6)
        ax.set_axisbelow(True)
