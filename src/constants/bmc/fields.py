"""Names of the BMC Helix AR fields."""

from __future__ import annotations

from typing import Final

DETAIL_DESCRIPTION_FIELD: Final[str] = "Detailed Description"


CATEGORIZATION_TIER_1_FIELD: Final[str] = "Categorization Tier 1"


CATEGORIZATION_TIER_2_FIELD: Final[str] = "Categorization Tier 2"


AR_FIELD_WORK_ORDER_ID: Final[str] = "Work Order ID"

# Resolution method lives only on ``WOI:WorkOrder`` (the Interface form does not expose it).
AR_FIELD_WORK_ORDER_RESOLUTION_METHOD: Final[str] = "AA_ResolutionMethod_WO"


AR_FIELD_ASSIGNEE: Final[str] = "Assignee"

# Who a work order is assigned to (the incident form calls it ``Assignee``).
AR_FIELD_WORK_ORDER_ASSIGNEE: Final[str] = "ASCHG"


AR_FIELD_INCIDENT_NUMBER: Final[str] = "Incident Number"


AR_FIELD_REQUEST_ID: Final[str] = "Request ID"


AR_FIELD_WORK_ORDER_ID_RESPONSE: Final[str] = "WorkOrder_ID"


AR_FIELD_STATUS: Final[str] = "Status"


AR_FIELD_SUBMITTER: Final[str] = "Submitter"


AR_FIELD_CATEGORIZATION_TIER_1: Final[str] = "Categorization Tier 1"


AR_FIELD_CATEGORIZATION_TIER_2: Final[str] = "Categorization Tier 2"


# CTM:People (reporter identity lookup by email — see services.bmc.person_lookup)
AR_FIELD_PEOPLE_LOGIN_ID: Final[str] = "Remedy Login ID"


AR_FIELD_PEOPLE_FIRST_NAME: Final[str] = "First Name"


AR_FIELD_PEOPLE_LAST_NAME: Final[str] = "Last Name"


AR_FIELD_PEOPLE_EMAIL: Final[str] = "Internet E-mail"


# Whether the person is active ("Enabled"; other values: "Offline", "Obsolete", ...). The field name is
# not in BMC's public docs and still has to be confirmed against the real instance (GET a person
# without ``fields`` and look for the one that says "Enabled"); this is the only place it is defined.
AR_FIELD_PEOPLE_STATUS: Final[str] = "Profile Status"


# Requester-email fields used to list tickets by requester (verified empirically
# against BMC: each form stores the raw reporter_email in a different field — WO
# keeps it on the fixed "Customer" identity's email field, INC keeps it on its own
# "Internet E-mail"; neither is the CTM:People-resolved login id).
AR_FIELD_WO_CUSTOMER_EMAIL: Final[str] = "Customer Internet E-mail"


AR_FIELD_INCIDENT_REPORTER_EMAIL: Final[str] = "Internet E-mail"


# Assigned-group fields for reading back a ticket's current group (not the same field
# used to *set* it at creation). For incidents, "Assigned Group" round-trips correctly —
# same alias as CreateIncidentValues.assigned_group. For work orders, the create-time
# alias ("Support Group Name", CreateWorkOrderValues.assigned_group) does NOT round-trip:
# verified empirically against BMC that reading it back always shows the fixed desk
# default ("SOPORTE MESA DE SERVICIO") regardless of what was requested at creation,
# while "ASGRP" (BMC's internal assignment-engine field) does reflect the real group.
AR_FIELD_WORK_ORDER_ASGRP: Final[str] = "ASGRP"


AR_FIELD_INCIDENT_ASSIGNED_GROUP: Final[str] = "Assigned Group"


AR_ACTION_CREATE: Final[str] = "CREATE"


AR_Z1D_ACTION_CREATE: Final[str] = "CREATE"


AR_Z1D_ACTION_FIELD_WO: Final[str] = "z1D_Action"


AR_Z1D_ACTION_FIELD_WORK_INFO: Final[str] = "z1D Action"


# A work log entry (``WOI:WorkInfo`` / ``HPD:WorkLog``) holds up to three attachments, one per field.
WORK_LOG_ATTACHMENT_FIELDS: Final[tuple[str, ...]] = ("z2AF Work Log01", "z2AF Work Log02", "z2AF Work Log03")


# Fields the lookup for another service reads from a ticket (names checked against BMC QA on 2026-12-04).
AR_FIELD_INCIDENT_STATUS_REASON: Final[str] = "Status_Reason"


AR_FIELD_WORK_ORDER_STATUS_REASON: Final[str] = "Status Reason"


AR_FIELD_INCIDENT_RESOLUTION: Final[str] = "Resolution"


AR_FIELD_WORK_ORDER_RESOLUTION: Final[str] = "Resolution_wo"


# Name parts of the people on a ticket; the lookup masks them in the notes it returns.
AR_FIELDS_INCIDENT_PERSON_NAMES: Final[tuple[str, ...]] = (
    "First Name",
    "Last Name",
    "Direct Contact First Name",
    "Direct Contact Last Name",
    "Assignee",
)


AR_FIELDS_WORK_ORDER_PERSON_NAMES: Final[tuple[str, ...]] = (
    "First Name",
    "Last Name",
    "Customer First Name",
    "Customer Middle Name",
    "Customer Last Name",
)


# Work log (note) fields, the same names in ``HPD:WorkLog`` and ``WOI:WorkInfo``; each form links to its ticket
# through its own number field.
AR_FIELD_WORK_LOG_TEXT: Final[str] = "Detailed Description"


AR_FIELD_WORK_LOG_VIEW_ACCESS: Final[str] = "View Access"


AR_FIELD_WORK_LOG_SECURE: Final[str] = "Secure Work Log"


AR_FIELD_WORK_LOG_TYPE: Final[str] = "Work Log Type"


AR_FIELD_WORK_LOG_SUBMIT_DATE: Final[str] = "Submit Date"


AR_FIELD_WORK_LOG_SUBMITTER: Final[str] = "Submitter"


AR_FIELD_WORK_LOG_AUTHOR_NAME: Final[str] = "Work Log Submitter"
