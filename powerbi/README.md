# Power BI — Executive Dashboard

Power BI layer for the Industrial Operations Suite. Connects directly to
the same PostgreSQL database the Spring Boot API uses, so the dashboard
and the web app always show the same numbers.

```
PostgreSQL (industrial_ops)
    ├── Spring Boot API  →  React dashboard    (operational, real-time)
    ├── Python analytics →  PNG reports         (deep analysis)
    └── Power BI         →  Executive dashboard (management reporting)
```

---

## Files

| File | Purpose |
|---|---|
| `bi_views.sql` | Six reporting views — run this in pgAdmin first |
| `dax_measures.md` | All DAX measures to paste into Power BI |
| `dashboard_spec.md` | Page-by-page layout of what to build |

---

## Setup

### 1. Create the reporting views

Open **pgAdmin** → right-click `industrial_ops` → **Query Tool** →
paste the contents of `bi_views.sql` → press **F5**.

Confirm all six were created:

```sql
SELECT table_name FROM information_schema.views
WHERE table_schema = 'public' AND table_name LIKE 'vw_%';
```

You should see:
`vw_equipment_status`, `vw_production_daily`, `vw_downtime_summary`,
`vw_work_order_summary`, `vw_inventory_health`, `vw_plant_kpi_daily`

### 2. Install the PostgreSQL connector

Power BI needs the Npgsql provider to talk to PostgreSQL.

1. Download **Npgsql** from `https://github.com/npgsql/npgsql/releases`
   (get the `.msi` installer, not the `.nupkg`)
2. During install, check **"Npgsql GAC Installation"** — Power BI won't
   find the driver without it
3. Restart Power BI Desktop

### 3. Connect Power BI

1. Open **Power BI Desktop** → **Get Data** → search **PostgreSQL**
2. Server: `localhost:5432`
3. Database: `industrial_ops`
4. Data Connectivity mode: **Import** (faster for a dataset this size;
   DirectQuery is the choice when data volume gets large)
5. Credentials: username `postgres`, your database password
6. Select the six `vw_` views → **Load**

### 4. Add the measures

Open `dax_measures.md`, and for each measure: select the table it says
to create it on → **New Measure** → paste → **Enter**.

---

## Data Model

Power BI will try to auto-detect relationships. Set them manually to be safe:

| From | To | Cardinality |
|---|---|---|
| `vw_production_daily[equipment_code]` | `vw_equipment_status[equipment_code]` | Many-to-One |
| `vw_downtime_summary[equipment_code]` | `vw_equipment_status[equipment_code]` | Many-to-One |
| `vw_work_order_summary[equipment_code]` | `vw_equipment_status[equipment_code]` | Many-to-One |

`vw_equipment_status` is the dimension table (one row per machine); the
other three are fact tables (many rows per machine). This is a classic
**star schema** — worth naming in an interview.

### Date table

For proper time intelligence, add a date table:

**Modeling** → **New Table**:

```dax
DateTable =
CALENDAR(
    MIN(vw_production_daily[production_date]),
    MAX(vw_production_daily[production_date])
)
```

Then mark it as a date table and relate
`DateTable[Date]` → `vw_production_daily[production_date]`.

---

## Theme

To match the amber industrial look of the React app:
**View** → **Themes** → **Customize current theme**

| Setting | Value |
|---|---|
| Background | `#1a1208` |
| Visual background | `#241a0a` |
| Primary accent | `#f59e0b` |
| Secondary accent | `#fb923c` |
| Positive / good | `#84cc16` |
| Negative / alert | `#ef4444` |
| Text | `#fef3c7` |

---

## Refresh

For a live demo, **Import** mode means you click **Refresh** to pull new
data. If you want the dashboard to update automatically as the React app
writes records, switch the connection to **DirectQuery** — every visual
then queries PostgreSQL on interaction.

Trade-off worth knowing: Import is fast but stale between refreshes;
DirectQuery is always current but slower per interaction and doesn't
support every DAX function.

---

## Troubleshooting

**"The 'Npgsql' provider is not installed"**
The GAC option wasn't checked during Npgsql install. Reinstall and check it.

**Connection refused on localhost:5432**
PostgreSQL isn't running. Start the service (Windows: `services.msc` →
`postgresql-x64` → Start).

**Views return no rows**
Sample data hasn't been loaded. Run `database/sample_data.sql` first.
