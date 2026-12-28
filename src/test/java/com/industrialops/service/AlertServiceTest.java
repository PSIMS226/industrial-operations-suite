package com.industrialops.service;

import com.industrialops.model.Alert;
import com.industrialops.model.Alert.AlertStatus;
import com.industrialops.model.Alert.AlertType;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

/** Runs against a real database, which may already hold alerts. Each test is rolled back. */
@SpringBootTest
@Transactional
class AlertServiceTest {

    @Autowired
    private AlertService service;

    private Alert saveAlert(String title) {
        Alert alert = new Alert();
        alert.setTitle(title);
        alert.setType(AlertType.CUSTOM);
        return service.create(alert);
    }

    @Test
    void findAllReturnsEveryStatusNewestFirst() {
        Alert active = saveAlert("Active");
        Alert acknowledged = service.acknowledge(saveAlert("Acknowledged").getId(), "Operator");
        Alert resolved = service.resolve(saveAlert("Resolved").getId(), "Operator", "Fixed");

        assertThat(service.findAll()).containsSubsequence(resolved, acknowledged, active);
    }

    @Test
    void findByStatusReturnsOnlyThatStatus() {
        Alert active = saveAlert("Active");
        Alert resolved = service.resolve(saveAlert("Resolved").getId(), "Operator", "Fixed");

        assertThat(service.findByStatus(AlertStatus.ACTIVE)).contains(active).doesNotContain(resolved);
        assertThat(service.findByStatus(AlertStatus.RESOLVED)).contains(resolved).doesNotContain(active);
    }
}
