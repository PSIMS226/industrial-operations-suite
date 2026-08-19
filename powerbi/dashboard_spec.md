# Dashboard Specification

Three pages, built in this order. Each page answers a different
audience's question.

---

## Page 1 — Executive Overview
**Audience:** Plant manager / operations director
**Question it answers:** *How did we do, and what needs my attention?*

### Top row — KPI cards
Six cards across the top. These are the numbers someone glances at
before a morning meeting.

| Card | Measure | Formatting |
|---|---|---|
| Overall OEE | `[Avg OEE]` | Percentage, 1 decimal, conditional color via `[OEE Color]` |
| Equipment Running | `[Equipment Running]` | Whole number, subtitle "of `[Total Equipment]`" |
| Open Work Orders | `[Open Work Orders]` | Whole number |
| Unplanned Downtime | `[Unplanned Downtime]` | Whole number, suffix " min" |
| Total Produced | `[Total Produced]` | Whole number, thousands separator |
| Defect Rate | `[Defect Rate]` | Percentage, 2 decimals |

### Middle row
**Left — OEE gauge**
- Visual: Gauge
- Value: `[Avg OEE]`
- Min 0, Max 1, Target 0.85

**Center — OEE trend line**
- Visual: Line chart
- Axis: `DateTable[Date]`
- Values: `[Avg OEE]`
- Add two constant lines: 0.85 (green, "World Class") and 0.65 (red, "Minimum")

**Right — Equipment status donut**
- Visual: Donut chart
- Legend: `vw_equipment_status[status_group]`
- Values: Count of `equipment_id`

### Bottom row
**Left — Downtime by category**
- Visual: Stacked bar
- Axis: `vw_downtime_summary[category_label]`
- Values: `[Total Downtime Minutes]`
- Legend: `vw_downtime_summary[downtime_type]` (Planned vs Unplanned)

**Right — Active alerts table**
- Visual: Table
- Columns: equipment name, maintenance status, days overdue
- Filter: `maintenance_status` in ("Overdue", "Due Soon")

### Slicers (left rail)
- Date range (`DateTable[Date]`)
- Shift (`vw_production_daily[shift_name]`)
- Location (`vw_equipment_status[location]`)

---

## Page 2 — Production Performance
**Audience:** Production supervisor
**Question it answers:** *Where exactly are we losing effectiveness?*

**OEE component breakdown**
- Visual: Clustered column
- Axis: `vw_production_daily[shift_name]`
- Values: `[Avg Availability]`, `[Avg Performance]`, `[Avg Quality]`, `[Avg OEE]`

This is the single most useful visual on the page — it shows at a glance
whether a shift's problem is downtime, speed, or scrap.

**Attainment vs target**
- Visual: Clustered column with line
- Axis: `vw_production_daily[production_date]`
- Column values: `Total Produced`, `SUM(target_units)`
- Line value: `[Attainment]`

**OEE by machine**
- Visual: Bar chart, sorted descending
- Axis: `vw_production_daily[equipment_name]`
- Values: `[Avg OEE]`
- Conditional formatting on data color using `[OEE Color]`

**Production detail**
- Visual: Table
- Columns: date, shift, operator, equipment, product, target, produced,
  defects, OEE, `oee_band`
- Conditional formatting: background color on the OEE column

**Defect rate scatter**
- Visual: Scatter chart
- X axis: `[Avg OEE]`
- Y axis: `[Defect Rate]`
- Details: `vw_production_daily[equipment_name]`

Looks for the correlation between low OEE and high scrap.

---

## Page 3 — Maintenance & Reliability
**Audience:** Maintenance manager
**Question it answers:** *What's breaking, what's it costing, what's next?*

**Top row — reliability KPI cards**

| Card | Measure |
|---|---|
| MTBF | `[MTBF Hours]` — suffix " hrs" |
| MTTR | `[MTTR Minutes]` — suffix " min" |
| Overdue Maintenance | `[Overdue Maintenance]` |
| Total Maintenance Cost | `[Total Maintenance Cost]` — currency |
| Items Needing Reorder | `[Items Needing Reorder]` |

**Downtime Pareto**
- Visual: Line and stacked column
- Axis: `vw_downtime_summary[category_label]` sorted by value descending
- Column: `[Total Downtime Minutes]`
- Line: `[Downtime Cumulative %]`
- Add a constant line at 80% on the line axis

This is the visual to talk through in an interview — it's the one that
turns a list of events into a prioritized action plan.

**Maintenance cost breakdown**
- Visual: Stacked column
- Axis: `vw_work_order_summary[equipment_name]`
- Values: `SUM(labor_cost)`, `SUM(parts_cost)`

**Work order status funnel**
- Visual: Funnel
- Category: `vw_work_order_summary[status]`
- Values: Count of `work_order_id`

**Maintenance schedule table**
- Visual: Table
- Source: `vw_equipment_status`
- Columns: equipment name, code, location, last maintenance,
  next due, days overdue, maintenance status
- Sort: `days_overdue` descending
- Conditional formatting: red background where `maintenance_status = "Overdue"`

**Inventory reorder table**
- Visual: Table
- Source: `vw_inventory_health`
- Filter: `needs_reorder = 1`
- Columns: SKU, item name, on hand, reorder point, supplier, reorder cost

---

## Build Order

Doing it in this sequence avoids rework:

1. Load views, set relationships, create the date table
2. Add every measure from `dax_measures.md`
3. Apply the theme
4. Build Page 1 (the one you'd show first in a demo)
5. Build Pages 2 and 3
6. Add slicers, then **Format** → **Edit interactions** to control which
   visuals filter which
7. Set the report page size to 16:9 and align everything to the grid

---

## Demo Script

If showing this alongside the React app:

> "The React dashboard is the operational view — that's what a supervisor
> uses on the floor to log downtime and close work orders. Power BI is the
> management view over the exact same PostgreSQL database. Same numbers,
> different audience. This Pareto chart is the one I'd put in front of a
> plant manager: it says two failure categories account for most of our
> lost minutes, so that's where the maintenance budget should go."

That framing — same data, different consumer — is what distinguishes
someone who understands reporting architecture from someone who just
built some charts.
