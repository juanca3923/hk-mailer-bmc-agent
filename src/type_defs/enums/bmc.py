"""Closed sets of BMC values: ticket kinds and reasons why a file of the shared folder is not uploaded."""

from enum import StrEnum


class StagedSkipReason(StrEnum):
    """Why a file of the shared folder was not uploaded to the ticket."""

    TOO_LARGE = 'too_large'
    MISSING = 'missing'
    INVALID_NAME = 'invalid_name'
    NOT_ALLOWED = 'not_allowed'
    INVALID_TYPE = 'invalid_type'
    DISCARDED = 'discarded'


class TicketType(StrEnum):
    """Kind of BMC ticket, told apart by its number prefix."""

    INCIDENT = 'incident'
    WORK_ORDER = 'work_order'
