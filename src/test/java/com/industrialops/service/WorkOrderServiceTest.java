package com.industrialops.service;

import com.industrialops.model.Equipment;
import com.industrialops.model.WorkOrder;
import com.industrialops.model.WorkOrder.WorkOrderStatus;
import com.industrialops.model.WorkOrder.WorkOrderType;
import com.industrialops.repository.WorkOrderRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class WorkOrderServiceTest {

    @Mock
    private WorkOrderRepository repository;

    @InjectMocks
    private WorkOrderService service;

    private final WorkOrder order = new WorkOrder();

    @BeforeEach
    void setUp() {
        lenient().when(repository.findById(1L)).thenReturn(Optional.of(order));
        lenient().when(repository.save(any())).thenAnswer(call -> call.getArgument(0));
    }

    @Test
    void newOrdersGetANumberAndStartOpen() {
        order.setStatus(WorkOrderStatus.COMPLETED); // whatever the caller sends is ignored

        WorkOrder created = service.create(order);

        assertThat(created.getWorkOrderNumber()).matches("WO-\\d{8}-[0-9A-F]{5}");
        assertThat(created.getStatus()).isEqualTo(WorkOrderStatus.OPEN);
    }

    @Test
    void startingRecordsWhenWorkBegan() {
        WorkOrder started = service.startWork(1L);

        assertThat(started.getStatus()).isEqualTo(WorkOrderStatus.IN_PROGRESS);
        assertThat(started.getStartedAt()).isCloseTo(LocalDateTime.now(), within(5, ChronoUnit.SECONDS));
    }

    @Test
    void completingRecordsCostsAndHowLongItTook() {
        order.setStartedAt(LocalDateTime.now().minusMinutes(90));

        WorkOrder completed = service.complete(1L, "Seal replaced", 120.0, 45.5);

        assertThat(completed.getStatus()).isEqualTo(WorkOrderStatus.COMPLETED);
        assertThat(completed.getCompletedAt()).isNotNull();
        assertThat(completed.getActualDurationMinutes()).isEqualTo(90);
        assertThat(completed.getCompletionNotes()).isEqualTo("Seal replaced");
        assertThat(completed.getLaborCost()).isEqualTo(120.0);
        assertThat(completed.getPartsCost()).isEqualTo(45.5);
    }

    @Test
    void completingWithoutStartingLeavesTheDurationEmpty() {
        WorkOrder completed = service.complete(1L, "", null, null);

        assertThat(completed.getStatus()).isEqualTo(WorkOrderStatus.COMPLETED);
        assertThat(completed.getActualDurationMinutes()).isNull();
    }

    @Test
    void preventiveWorkUpdatesTheMachinesLastMaintenanceDate() {
        Equipment machine = new Equipment();
        order.setEquipment(machine);
        order.setType(WorkOrderType.PREVENTIVE);

        service.complete(1L, "", null, null);

        assertThat(machine.getLastMaintenanceDate())
                .isCloseTo(LocalDateTime.now(), within(5, ChronoUnit.SECONDS));
    }

    @Test
    void preventiveWorkSchedulesTheNextMaintenance() {
        Equipment machine = new Equipment();
        machine.setMaintenanceIntervalDays(90);
        machine.setNextMaintenanceDue(LocalDateTime.now().minusDays(10)); // overdue
        order.setEquipment(machine);
        order.setType(WorkOrderType.PREVENTIVE);

        service.complete(1L, "", null, null);

        assertThat(machine.getNextMaintenanceDue())
                .isCloseTo(LocalDateTime.now().plusDays(90), within(5, ChronoUnit.SECONDS));
    }

    @Test
    void dueDateIsLeftAloneWithoutAMaintenanceInterval() {
        LocalDateTime due = LocalDateTime.now().plusDays(3);
        Equipment machine = new Equipment();
        machine.setNextMaintenanceDue(due);
        order.setEquipment(machine);
        order.setType(WorkOrderType.PREVENTIVE);

        service.complete(1L, "", null, null);

        assertThat(machine.getNextMaintenanceDue()).isEqualTo(due);
    }

    @Test
    void repairsDoNotCountAsScheduledMaintenance() {
        Equipment machine = new Equipment();
        machine.setMaintenanceIntervalDays(90);
        order.setEquipment(machine);
        order.setType(WorkOrderType.CORRECTIVE);

        service.complete(1L, "", null, null);

        assertThat(machine.getLastMaintenanceDate()).isNull();
        assertThat(machine.getNextMaintenanceDue()).isNull();
    }

    @Test
    void cancelingMarksTheOrderCancelled() {
        assertThat(service.cancel(1L).getStatus()).isEqualTo(WorkOrderStatus.CANCELLED);
    }

    @ParameterizedTest
    @EnumSource(value = WorkOrderStatus.class, names = {"COMPLETED", "CANCELLED"})
    void finishedOrdersCannotBeStartedCompletedOrCancelled(WorkOrderStatus finished) {
        order.setWorkOrderNumber("WO-1");
        order.setStatus(finished);
        String message = "Work order WO-1 is already " + finished.name().toLowerCase() + ".";

        assertThatThrownBy(() -> service.startWork(1L)).hasMessage(message);
        assertThatThrownBy(() -> service.complete(1L, "", null, null)).hasMessage(message);
        assertThatThrownBy(() -> service.cancel(1L)).hasMessage(message);

        assertThat(order.getStatus()).isEqualTo(finished);
        verify(repository, never()).save(any());
    }

    @Test
    void startingTwiceKeepsTheOriginalStartTime() {
        LocalDateTime started = LocalDateTime.now().minusHours(2);
        order.setWorkOrderNumber("WO-1");
        order.setStatus(WorkOrderStatus.IN_PROGRESS);
        order.setStartedAt(started);

        assertThatThrownBy(() -> service.startWork(1L)).hasMessage("Work order WO-1 is already in progress.");

        assertThat(order.getStartedAt()).isEqualTo(started);
    }

    @Test
    void ordersOnHoldCanBeResumed() {
        order.setStatus(WorkOrderStatus.ON_HOLD);

        assertThat(service.startWork(1L).getStatus()).isEqualTo(WorkOrderStatus.IN_PROGRESS);
    }

    @Test
    void unknownOrdersAreRejected() {
        assertThatThrownBy(() -> service.startWork(99L)).hasMessage("Work order not found: 99");
    }
}
