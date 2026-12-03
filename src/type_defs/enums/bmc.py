"""Closed sets of BMC values: reasons why a file of the shared folder is not uploaded."""

from enum import StrEnum


class StagedSkipReason(StrEnum):
    """Why a file of the shared folder was not uploaded to the ticket."""

    TOO_LARGE = 'too_large'
    MISSING = 'missing'
    INVALID_NAME = 'invalid_name'
    NOT_ALLOWED = 'not_allowed'
    INVALID_TYPE = 'invalid_type'
    DISCARDED = 'discarded'
