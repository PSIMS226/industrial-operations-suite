-- ============================================================
-- Keeps the sample data recent.
--
-- sample_data.sql uses fixed dates from June 2026, but the dashboard
-- only counts the last 30 days. This moves the sample rows forward,
-- all by the same number of days, so the newest sample shift ran
-- yesterday. The gaps between rows stay the same.
--
-- - Run it after sample_data.sql, and again whenever you like.
--   start.sh and start.ps1 run it on every start.
-- - It does nothing while the newest sample shift is under a week old.
-- - Only rows from sample_data.sql are touched, matched by their
--   original codes and text. Rows you add yourself are left alone.
-- - A row is skipped if moving it would put something that already
--   happened (a repair, a sign-off) in the future.
-- ============================================================

DO $$
DECLARE
    newest date;
    shift  interval;
BEGIN
    SELECT max(period_start)::date INTO newest
    FROM production_logs
    WHERE notes IN (
        'Smooth run, minor tool wear adjustment mid-shift',
        'Lost time to unplanned changeover and quality hold',
        'Excellent shift, near target output',
        'Quality issue mid-shift reduced output',
        'Shrink wrap jam reduced output significantly',
        'Best shift this week, zero downtime');

    IF newest IS NULL OR newest >= current_date - 7 THEN
        RETURN;
    END IF;

    shift := make_interval(days => (current_date - 1) - newest);

    UPDATE production_logs
    SET period_start = period_start + shift,
        period_end   = period_end + shift
    WHERE notes IN (
        'Smooth run, minor tool wear adjustment mid-shift',
        'Lost time to unplanned changeover and quality hold',
        'Excellent shift, near target output',
        'Quality issue mid-shift reduced output',
        'Shrink wrap jam reduced output significantly',
        'Best shift this week, zero downtime')
      AND period_end + shift <= localtimestamp;

    UPDATE equipment
    SET last_maintenance_date = last_maintenance_date + shift,
        next_maintenance_due  = next_maintenance_due + shift
    WHERE (equipment_code, serial_number) IN (
        ('EQ-001', 'SN-10234'), ('EQ-002', 'SN-44521'),
        ('EQ-003', 'SN-77821'), ('EQ-004', 'SN-90345'),
        ('EQ-005', 'SN-33012'), ('EQ-006', 'SN-55678'),
        ('EQ-007', 'SN-66112'), ('EQ-008', 'SN-12998'))
      AND last_maintenance_date + shift <= localtimestamp;

    -- Work order numbers contain a date (WO-yyyymmdd-xxxxx), so move that too.
    UPDATE work_orders
    SET work_order_number = 'WO-'
            || to_char(to_date(substr(work_order_number, 4, 8), 'YYYYMMDD') + shift, 'YYYYMMDD')
            || substr(work_order_number, 12),
        scheduled_date = scheduled_date + shift,
        started_at     = started_at + shift,
        completed_at   = completed_at + shift
    WHERE work_order_number ~ '^WO-\d{8}-(A1B2C|D3E4F|G5H6I|J7K8L|M9N0O|P1Q2R|S3T4U)$'
      AND coalesce(completed_at, started_at, '-infinity') + shift <= localtimestamp;

    UPDATE downtime_events
    SET start_time = start_time + shift,
        end_time   = end_time + shift
    WHERE reason IN (
        'Pump bearing failure',
        'Hydraulic seal replacement',
        'Shrink wrap jam',
        'Product changeover - SKU 4521 to SKU 4530',
        'Waiting on raw stock delivery',
        'Weld porosity detected')
      AND reported_by IN (
        'Night Shift Operator', 'Marcus Reed', 'Evening Shift Lead',
        'Day Shift Lead', 'Sandra Liu', 'QA Inspector')
      AND coalesce(end_time, start_time) + shift <= localtimestamp;

    UPDATE alerts
    SET acknowledged_at = acknowledged_at + shift,
        resolved_at     = resolved_at + shift
    WHERE title IN (
        'Production Target Miss: Night Shift',
        'Weld Quality Hold Cleared')
      AND coalesce(resolved_at, acknowledged_at) + shift <= localtimestamp;

    UPDATE shift_reports
    SET report_date  = (report_date + shift)::date,
        submitted_at = submitted_at + shift
    WHERE highlights IN (
        'Strong output across Zones A and B, conveyor inspection completed with no issues found.',
        'Night crew completed full shift despite changeover delay.',
        'Packaging line jam cleared quickly, minimal impact to overall schedule.')
      AND coalesce(submitted_at, report_date) + shift <= localtimestamp;

    RAISE NOTICE 'Moved sample data forward % days', extract(day FROM shift);
END $$;
