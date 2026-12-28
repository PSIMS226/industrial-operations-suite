package com.industrialops.model;

import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

/** OEE = Availability x Performance x Quality, calculated when a run is saved. */
class ProductionLogTest {

    private static final LocalDateTime SIX_AM = LocalDateTime.of(2026, 1, 5, 6, 0);

    /** An 8-hour (480-minute) run. */
    private static ProductionLog run(int target, int produced, int defective, int planned, int unplanned) {
        ProductionLog log = new ProductionLog();
        log.setPeriodStart(SIX_AM);
        log.setPeriodEnd(SIX_AM.plusHours(8));
        log.setTargetUnits(target);
        log.setProducedUnits(produced);
        log.setDefectiveUnits(defective);
        log.setPlannedDowntimeMinutes(planned);
        log.setUnplannedDowntimeMinutes(unplanned);
        return log;
    }

    @Test
    void multipliesAvailabilityPerformanceAndQuality() {
        ProductionLog log = run(500, 400, 20, 30, 18);

        log.calculateKPIs();

        assertThat(log.getAvailability()).isCloseTo(0.90, within(1e-9)); // 432 of 480 minutes
        assertThat(log.getPerformance()).isCloseTo(0.80, within(1e-9));  // 400 of 500 units
        assertThat(log.getQuality()).isCloseTo(0.95, within(1e-9));      // 380 of 400 good
        assertThat(log.getOee()).isCloseTo(0.684, within(1e-9));
    }

    @Test
    void perfectRunScoresOneHundredPercent() {
        ProductionLog log = run(500, 500, 0, 0, 0);

        log.calculateKPIs();

        assertThat(log.getOee()).isEqualTo(1.0);
    }

    @Test
    void runThatProducedNothingScoresZero() {
        ProductionLog log = run(500, 0, 0, 0, 480);

        log.calculateKPIs();

        assertThat(log.getQuality()).isEqualTo(0.0);
        assertThat(log.getOee()).isEqualTo(0.0);
    }

    @Test
    void missingDefectsAndDowntimeCountAsZero() {
        ProductionLog log = run(500, 400, 0, 0, 0);
        log.setDefectiveUnits(null);
        log.setPlannedDowntimeMinutes(null);
        log.setUnplannedDowntimeMinutes(null);

        log.calculateKPIs();

        assertThat(log.getAvailability()).isEqualTo(1.0);
        assertThat(log.getQuality()).isEqualTo(1.0);
        assertThat(log.getOee()).isCloseTo(0.80, within(1e-9));
    }

    @Test
    void leavesOeeEmptyWithoutATarget() {
        ProductionLog log = run(0, 400, 0, 0, 0);

        log.calculateKPIs();

        assertThat(log.getOee()).isNull();
    }
}
