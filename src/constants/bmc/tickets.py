"""Statuses, default values and limits of incidents and work orders."""

from __future__ import annotations

from typing import Final

from type_defs.enums.bmc_status import IncidentStatus, WorkOrderStatus

MAX_TICKETS_BY_EMAIL_RESULTS: Final[int] = 30


IN_PROGRESS_STATUS: Final[str] = "In Progress"


# HPD:IncidentInterface field "Description" (AR field id 1000000000, shared with
# HPD:IncidentInterface_Create) rejects the request outright above this length:
# "Value does not fall within the limits specified for the field... Maximum length -100".
INCIDENT_DESCRIPTION_MAX_LENGTH: Final[int] = 100


PEOPLE_STATUS_ENABLED: Final[str] = "enabled"


DEFAULT_WORK_LOG_TYPE: Final[str] = "General Information"


DEFAULT_VIEW_ACCESS: Final[str] = "Public"


DEFAULT_SECURE_WORK_LOG: Final[str] = "No"


WORK_ORDER_STATUSES: Final[tuple[str, ...]] = tuple(status.value for status in WorkOrderStatus)


INCIDENT_STATUSES: Final[tuple[str, ...]] = tuple(status.value for status in IncidentStatus)


DEFAULT_WORK_ORDER_STATUS: Final[str] = "Assigned"


DEFAULT_WORK_ORDER_UPDATE_STATUS: Final[str] = IN_PROGRESS_STATUS


DEFAULT_WORK_ORDER_CLOSE_IN_PROGRESS_DESCRIPTION: Final[str] = "Rest API: Cambio de estado previo al cierre"


DEFAULT_WORK_ORDER_CLOSE_INTERMEDIATE_STATUS: Final[str] = "Completed"


DEFAULT_WORK_ORDER_CLOSE_FINAL_STATUS: Final[str] = "Closed"


DEFAULT_INCIDENT_STATUS: Final[str] = "Assigned"


DEFAULT_INCIDENT_CLOSE_INTERMEDIATE_STATUS: Final[str] = IN_PROGRESS_STATUS


DEFAULT_INCIDENT_CLOSE_FINAL_STATUS: Final[str] = "Resolved"


DEFAULT_INCIDENT_CLOSE_STATUS_REASON: Final[str] = "Closing"


TICKET_STATUS_CLOSED: Final[str] = "Closed"


INCIDENT_FIXED_IMPACT: Final[str] = "1-Extensive/Widespread"


INCIDENT_FIXED_URGENCY: Final[str] = "1-Critical"


# TEMPORARY WORKAROUND: BMC leaves the operational category (Categorization Tier 1/2) empty in
# HPD:IncidentInterface_Create for some valid combinations of the Maya catalog, without raising
# an error. 'Administracion de TI'/'Seguridad' is the only combination manually confirmed in BMC
# so far (see bmc-mcp's docs/CHANGELOG.md). Remove this default and the associated check in
# IncidentOperations.create() as soon as BMC/ITSM confirm which combinations the creation form
# accepts.
DEFAULT_INCIDENT_CATEGORIZATION_FALLBACK_TIER_1: Final[str] = "Administracion de TI"


DEFAULT_INCIDENT_CATEGORIZATION_FALLBACK_TIER_2: Final[str] = "Seguridad"


DEFAULT_INCIDENT_CATEGORIZATION_FALLBACK_NOTE: Final[str] = (
    "Rest API: BMC no completó la categoría operacional al crear el incidente. "
    "Se aplicó por defecto Administracion de TI > Seguridad."
)
