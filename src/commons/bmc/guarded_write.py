"""Shared skeleton of the guarded ticket writes (incidents and work orders)."""

import logging
from collections.abc import Awaitable, Callable

from commons.bmc.ticket_guards import require_not_closed
from exception.mcp import MCPClientError
from type_defs.models.bmc.inputs import WorkLogInput
from type_defs.models.bmc.outputs import BaseOutput
from type_defs.models.bmc.ticket_state import TicketState
from type_defs.ports.bmc import WriteGate

logger = logging.getLogger(__name__)


async def _resolve_state(
    handler: WriteGate,
    resolve: Callable[[], Awaitable[tuple[TicketState | None, BaseOutput | None]]],
    missing_message: str,
) -> TicketState | BaseOutput:
    """Return the ticket state, or the rejection when writes are disabled or the ticket cannot be resolved."""
    blocked = handler.ensure_write_allowed()
    if blocked is not None:
        logger.warning('write rejected: writes are disabled (BMC_ALLOW_WRITE)')
        return blocked
    state, error = await resolve()
    if error is not None or state is None:
        logger.warning('write rejected: ticket could not be resolved')
        return error or BaseOutput(success=False, message=missing_message)
    return state


async def _guard(
    handler: WriteGate,
    resolve: Callable[[], Awaitable[tuple[TicketState | None, BaseOutput | None]]],
    missing_message: str,
    extra_guard: Callable[[TicketState], BaseOutput | None] | None,
) -> TicketState | BaseOutput:
    """Return the ticket state when every guard passes, or the first rejection."""
    resolved = await _resolve_state(handler, resolve, missing_message)
    if isinstance(resolved, BaseOutput):
        return resolved
    rejection = require_not_closed(resolved.status)
    if rejection is None and extra_guard is not None:
        rejection = extra_guard(resolved)
    if rejection is not None:
        logger.warning('write rejected by guard: status=%s', resolved.status)
        return rejection
    return resolved


async def run_guarded_write(
    handler: WriteGate,
    *,
    resolve: Callable[[], Awaitable[tuple[TicketState | None, BaseOutput | None]]],
    missing_message: str,
    action: Callable[[TicketState], Awaitable[BaseOutput]],
    extra_guard: Callable[[TicketState], BaseOutput | None] | None = None,
) -> BaseOutput:
    """Run one write on a ticket after the common guards.

    Order: writes enabled (nothing is searched when they are not), ticket resolved, ticket not
    ``Closed``, optional ``extra_guard``; then ``action``. A BMC client error raised by ``action``
    becomes a failed output.

    Parameters
    ----------
    handler : WriteGate
        Tool handler; its ``ensure_write_allowed`` decides whether writes are enabled.
    resolve : Callable[[], Awaitable[tuple[TicketState | None, BaseOutput | None]]]
        Looks the ticket up. It is a callable so that nothing runs when writes are disabled.
    missing_message : str
        Error message when ``resolve`` returns neither a state nor an error.
    action : Callable[[TicketState], Awaitable[BaseOutput]]
        The BMC calls to perform; returns the success output.
    extra_guard : Callable[[TicketState], BaseOutput | None] | None, optional
        Additional rejection rule (for example ownership), checked after the closed-ticket guard.

    Returns
    -------
    BaseOutput
        The first guard rejection, the failed output of a BMC error, or the output of ``action``.
    """
    outcome = await _guard(handler, resolve, missing_message, extra_guard)
    if isinstance(outcome, BaseOutput):
        return outcome
    try:
        return await action(outcome)
    except MCPClientError as exc:
        logger.warning('write failed in BMC: status_code=%s', exc.status_code)
        return BaseOutput(success=False, message=exc.message)


def work_log_fields(data: WorkLogInput) -> dict[str, str]:
    """Return the work log fields of a note input as keyword arguments for the AR values models.

    Parameters
    ----------
    data : WorkLogInput
        Note input of an incident or a work order.

    Returns
    -------
    dict[str, str]
        ``work_log_type``, ``view_access``, ``secure_work_log`` and ``detailed_description``.
    """
    return {
        'work_log_type': data.work_log_type,
        'view_access': data.view_access,
        'secure_work_log': data.secure_work_log,
        'detailed_description': data.note_text,
    }
