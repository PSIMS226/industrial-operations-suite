package com.industrialops.service;

import com.industrialops.dto.KpiSummaryDto;
import com.industrialops.model.ProductionLog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

/**
 * Runs the KPI queries against a real database. Each test is rolled back, and
 * uses dates in 2001 so that existing data can't affect the results.
 */
@SpringBootTest
@Transactional
class ProductionServiceTest {

    private static final LocalDateTime FROM = LocalDateTime.of(2001, 1, 1, 0, 0);
    private static final LocalDateTime TO = LocalDateTime.of(2001, 1, 31, 0, 0);

    @Autowired
    private ProductionService productionService;

    private void saveRun(LocalDateTime start, int target, int produced, int defective) {
        ProductionLog log = new ProductionLog();
        log.setPeriodStart(start);
        log.setPeriodEnd(start.plusHours(8));
        log.setTargetUnits(target);
        log.setProducedUnits(produced);
        log.setDefectiveUnits(defective);
        productionService.create(log);
    }

    @Test
    void summarizesOnlyRunsInsideTheDateRange() {
        saveRun(FROM.plusDays(1), 100, 100, 0);  // OEE 1.0
        saveRun(FROM.plusDays(2), 100, 50, 10);  // OEE 0.5 x 0.8 = 0.4
        saveRun(FROM.minusDays(5), 100, 100, 0); // too early
        saveRun(TO.plusDays(5), 100, 100, 0);    // too late

        KpiSummaryDto kpis = productionService.buildKpiSummary(FROM, TO);

        assertThat(kpis.getTotalUnitsProduced()).isEqualTo(150);
        assertThat(kpis.getTotalDefects()).isEqualTo(10);
        assertThat(kpis.getDefectRate()).isCloseTo(10 / 150.0, within(1e-9));
        assertThat(kpis.getAvgOee()).isCloseTo(0.7, within(1e-9));
    }

    @Test
    void oneRunWithNoOutputDoesNotBreakTheAverages() {
        saveRun(FROM.plusDays(1), 100, 100, 0);
        saveRun(FROM.plusDays(2), 100, 0, 0);

        KpiSummaryDto kpis = productionService.buildKpiSummary(FROM, TO);

        assertThat(kpis.getAvgOee()).isCloseTo(0.5, within(1e-9));
        assertThat(kpis.getAvgQuality()).isCloseTo(0.5, within(1e-9));
    }

    @Test
    void isEmptyWhenThereAreNoRuns() {
        KpiSummaryDto kpis = productionService.buildKpiSummary(FROM, TO);

        assertThat(kpis.getTotalUnitsProduced()).isZero();
        assertThat(kpis.getAvgOee()).isNull();
        assertThat(kpis.getDefectRate()).isNull();
    }
}
