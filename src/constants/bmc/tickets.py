"""Statuses, default values and limits of incidents and work orders."""

from __future__ import annotations

import re
from typing import Final

from constants.bmc.fields import (
    AR_FIELD_INCIDENT_REPORTER_EMAIL,
    AR_FIELD_INCIDENT_RESOLUTION,
    AR_FIELD_INCIDENT_STATUS_REASON,
    AR_FIELD_WO_CUSTOMER_EMAIL,
    AR_FIELD_WORK_ORDER_RESOLUTION,
    AR_FIELD_WORK_ORDER_STATUS_REASON,
    AR_FIELDS_INCIDENT_PERSON_NAMES,
    AR_FIELDS_WORK_ORDER_PERSON_NAMES,
)
from type_defs.enums.bmc import TicketType
from type_defs.enums.bmc_status import IncidentStatus, WorkOrderStatus
from type_defs.models.bmc.ticket_lookup import TicketLookupFields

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


DEFAULT_WORK_ORDER_CLOSE_OWNERSHIP_DESCRIPTION: Final[str] = "Rest API: Toma de propiedad previa al cierre"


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


# A ticket number is ``INC`` (incident) or ``WO`` (work order) followed by digits; ``prefix`` tells the kind.
TICKET_NUMBER_PATTERN: Final[re.Pattern[str]] = re.compile(r'^(?P<prefix>WO|INC)(?P<digits>\d{1,20})$')


# What the ticket lookup returns at most (see ``services.bmc.ticket_lookup``).
LOOKUP_MAX_NOTES: Final[int] = 10


LOOKUP_NOTE_MAX_CHARS: Final[int] = 500


LOOKUP_RESOLUTION_MAX_CHARS: Final[int] = 500


# Notes asked to BMC (newest first) before the agent's own and the empty ones are dropped.
LOOKUP_FETCH_LIMIT: Final[int] = 50


# Notes that start like this were written by this agent (or by the mailer through it), not by the help desk.
OWN_NOTE_PREFIXES: Final[tuple[str, ...]] = (
    'Rest API:',
    'Archivos del correo adjuntos',
    'El usuario consultó el estado',
    'Se respondió al usuario con la fuente oficial',
)


INCIDENT_CLOSED_STATUSES: Final[frozenset[str]] = frozenset({IncidentStatus.RESOLVED, IncidentStatus.CLOSED})


WORK_ORDER_CLOSED_STATUSES: Final[frozenset[str]] = frozenset({WorkOrderStatus.COMPLETED, WorkOrderStatus.CLOSED})


# A ticket in one of these statuses is no longer open (``abierto`` is false).
INCIDENT_FINISHED_STATUSES: Final[frozenset[str]] = frozenset(
    {IncidentStatus.RESOLVED, IncidentStatus.CLOSED, IncidentStatus.CANCELLED},
)


WORK_ORDER_FINISHED_STATUSES: Final[frozenset[str]] = frozenset(
    {WorkOrderStatus.COMPLETED, WorkOrderStatus.CLOSED, WorkOrderStatus.CANCELLED, WorkOrderStatus.REJECTED},
)


INCIDENT_STATUS_LABELS: Final[dict[str, str]] = {
    IncidentStatus.NEW: 'Nuevo',
    IncidentStatus.ASSIGNED: 'Asignado',
    IncidentStatus.IN_PROGRESS: 'En curso',
    IncidentStatus.PENDING: 'Pendiente',
    IncidentStatus.RESOLVED: 'Resuelto',
    IncidentStatus.CLOSED: 'Cerrado',
    IncidentStatus.CANCELLED: 'Cancelado',
}


WORK_ORDER_STATUS_LABELS: Final[dict[str, str]] = {
    WorkOrderStatus.ASSIGNED: 'Asignado',
    WorkOrderStatus.PENDING: 'Pendiente',
    WorkOrderStatus.WAITING_APPROVAL: 'En espera de aprobación',
    WorkOrderStatus.PLANNING: 'En planificación',
    WorkOrderStatus.IN_PROGRESS: 'En curso',
    WorkOrderStatus.COMPLETED: 'Completado',
    WorkOrderStatus.REJECTED: 'Rechazado',
    WorkOrderStatus.CANCELLED: 'Cancelado',
    WorkOrderStatus.CLOSED: 'Cerrado',
}


LOOKUP_FIELDS_BY_TYPE: Final[dict[TicketType, TicketLookupFields]] = {
    TicketType.INCIDENT: TicketLookupFields(
        email=AR_FIELD_INCIDENT_REPORTER_EMAIL,
        status_reason=AR_FIELD_INCIDENT_STATUS_REASON,
        resolution=AR_FIELD_INCIDENT_RESOLUTION,
        person_names=AR_FIELDS_INCIDENT_PERSON_NAMES,
        closed_statuses=INCIDENT_CLOSED_STATUSES,
        finished_statuses=INCIDENT_FINISHED_STATUSES,
        status_labels=INCIDENT_STATUS_LABELS,
    ),
    TicketType.WORK_ORDER: TicketLookupFields(
        email=AR_FIELD_WO_CUSTOMER_EMAIL,
        status_reason=AR_FIELD_WORK_ORDER_STATUS_REASON,
        resolution=AR_FIELD_WORK_ORDER_RESOLUTION,
        person_names=AR_FIELDS_WORK_ORDER_PERSON_NAMES,
        closed_statuses=WORK_ORDER_CLOSED_STATUSES,
        finished_statuses=WORK_ORDER_FINISHED_STATUSES,
        status_labels=WORK_ORDER_STATUS_LABELS,
    ),
}
