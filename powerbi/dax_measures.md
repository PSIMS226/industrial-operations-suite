# DAX Measures — Industrial Operations Suite

Paste these into Power BI Desktop as **New Measure** on the table noted.
Measures are what make the KPI cards and conditional formatting work.

---

## Production Measures
*(create on `vw_production_daily`)*

```dax
Avg OEE = AVERAGE(vw_production_daily[oee])
```

```dax
Avg Availability = AVERAGE(vw_production_daily[availability])
```

```dax
Avg Performance = AVERAGE(vw_production_daily[performance])
```

```dax
Avg Quality = AVERAGE(vw_production_daily[quality])
```

```dax
Total Produced = SUM(vw_production_daily[produced_units])
```

```dax
Total Good Units = SUM(vw_production_daily[good_units])
```

```dax
Defect Rate =
DIVIDE(
    SUM(vw_production_daily[defective_units]),
    SUM(vw_production_daily[produced_units]),
    0
)
```

```dax
Attainment =
DIVIDE(
    SUM(vw_production_daily[produced_units]),
    SUM(vw_production_daily[target_units]),
    0
)
```

**OEE gap to world class** — how many points short of 85%:
```dax
OEE Gap to Target = 0.85 - [Avg OEE]
```

**Traffic light for conditional formatting** — returns a hex color:
```dax
OEE Color =
SWITCH(
    TRUE(),
    [Avg OEE] >= 0.85, "#84cc16",
    [Avg OEE] >= 0.65, "#f59e0b",
    "#ef4444"
)
```

---

## Downtime Measures
*(create on `vw_downtime_summary`)*

```dax
Total Downtime Minutes = SUM(vw_downtime_summary[duration_minutes])
```

```dax
Unplanned Downtime =
CALCULATE(
    SUM(vw_downtime_summary[duration_minutes]),
    vw_downtime_summary[downtime_type] = "Unplanned"
)
```

```dax
Planned Downtime =
CALCULATE(
    SUM(vw_downtime_summary[duration_minutes]),
    vw_downtime_summary[downtime_type] = "Planned"
)
```

```dax
Unplanned Downtime % =
DIVIDE([Unplanned Downtime], [Total Downtime Minutes], 0)
```

```dax
Ongoing Events = SUM(vw_downtime_summary[is_ongoing])
```

```dax
Downtime Events = COUNTROWS(vw_downtime_summary)
```

**MTBF (Mean Time Between Failures)** in hours — a core reliability metric:
```dax
MTBF Hours =
VAR FailureCount =
    CALCULATE(
        COUNTROWS(vw_downtime_summary),
        vw_downtime_summary[downtime_type] = "Unplanned"
    )
VAR PeriodHours =
    DATEDIFF(
        MIN(vw_downtime_summary[start_time]),
        MAX(vw_downtime_summary[start_time]),
        HOUR
    )
RETURN DIVIDE(PeriodHours, FailureCount, 0)
```

**MTTR (Mean Time To Repair)** in minutes:
```dax
MTTR Minutes =
CALCULATE(
    AVERAGE(vw_downtime_summary[duration_minutes]),
    vw_downtime_summary[downtime_type] = "Unplanned",
    vw_downtime_summary[is_ongoing] = 0
)
```

**Pareto cumulative %** — powers the Pareto chart:
```dax
Downtime Cumulative % =
VAR CurrentValue = [Total Downtime Minutes]
VAR AllCategories =
    CALCULATETABLE(
        VALUES(vw_downtime_summary[category_label]),
        ALLSELECTED(vw_downtime_summary)
    )
VAR RankedTable =
    ADDCOLUMNS(AllCategories, "@Value", [Total Downtime Minutes])
VAR RunningTotal =
    SUMX(
        FILTER(RankedTable, [@Value] >= CurrentValue),
        [@Value]
    )
VAR GrandTotal =
    SUMX(RankedTable, [@Value])
RETURN DIVIDE(RunningTotal, GrandTotal, 0)
```

---

## Equipment Measures
*(create on `vw_equipment_status`)*

```dax
Total Equipment = COUNTROWS(vw_equipment_status)
```

```dax
Equipment Running =
CALCULATE(
    COUNTROWS(vw_equipment_status),
    vw_equipment_status[status] = "OPERATIONAL"
)
```

```dax
Equipment Availability % =
DIVIDE([Equipment Running], [Total Equipment], 0)
```

```dax
Overdue Maintenance =
CALCULATE(
    COUNTROWS(vw_equipment_status),
    vw_equipment_status[maintenance_status] = "Overdue"
)
```

```dax
Due Soon =
CALCULATE(
    COUNTROWS(vw_equipment_status),
    vw_equipment_status[maintenance_status] = "Due Soon"
)
```

---

## Work Order Measures
*(create on `vw_work_order_summary`)*

```dax
Open Work Orders = SUM(vw_work_order_summary[is_open])
```

```dax
Overdue Work Orders = SUM(vw_work_order_summary[is_overdue])
```

```dax
Total Maintenance Cost = SUM(vw_work_order_summary[total_cost])
```

```dax
Avg Cost Per Work Order =
DIVIDE(
    [Total Maintenance Cost],
    CALCULATE(COUNTROWS(vw_work_order_summary), vw_work_order_summary[status] = "COMPLETED"),
    0
)
```

**Schedule accuracy** — are duration estimates realistic?
```dax
Avg Duration Variance =
CALCULATE(
    AVERAGE(vw_work_order_summary[duration_variance_minutes]),
    vw_work_order_summary[status] = "COMPLETED"
)
```

---

## Inventory Measures
*(create on `vw_inventory_health`)*

```dax
Total Stock Value = SUM(vw_inventory_health[stock_value])
```

```dax
Items Needing Reorder = SUM(vw_inventory_health[needs_reorder])
```

```dax
Out of Stock Items =
CALCULATE(
    COUNTROWS(vw_inventory_health),
    vw_inventory_health[stock_status] = "Out of Stock"
)
```

```dax
Reorder Cost Exposure =
CALCULATE(
    SUM(vw_inventory_health[reorder_cost]),
    vw_inventory_health[needs_reorder] = 1
)
```

---

## Interview Talking Points

If asked about these measures, the ones worth calling out:

**MTBF and MTTR** — these are the two metrics every maintenance manager
tracks. MTBF measures reliability (how long between failures), MTTR
measures responsiveness (how fast you recover). Knowing both by name
signals real domain familiarity.

**The Pareto cumulative measure** — it's the most technically involved
DAX here because it needs a running total ordered by value, which
requires building a virtual table with `ADDCOLUMNS` and filtering it
against the current row context.

**Why measures instead of calculated columns** — measures compute at
query time based on whatever filters the user has applied, so one
`Avg OEE` measure works on every visual, slicer, and drill-down.
Calculated columns bake in a value at refresh time and bloat the model.
