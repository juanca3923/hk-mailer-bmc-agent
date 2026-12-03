"""``AgentRunner`` turns: how a graph result, a cancellation or a failure ends up persisted and reported.

The persistence steps (``prepare_turn`` and ``finish_turn_*``) are replaced by recorders; what is fixed here is the
orchestration around them, for the non-streaming and the streaming turn.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage

from agent.runtime import runner as runner_module
from agent.runtime.runner import AgentRunner
from exception import AgentError
from type_defs.models.agent.agent_turn import AgentTurnResult, ErrorKind, TurnContext

REPLY = 'respuesta final'


class FakeGraph:
    """Graph double: ``ainvoke`` and ``astream`` either answer or raise what the test asks."""

    def __init__(self, *, reply: str = REPLY, failure: BaseException | None = None, chunks: list[str] | None = None):
        self.reply = reply
        self.failure = failure
        self.chunks = chunks if chunks is not None else [reply]
        self.invoked_with: dict[str, Any] = {}

    async def ainvoke(self, payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
        self.invoked_with = {'payload': payload, 'config': config}
        if self.failure is not None:
            raise self.failure
        return {'messages': [AIMessage(content=self.reply)]}

    async def astream(
        self, payload: dict[str, Any], config: dict[str, Any], stream_mode: str
    ) -> AsyncIterator[tuple[AIMessageChunk, dict[str, Any]]]:
        self.invoked_with = {'payload': payload, 'config': config, 'stream_mode': stream_mode}
        for text in self.chunks:
            yield AIMessageChunk(content=text), {}
        if self.failure is not None:
            raise self.failure


class Recorder:
    """What the turn persisted: the finish call that happened and its arguments."""

    def __init__(self) -> None:
        self.ctx = TurnContext(chat_id=uuid4(), run_id=uuid4(), messages=[HumanMessage('hola')])
        self.finished: list[tuple[str, dict[str, Any]]] = []
        self.trace: dict[str, Any] = {}
        self.llm_errors_logged = 0

    @staticmethod
    def result(ctx: TurnContext, status: str) -> AgentTurnResult:
        return AgentTurnResult(reply=f'<{status}>', chat_id=ctx.chat_id, run_id=ctx.run_id, status=status)


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    rec = Recorder()

    async def prepare_turn(**kwargs: Any) -> TurnContext:
        rec.finished.append(('prepare', kwargs))
        return rec.ctx

    async def finish_success(*, ctx: TurnContext, reply: str) -> AgentTurnResult:
        rec.finished.append(('success', {'reply': reply}))
        return AgentTurnResult(reply=reply, chat_id=ctx.chat_id, run_id=ctx.run_id, status='success')

    async def finish_cancelled(_self: AgentRunner, *, ctx: TurnContext) -> AgentTurnResult:
        rec.finished.append(('cancelled', {}))
        return rec.result(ctx, 'cancelled')

    async def finish_error(
        _self: AgentRunner, *, ctx: TurnContext, error_detail: str, error_kind: ErrorKind = None
    ) -> AgentTurnResult:
        rec.finished.append(('error', {'detail': error_detail, 'kind': error_kind}))
        return rec.result(ctx, 'error')

    @contextmanager
    def fake_trace_attributes(**kwargs: Any) -> Iterator[None]:
        rec.trace.update(kwargs)
        yield

    monkeypatch.setattr(AgentRunner, 'prepare_turn', staticmethod(prepare_turn))
    monkeypatch.setattr(AgentRunner, 'finish_turn_success', staticmethod(finish_success))
    monkeypatch.setattr(AgentRunner, 'finish_turn_cancelled', finish_cancelled)
    monkeypatch.setattr(AgentRunner, 'finish_turn_error', finish_error)
    monkeypatch.setattr(AgentRunner, 'build_graph_invoke_config', staticmethod(lambda *_a, **_k: {'cfg': 1}))
    monkeypatch.setattr(runner_module, 'trace_attributes', fake_trace_attributes)
    monkeypatch.setattr(runner_module.Settings, 'load', staticmethod(lambda: SimpleNamespace(agent_slug='agent_bmc')))
    monkeypatch.setattr(AgentRunner, 'log_llm_provider_error', lambda *_a, **_k: setattr(rec, 'llm_errors_logged', 1))
    return rec


def finished(rec: Recorder) -> list[tuple[str, dict[str, Any]]]:
    return [step for step in rec.finished if step[0] != 'prepare']


async def collect(runner: AgentRunner, graph: FakeGraph, **kwargs: Any) -> list[Any]:
    return [event async for event in runner.stream_agent_turn(user_message='hola', graph=graph, **kwargs)]


async def test_a_successful_turn_persists_the_graph_reply(recorder: Recorder) -> None:
    graph = FakeGraph()

    result = await AgentRunner().run_agent_turn(user_message='hola', graph=graph)

    assert (result.status, result.reply) == ('success', REPLY)
    assert finished(recorder) == [('success', {'reply': REPLY})]
    assert graph.invoked_with['payload'] == {'messages': recorder.ctx.messages}
    assert graph.invoked_with['config'] == {'cfg': 1}


async def test_the_turn_is_traced_with_its_origin_and_caller(recorder: Recorder) -> None:
    caller = {'caller_agent': 'mailer'}

    await AgentRunner().run_agent_turn(user_message='hola', graph=FakeGraph(), origin='a2a', caller=caller)

    assert recorder.trace['mode'] == 'a2a'
    assert recorder.trace['caller'] == caller
    assert recorder.trace['chat_id'] == recorder.ctx.chat_id
    assert recorder.trace['run_id'] == recorder.ctx.run_id


async def test_prepare_turn_receives_the_message_and_the_chat(recorder: Recorder) -> None:
    chat_id = uuid4()

    await AgentRunner().run_agent_turn(user_message='buenas', graph=FakeGraph(), chat_id=chat_id)

    assert recorder.finished[0] == ('prepare', {'user_message': 'buenas', 'chat_id': chat_id})


async def test_a_cancelled_turn_is_persisted_as_cancelled(recorder: Recorder) -> None:
    result = await AgentRunner().run_agent_turn(user_message='hola', graph=FakeGraph(failure=asyncio.CancelledError()))

    assert result.status == 'cancelled'
    assert finished(recorder) == [('cancelled', {})]


async def test_an_agent_error_is_persisted_with_its_message(recorder: Recorder) -> None:
    result = await AgentRunner().run_agent_turn(user_message='hola', graph=FakeGraph(failure=AgentError('boom')))

    assert result.status == 'error'
    assert finished(recorder) == [('error', {'detail': 'boom', 'kind': None})]


async def test_an_unexpected_error_is_a_functional_error(recorder: Recorder) -> None:
    result = await AgentRunner().run_agent_turn(user_message='hola', graph=FakeGraph(failure=ValueError('x')))

    assert result.status == 'error'
    assert finished(recorder) == [('error', {'detail': repr(ValueError('x')), 'kind': 'functional'})]
    assert recorder.llm_errors_logged == 0


async def test_an_llm_provider_error_is_tagged_as_such(recorder: Recorder, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(AgentRunner, 'is_llm_provider_error', staticmethod(lambda _exc: True))

    await AgentRunner().run_agent_turn(user_message='hola', graph=FakeGraph(failure=RuntimeError('503')))

    assert finished(recorder) == [('error', {'detail': repr(RuntimeError('503')), 'kind': 'llm_provider'})]
    assert recorder.llm_errors_logged == 1


async def test_the_stream_emits_the_chunks_and_then_done(recorder: Recorder) -> None:
    events = await collect(AgentRunner(), FakeGraph(chunks=['ho', 'la ']))

    assert [event['type'] for event in events] == ['chunk', 'chunk', 'done']
    assert [event['text'] for event in events[:2]] == ['ho', 'la ']
    assert events[-1]['status'] == 'success'
    assert events[-1]['reply'] == 'hola'
    assert finished(recorder) == [('success', {'reply': 'hola'})]


async def test_a_stream_without_text_answers_with_the_placeholder(recorder: Recorder) -> None:
    events = await collect(AgentRunner(), FakeGraph(chunks=[]))

    assert [event['type'] for event in events] == ['done']
    assert finished(recorder) == [('success', {'reply': '(Sin respuesta del agente)'})]


async def test_the_stream_is_traced_with_its_origin_and_caller(recorder: Recorder) -> None:
    await collect(AgentRunner(), FakeGraph(), origin='a2a', caller={'caller_agent': 'mailer'})

    assert recorder.trace['mode'] == 'a2a'
    assert recorder.trace['caller'] == {'caller_agent': 'mailer'}


async def test_a_cancelled_stream_ends_with_a_cancelled_done(recorder: Recorder) -> None:
    events = await collect(AgentRunner(), FakeGraph(chunks=[], failure=asyncio.CancelledError()))

    assert [(event['type'], event.get('status')) for event in events] == [('done', 'cancelled')]
    assert finished(recorder) == [('cancelled', {})]


async def test_an_agent_error_in_the_stream_ends_with_an_error_event(recorder: Recorder) -> None:
    events = await collect(AgentRunner(), FakeGraph(chunks=[], failure=AgentError('boom')))

    assert events == [{'type': 'error', 'detail': 'boom'}]
    assert finished(recorder) == [('error', {'detail': 'boom', 'kind': None})]


async def test_an_unexpected_error_in_the_stream_ends_with_an_error_event(recorder: Recorder) -> None:
    events = await collect(AgentRunner(), FakeGraph(chunks=['ok'], failure=ValueError('x')))

    assert [event['type'] for event in events] == ['chunk', 'error']
    assert events[-1]['detail'] == repr(ValueError('x'))
    assert finished(recorder) == [('error', {'detail': repr(ValueError('x')), 'kind': 'functional'})]
