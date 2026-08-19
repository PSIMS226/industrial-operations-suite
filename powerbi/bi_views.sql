-- ============================================================
--  bi_views.sql — Reporting layer for Power BI
--
--  WHY VIEWS INSTEAD OF RAW TABLES
--  Power BI could point at the raw tables, but the app schema is
--  normalized for transactions, not for reporting. These views
--  pre-join, pre-label, and pre-aggregate so the Power BI model
--  stays simple and refreshes fast.
--
--  This is the standard "semantic layer" pattern — the database
--  does the joins once, the BI tool just visualizes.
--
--  RUN THIS in pgAdmin against the industrial_ops database
--  AFTER the Spring Boot app has created the tables.
-- ============================================================


-- ── vw_equipment_status ──────────────────────────────────────
-- One row per machine with maintenance status already calculated.
-- Power BI uses this for the equipment status donut and the
-- "overdue for service" card.
CREATE OR REPLACE VIEW vw_equipment_status AS
SELECT
    e.id                                    AS equipment_id,
    e.name                                  AS equipment_name,
    e.equipment_code,
    e.type                                  AS equipment_type,
    e.location,
    e.manufacturer,
    e.status,
    -- Friendly grouping so the donut chart has 3 slices, not 4+
    CASE
        WHEN e.status = 'OPERATIONAL'        THEN 'Running'
        WHEN e.status = 'UNDER_MAINTENANCE'  THEN 'In Maintenance'
        ELSE 'Down'
    END                                     AS status_group,
    e.last_maintenance_date,
    e.next_maintenance_due,
    e.maintenance_interval_days,
    -- Negative = still has time, positive = overdue
    (CURRENT_DATE - e.next_maintenance_due::date) AS days_overdue,
    CASE
        WHEN e.next_maintenance_due IS NULL              THEN 'No Schedule'
        WHEN e.next_maintenance_due < CURRENT_DATE       THEN 'Overdue'
        WHEN e.next_maintenance_due < CURRENT_DATE + 14  THEN 'Due Soon'
        ELSE 'On Schedule'
    END                                     AS maintenance_status
FROM equipment e;


-- ── vw_production_daily ──────────────────────────────────────
-- Production runs with OEE, attainment, and date parts broken out
-- so Power BI can slice by day/month/shift without extra DAX.
CREATE OR REPLACE VIEW vw_production_daily AS
SELECT
    p.id                                    AS production_log_id,
    p.period_start,
    p.period_start::date                    AS production_date,
    EXTRACT(YEAR  FROM p.period_start)::int AS production_year,
    EXTRACT(MONTH FROM p.period_start)::int AS production_month,
    TO_CHAR(p.period_start, 'Day')          AS day_of_week,
    p.shift_name,
    p.operator_name,
    p.product_name,
    p.product_code,
    e.name                                  AS equipment_name,
    e.equipment_code,
    e.location,
    p.target_units,
    p.produced_units,
    p.defective_units,
    p.scrap_units,
    -- Units that actually shipped
    (p.produced_units - COALESCE(p.defective_units,0) - COALESCE(p.scrap_units,0))
                                            AS good_units,
    p.planned_downtime_minutes,
    p.unplanned_downtime_minutes,
    p.availability,
    p.performance,
    p.quality,
    p.oee,
    -- Attainment: produced vs target
    CASE WHEN p.target_units > 0
         THEN ROUND(p.produced_units::numeric / p.target_units, 4)
         ELSE 0 END                         AS attainment,
    CASE WHEN p.produced_units > 0
         THEN ROUND(p.defective_units::numeric / p.produced_units, 4)
         ELSE 0 END                         AS defect_rate,
    -- Benchmark band for conditional formatting in Power BI
    CASE
        WHEN p.oee >= 0.85 THEN 'World Class'
        WHEN p.oee >= 0.65 THEN 'Typical'
        ELSE 'Needs Improvement'
    END                                     AS oee_band
FROM production_logs p
LEFT JOIN equipment e ON e.id = p.equipment_id;


-- ── vw_downtime_summary ──────────────────────────────────────
-- Every downtime event, labeled planned vs unplanned, with ongoing
-- events given a live elapsed duration so dashboards stay accurate.
CREATE OR REPLACE VIEW vw_downtime_summary AS
SELECT
    d.id                                    AS downtime_id,
    d.start_time,
    d.start_time::date                      AS downtime_date,
    d.end_time,
    d.category,
    -- Readable label: UNPLANNED_BREAKDOWN -> Unplanned Breakdown
    INITCAP(REPLACE(d.category, '_', ' '))  AS category_label,
    CASE
        WHEN d.category IN ('PLANNED_MAINTENANCE','CHANGEOVER') THEN 'Planned'
        ELSE 'Unplanned'
    END                                     AS downtime_type,
    d.reason,
    d.root_cause,
    d.status,
    d.reported_by,
    d.resolved_by,
    d.correction_taken,
    e.name                                  AS equipment_name,
    e.equipment_code,
    e.location,
    -- Ongoing events have no end_time yet — measure to now
    COALESCE(
        d.duration_minutes,
        ROUND(EXTRACT(EPOCH FROM (NOW() - d.start_time)) / 60)
    )::int                                  AS duration_minutes,
    CASE WHEN d.end_time IS NULL THEN 1 ELSE 0 END AS is_ongoing
FROM downtime_events d
LEFT JOIN equipment e ON e.id = d.equipment_id;


-- ── vw_work_order_summary ────────────────────────────────────
-- Work orders with cost rollup and turnaround time, ready for the
-- maintenance cost and backlog visuals.
CREATE OR REPLACE VIEW vw_work_order_summary AS
SELECT
    w.id                                    AS work_order_id,
    w.work_order_number,
    w.title,
    w.type                                  AS wo_type,
    w.status,
    w.priority,
    w.assigned_technician,
    w.scheduled_date,
    w.scheduled_date::date                  AS scheduled_day,
    w.started_at,
    w.completed_at,
    w.estimated_duration_minutes,
    w.actual_duration_minutes,
    -- Did it take longer than estimated?
    (COALESCE(w.actual_duration_minutes,0) - COALESCE(w.estimated_duration_minutes,0))
                                            AS duration_variance_minutes,
    COALESCE(w.labor_cost, 0)               AS labor_cost,
    COALESCE(w.parts_cost, 0)               AS parts_cost,
    COALESCE(w.labor_cost, 0) + COALESCE(w.parts_cost, 0) AS total_cost,
    e.name                                  AS equipment_name,
    e.equipment_code,
    e.location,
    CASE WHEN w.status IN ('OPEN','IN_PROGRESS','ON_HOLD') THEN 1 ELSE 0 END AS is_open,
    -- Open past its scheduled date = backlog
    CASE WHEN w.status IN ('OPEN','IN_PROGRESS','ON_HOLD')
              AND w.scheduled_date < NOW()  THEN 1 ELSE 0 END AS is_overdue
FROM work_orders w
LEFT JOIN equipment e ON e.id = w.equipment_id;


-- ── vw_inventory_health ──────────────────────────────────────
-- Stock position with reorder flags and tied-up capital.
CREATE OR REPLACE VIEW vw_inventory_health AS
SELECT
    i.id                                    AS inventory_id,
    i.sku,
    i.name                                  AS item_name,
    i.category,
    i.supplier,
    i.storage_location,
    i.quantity_on_hand,
    i.reorder_point,
    i.reorder_quantity,
    COALESCE(i.unit_cost, 0)                AS unit_cost,
    -- Capital sitting on the shelf
    ROUND(i.quantity_on_hand * COALESCE(i.unit_cost, 0), 2) AS stock_value,
    -- Cost to bring it back to healthy level
    ROUND(i.reorder_quantity * COALESCE(i.unit_cost, 0), 2) AS reorder_cost,
    CASE
        WHEN i.quantity_on_hand = 0                  THEN 'Out of Stock'
        WHEN i.quantity_on_hand <= i.reorder_point   THEN 'Low Stock'
        ELSE 'In Stock'
    END                                     AS stock_status,
    CASE WHEN i.quantity_on_hand <= i.reorder_point THEN 1 ELSE 0 END AS needs_reorder
FROM inventory_items i
WHERE i.active = true;


-- ── vw_plant_kpi_daily ───────────────────────────────────────
-- One row per day: the executive summary table. This is what the
-- top row of KPI cards in the Power BI dashboard binds to.
CREATE OR REPLACE VIEW vw_plant_kpi_daily AS
SELECT
    d.production_date,
    COUNT(DISTINCT d.production_log_id)     AS production_runs,
    SUM(d.target_units)                     AS target_units,
    SUM(d.produced_units)                   AS produced_units,
    SUM(d.good_units)                       AS good_units,
    SUM(d.defective_units)                  AS defective_units,
    ROUND(AVG(d.oee), 4)                    AS avg_oee,
    ROUND(AVG(d.availability), 4)           AS avg_availability,
    ROUND(AVG(d.performance), 4)            AS avg_performance,
    ROUND(AVG(d.quality), 4)                AS avg_quality,
    SUM(d.unplanned_downtime_minutes)       AS unplanned_downtime_minutes
FROM vw_production_daily d
GROUP BY d.production_date
ORDER BY d.production_date;


-- ── Verify everything created ────────────────────────────────
-- Run this after the script to confirm all six views exist.
-- SELECT table_name FROM information_schema.views
-- WHERE table_schema = 'public' AND table_name LIKE 'vw_%';
