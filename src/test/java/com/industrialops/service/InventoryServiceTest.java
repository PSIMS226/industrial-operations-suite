package com.industrialops.service;

import com.industrialops.model.Alert;
import com.industrialops.model.Alert.AlertSeverity;
import com.industrialops.model.Alert.AlertStatus;
import com.industrialops.model.Alert.AlertType;
import com.industrialops.model.InventoryItem;
import com.industrialops.repository.AlertRepository;
import com.industrialops.repository.InventoryItemRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/** Uses the real AlertService, so these also check the alerts that get created. */
@ExtendWith(MockitoExtension.class)
class InventoryServiceTest {

    @Mock
    private InventoryItemRepository items;

    @Mock
    private AlertRepository alerts;

    private InventoryService service;
    private InventoryItem item;

    @BeforeEach
    void setUp() {
        service = new InventoryService(items, new AlertService(alerts));

        item = new InventoryItem();
        item.setSku("PART-1");
        item.setName("Bearing");
        item.setQuantityOnHand(10);
        item.setReorderPoint(5);

        lenient().when(items.findById(1L)).thenReturn(Optional.of(item));
        lenient().when(items.save(any())).thenAnswer(call -> call.getArgument(0));
    }

    private Alert createdAlert() {
        ArgumentCaptor<Alert> alert = ArgumentCaptor.forClass(Alert.class);
        verify(alerts).save(alert.capture());
        return alert.getValue();
    }

    @Test
    void adjustingAddsAndRemovesStock() {
        assertThat(service.adjustQuantity(1L, 5, "").getQuantityOnHand()).isEqualTo(15);
        assertThat(service.adjustQuantity(1L, -3, "").getQuantityOnHand()).isEqualTo(12);
    }

    @Test
    void noAlertWhileStockIsAboveTheReorderPoint() {
        service.adjustQuantity(1L, -4, ""); // 6 left

        verify(alerts, never()).save(any());
    }

    @Test
    void warnsWhenStockReachesTheReorderPoint() {
        service.adjustQuantity(1L, -5, ""); // 5 left

        Alert alert = createdAlert();
        assertThat(alert.getType()).isEqualTo(AlertType.LOW_INVENTORY);
        assertThat(alert.getSeverity()).isEqualTo(AlertSeverity.WARNING);
        assertThat(alert.getStatus()).isEqualTo(AlertStatus.ACTIVE);
        assertThat(alert.getMessage()).contains("PART-1", "5 units remaining");
    }

    @Test
    void alertIsCriticalWhenStockRunsOut() {
        service.adjustQuantity(1L, -10, "");

        assertThat(createdAlert().getSeverity()).isEqualTo(AlertSeverity.CRITICAL);
    }

    @Test
    void stockCannotGoBelowZero() {
        assertThatThrownBy(() -> service.adjustQuantity(1L, -11, ""))
                .hasMessage("Insufficient stock. Available: 10");

        assertThat(item.getQuantityOnHand()).isEqualTo(10);
        verify(items, never()).save(any());
        verify(alerts, never()).save(any());
    }

    @Test
    void duplicateSkusAreRejected() {
        when(items.existsBySku("PART-1")).thenReturn(true);

        assertThatThrownBy(() -> service.create(item)).hasMessage("SKU already exists: PART-1");

        verify(items, never()).save(any());
    }
}
