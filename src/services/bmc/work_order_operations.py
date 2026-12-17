"""Work order write operations shared by agent tools."""

import logging
from collections.abc import Awaitable, Callable, Sequence

from commons.bmc.ar_query_builder import ArQueryBuilder
from commons.bmc.entry_values_mapper import EntryValuesMapper
from commons.bmc.guarded_write import run_guarded_write, work_log_fields
from commons.bmc.multipart_builder import MultipartBuilder
from commons.bmc.ticket_guards import require_submitter, resolve_ticket_state_from_search
from constants.bmc.fields import (
    AR_FIELD_REQUEST_ID,
    AR_FIELD_WORK_ORDER_ASSIGNEE,
    AR_FIELD_WORK_ORDER_ID,
    AR_FIELD_WORK_ORDER_RESOLUTION_METHOD,
)
from constants.bmc.messages import (
    USER_ERROR_MESSAGE_WORK_ORDER_NOT_FOUND,
    USER_ERROR_MESSAGE_WORK_ORDER_REQUEST_ID_MISSING,
)
from constants.bmc.ticket_source import RESOLUTION_METHOD_BY_SOURCE
from constants.bmc.tickets import (
    DEFAULT_WORK_ORDER_CLOSE_FINAL_STATUS,
    DEFAULT_WORK_ORDER_CLOSE_IN_PROGRESS_DESCRIPTION,
    DEFAULT_WORK_ORDER_CLOSE_INTERMEDIATE_STATUS,
    DEFAULT_WORK_ORDER_CLOSE_OWNERSHIP_DESCRIPTION,
    DEFAULT_WORK_ORDER_UPDATE_STATUS,
)
from exception.mcp import MCPClientError
from services.bmc.handler_context import TicketHandlerContext
from type_defs.enums.ticket_source import TicketSource
from type_defs.models.bmc.ar_api import parse_entry_list
from type_defs.models.bmc.ar_values import (
    CloseWorkOrderValues,
    UpdateWorkOrderStatusValues,
    WorkInfoWorkOrderValues,
)
from type_defs.models.bmc.inputs import (
    AddWorkOrderAttachmentInput,
    AddWorkOrderNoteInput,
    CloseWorkOrderInput,
    UpdateWorkOrderStatusInput,
)
from type_defs.models.bmc.json_types import JsonValue
from type_defs.models.bmc.outputs import BaseOutput
from type_defs.models.bmc.ticket_state import TicketState

logger = logging.getLogger(__name__)


class WorkOrderOperations:
    """Resolve work orders and run multi-step BMC write flows."""

    def __init__(self, handler: TicketHandlerContext) -> None:
        self._handler = handler

    async def resolve_ticket_state(self, work_order_id: str) -> tuple[TicketState | None, BaseOutput | None]:
        """Look up Request ID, Status, and Submitter for a Work Order ID.

        Parameters
        ----------
        work_order_id : str
            Work Order ID to search.

        Returns
        -------
        tuple[TicketState | None, BaseOutput | None]
            ``(state, None)`` on success; ``(None, error_output)`` on failure.
        """
        return await resolve_ticket_state_from_search(
            self._handler.client.search_work_order(work_order_id),
            not_found_message=USER_ERROR_MESSAGE_WORK_ORDER_NOT_FOUND.format(work_order_id=work_order_id),
            request_id_missing_message=USER_ERROR_MESSAGE_WORK_ORDER_REQUEST_ID_MISSING,
            assignee_field=AR_FIELD_WORK_ORDER_ASSIGNEE,
        )

    async def _guarded_write(
        self,
        work_order_id: str,
        action: Callable[[TicketState], Awaitable[BaseOutput]],
        extra_guard: Callable[[TicketState], BaseOutput | None] | None = None,
    ) -> BaseOutput:
        """Run ``action`` on a work order after the common write guards (see ``run_guarded_write``)."""
        return await run_guarded_write(
            self._handler,
            resolve=lambda: self.resolve_ticket_state(work_order_id),
            missing_message=USER_ERROR_MESSAGE_WORK_ORDER_REQUEST_ID_MISSING,
            action=action,
            extra_guard=extra_guard,
        )

    async def add_note(self, data: AddWorkOrderNoteInput) -> BaseOutput:
        """Post a work log note without attachment, after guard checks.

        Parameters
        ----------
        data : AddWorkOrderNoteInput
            Validated tool input.

        Returns
        -------
        BaseOutput
            Success or error output for the tool.
        """
        async def post(_state: TicketState) -> BaseOutput:
            values = WorkInfoWorkOrderValues(work_order_id=data.work_order_id, **work_log_fields(data))
            await self._handler.client.post_work_info(MultipartBuilder.build(values))
            logger.info("add_work_order_note ok work_order_id=%s", data.work_order_id)
            return BaseOutput(success=True, message=f"Nota añadida a {data.work_order_id}.")

        return await self._guarded_write(data.work_order_id, post)

    async def add_attachment(self, data: AddWorkOrderAttachmentInput) -> BaseOutput:
        """Post a work log with file attachment, after guard checks.

        Parameters
        ----------
        data : AddWorkOrderAttachmentInput
            Validated tool input.

        Returns
        -------
        BaseOutput
            Success or error output for the tool.
        """
        async def post(_state: TicketState) -> BaseOutput:
            attachment = self._handler.load_attachment(data.file_path)
            values = WorkInfoWorkOrderValues(work_order_id=data.work_order_id, **work_log_fields(data))
            await self._handler.client.post_work_info(MultipartBuilder.build(values, [attachment]))
            logger.info("add_work_order_attachment ok work_order_id=%s", data.work_order_id)
            return BaseOutput(success=True, message=f"Adjunto añadido a {data.work_order_id}.")

        return await self._guarded_write(data.work_order_id, post)

    async def add_attachment_batch(
        self, work_order_id: str, files: Sequence[tuple[str, str]], note_text: str
    ) -> BaseOutput:
        """Post ONE work log note carrying up to three files, after guard checks.

        Parameters
        ----------
        work_order_id : str
            Target Work Order ID.
        files : Sequence[tuple[str, str]]
            ``(file path, name BMC must show)`` pairs, at most three.
        note_text : str
            Text of the single note.

        Returns
        -------
        BaseOutput
            Success or error output (a failed read of any file fails the whole note).
        """
        async def post(_state: TicketState) -> BaseOutput:
            attachments = [self._handler.load_attachment(path, display_name=name) for path, name in files]
            values = WorkInfoWorkOrderValues(
                work_order_id=work_order_id,
                **work_log_fields(AddWorkOrderNoteInput(work_order_id=work_order_id, note_text=note_text)),
            )
            await self._handler.client.post_work_info(MultipartBuilder.build(values, attachments))
            logger.info("add_work_order_attachment_batch ok work_order_id=%s files=%d", work_order_id, len(files))
            return BaseOutput(success=True, message=f"{len(files)} adjunto(s) añadido(s) a {work_order_id}.")

        return await self._guarded_write(work_order_id, post)

    async def update_status(self, data: UpdateWorkOrderStatusInput) -> BaseOutput:
        """PUT work order status using Request ID from search, after guard checks.

        Parameters
        ----------
        data : UpdateWorkOrderStatusInput
            Validated tool input.

        Returns
        -------
        BaseOutput
            Success or error output for the tool.
        """
        async def put(state: TicketState) -> BaseOutput:
            values = UpdateWorkOrderStatusValues(description=data.description, status=data.status)
            await self._handler.client.update_work_order(state.request_id, EntryValuesMapper.wrap_entry_body(values))
            return BaseOutput(success=True, message=f"Estado actualizado para {data.work_order_id}.")

        return await self._guarded_write(data.work_order_id, put)

    async def _post_close_note(self, work_order_id: str, note_text: str) -> None:
        """Post a work log note documenting one step of the close flow.

        BMC's ``Description`` field on ``WOI:WorkOrderInterface`` doubles as the ticket's
        title, so each PUT of ``close`` overwrites it; a work log note is the only way to
        leave a visible, non-overwritten trail of what happened at each step.

        Parameters
        ----------
        work_order_id : str
            Target Work Order ID.
        note_text : str
            Work log detailed description text.
        """
        values = WorkInfoWorkOrderValues(
            work_order_id=work_order_id,
            detailed_description=note_text,
        )
        work_info_body = MultipartBuilder.build(values)
        await self._handler.client.post_work_info(work_info_body)

    async def _set_resolution_method(self, work_order_id: str, source: TicketSource) -> None:
        """Set the resolution method, a field that only the ``WOI:WorkOrder`` form exposes.

        The Interface form used for every other write does not have it, so this looks the
        entry up on ``WOI:WorkOrder`` by Work Order ID and updates it there.

        Parameters
        ----------
        work_order_id : str
            Work Order ID whose resolution method is set.
        source : TicketSource
            Source of the close request; its resolution method is the one written.

        Raises
        ------
        MCPClientError
            When the entry is not found or BMC rejects the request.
        """
        client = self._handler.client
        form = self._handler.settings.form_wo_full
        qualification = ArQueryBuilder.equals(AR_FIELD_WORK_ORDER_ID, work_order_id)
        found = parse_entry_list(await client.get_json(client.entry_path(form), params={'q': qualification}))
        if not found.entries:
            raise MCPClientError(USER_ERROR_MESSAGE_WORK_ORDER_REQUEST_ID_MISSING)
        request_id = found.entries[0].values.get_str(AR_FIELD_REQUEST_ID)
        method = RESOLUTION_METHOD_BY_SOURCE[source]
        body: dict[str, JsonValue] = {'values': {AR_FIELD_WORK_ORDER_RESOLUTION_METHOD: method}}
        await client.put_json(client.entry_path(form, request_id), json_body=body)

    async def _in_progress_values(self, state: TicketState) -> UpdateWorkOrderStatusValues:
        """Build the first PUT of a close: In Progress, taking the ticket only when nobody has it.

        BMC refuses to complete a work order without an assignee. When BMC's assignment engine (or a person) already
        gave it one, that person is kept; otherwise the agent takes it with its own name.

        Parameters
        ----------
        state : TicketState
            Current state of the work order.

        Returns
        -------
        UpdateWorkOrderStatusValues
            Values of the In Progress PUT, with ``ASCHG`` only when the agent takes ownership.

        Raises
        ------
        MCPClientError
            When the agent's own name cannot be resolved.
        """
        if state.assignee:
            return UpdateWorkOrderStatusValues(
                description=DEFAULT_WORK_ORDER_CLOSE_IN_PROGRESS_DESCRIPTION,
                status=DEFAULT_WORK_ORDER_UPDATE_STATUS,
            )
        return UpdateWorkOrderStatusValues(
            description=DEFAULT_WORK_ORDER_CLOSE_OWNERSHIP_DESCRIPTION,
            status=DEFAULT_WORK_ORDER_UPDATE_STATUS,
            aschg=await self._handler.assignee_name(),
        )

    async def close(self, data: CloseWorkOrderInput) -> BaseOutput:
        """Close a work order: PUT In Progress, then 2x (PUT status + work log note).

        Steps: In Progress (taking ownership with the agent's own name, ``ASCHG``, only when the ticket has no
        assignee), resolution method (a separate PUT on ``WOI:WorkOrder``), Completed, Closed. Does not require the
        ticket to already be ``In Progress``. Only rejects tickets already ``Closed`` and tickets not
        opened by this agent's own BMC user (``Submitter``), before issuing any write. The
        Completed and Closed PUTs are each followed by a work log note with the same text,
        since ``Description`` doubles as the ticket's title and gets overwritten by the next
        PUT; the In Progress PUT does not get a note.

        Parameters
        ----------
        data : CloseWorkOrderInput
            Validated tool input.

        Returns
        -------
        BaseOutput
            Success or error output for the tool.
        """
        async def close_flow(state: TicketState) -> BaseOutput:
            client = self._handler.client
            in_progress = await self._in_progress_values(state)
            await client.update_work_order(state.request_id, EntryValuesMapper.wrap_entry_body(in_progress))
            await self._set_resolution_method(data.work_order_id, data.source)
            intermediate = UpdateWorkOrderStatusValues(
                description=data.intermediate_description,
                status=DEFAULT_WORK_ORDER_CLOSE_INTERMEDIATE_STATUS,
            )
            await client.update_work_order(state.request_id, EntryValuesMapper.wrap_entry_body(intermediate))
            await self._post_close_note(data.work_order_id, data.intermediate_description)
            close_values = CloseWorkOrderValues(
                description=data.final_description,
                status=DEFAULT_WORK_ORDER_CLOSE_FINAL_STATUS,
            )
            await client.update_work_order(state.request_id, EntryValuesMapper.wrap_entry_body(close_values))
            await self._post_close_note(data.work_order_id, data.final_description)
            logger.info("close_work_order ok work_order_id=%s", data.work_order_id)
            return BaseOutput(success=True, message=f"Orden de trabajo {data.work_order_id} cerrada.")

        return await self._guarded_write(
            data.work_order_id,
            close_flow,
            extra_guard=lambda state: require_submitter(state.submitter, self._handler.settings.username),
        )
