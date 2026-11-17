"""
Event Types Registry for CarePulse Domain Events.
"""

class EventType:
    # Phase 1: Intake
    ENCOUNTER_STARTED = "encounter.started"
    INTAKE_COMPLETED = "intake.completed"

    # Phase 2: Diagnosis
    CONDITION_PROPOSED = "condition.proposed"
    CONDITION_CONFIRMED = "condition.confirmed"  # GATE_3

    # Phase 3: Treatment
    CARE_PLAN_PROPOSED = "care_plan.proposed"
    CARE_PLAN_APPROVED = "care_plan.approved"    # GATE_4
    MEDICATION_ORDER_CREATED = "medication.order_created"
    NURSING_TASK_SCHEDULED = "nursing.task_scheduled"

    # Phase 4: Monitoring
    OBSERVATION_RECORDED = "observation.recorded"
    DELTA_ANALYZED = "delta.analyzed"
    CARE_PLAN_REVISED = "care_plan.revised"      # GATE_6

    # Phase 5: Discharge
    DISCHARGE_INITIATED = "discharge.initiated"
    DISCHARGE_SIGNED = "discharge.signed"        # GATE_5
    ENCOUNTER_COMPLETED = "encounter.completed"

