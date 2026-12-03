"""Shared agent state (used in the HTTP service).

By default (``allow_concurrent_turns=True``, see ``HTTP_ALLOW_CONCURRENT_TURNS``)
several HTTP/A2A turns can run in parallel: each one is already isolated by its own
``chat_id``/``thread_id`` in the checkpointer, so running them at the same time does
not mix state between different conversations. With ``allow_concurrent_turns=False`` it is
one run per turn: a new turn is rejected while one is in progress. In both cases an
internal counter (``try_begin_task``/``end_task``) keeps the count of active turns,
so ``status`` only goes back to ``UP`` when the last one ends.
"""

from __future__ import annotations

from type_defs import StatusAgent


class AgentState:
    """Estado compartido del agente (uso en servicio HTTP)."""

    def __init__(self) -> None:
        self._status: StatusAgent = "DOWN"
        self._shutdown_requested = False
        self._active_tasks = 0
        self._allow_concurrent_turns = True

    @property
    def status(self) -> StatusAgent:
        """Obtener el estado actual del agente."""
        return self._status

    def set_status(self, value: StatusAgent) -> None:
        """Set the agent's current state and reset the count of turns in progress.

        Reserved for external transitions (agent start/stop, tests); individual
        turns are recorded with ``try_begin_task``/``end_task``, which do not
        go through here.
        """
        self._status = value
        self._active_tasks = 0

    @property
    def shutdown_requested(self) -> bool:
        """Check whether the agent's stop has been requested."""
        return self._shutdown_requested

    def request_shutdown(self) -> None:
        """Solicitar la parada del agente."""
        self._shutdown_requested = True

    def clear_shutdown_requested(self) -> None:
        """Clear the stop request (e.g. when starting again)."""
        self._shutdown_requested = False

    @property
    def allow_concurrent_turns(self) -> bool:
        """Si True, varios turnos pueden correr a la vez (``HTTP_ALLOW_CONCURRENT_TURNS``)."""
        return self._allow_concurrent_turns

    def set_allow_concurrent_turns(self, value: bool) -> None:
        """Set the concurrency policy (set once when the agent starts)."""
        self._allow_concurrent_turns = value

    def try_begin_task(self) -> bool:
        """Try to reserve a new turn; return whether it was registered.

        With ``allow_concurrent_turns=False`` and a turn already in progress, it registers
        nothing and returns ``False``. Otherwise it adds to the internal counter, sets the
        state to ``DOING_TASK`` and returns ``True``. With no ``await`` in between, the
        operation is atomic with respect to other coroutines of the same asyncio loop.
        """
        if self._active_tasks > 0 and not self._allow_concurrent_turns:
            return False
        self._active_tasks += 1
        self._status = "DOING_TASK"
        return True

    def end_task(self) -> None:
        """Record the end of a turn; goes back to UP only when none is left in progress."""
        self._active_tasks = max(0, self._active_tasks - 1)
        if self._active_tasks == 0 and not self._shutdown_requested:
            self._status = "UP"


agent_state = AgentState()
