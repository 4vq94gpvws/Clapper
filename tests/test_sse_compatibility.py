"""Contracts required from the SSE dependency used by MCP's HTTP transport."""

import asyncio

import anyio
import pytest
from sse_starlette.event import ServerSentEvent
from sse_starlette.sse import AppStatus, EventSourceResponse, SendTimeoutError


@pytest.mark.parametrize(
    "field,value",
    [
        ("event", "bad\rname"),
        ("event", "bad\nname"),
        ("id", "bad\rname"),
        ("id", "bad\nname"),
        ("id", "bad\x00name"),
    ],
)
def test_invalid_metadata_is_rejected_before_streaming(field, value):
    with pytest.raises(ValueError):
        ServerSentEvent(data="payload", **{field: value})


def test_multiline_payload_is_data_not_metadata():
    encoded = ServerSentEvent(
        data="one\nid: injected\nevent: injected", event="message", id="1"
    ).encode()
    assert encoded == (
        b"id: 1\r\nevent: message\r\ndata: one\r\n"
        b"data: id: injected\r\ndata: event: injected\r\n\r\n"
    )


@pytest.mark.parametrize("ending", ["disconnect", "shutdown", "complete"])
def test_stream_closes_iterator_and_finishes_promptly(ending):
    async def run():
        started = anyio.Event()
        closed = anyio.Event()
        messages = []

        async def content():
            try:
                yield {"event": "message", "id": "1", "data": "hello\nworld"}
                if ending != "complete":
                    await anyio.sleep_forever()
            finally:
                closed.set()

        async def send(message):
            messages.append(message)
            if message["type"] == "http.response.body" and message.get("more_body"):
                started.set()

        async def receive():
            await started.wait()
            if ending == "disconnect":
                return {"type": "http.disconnect"}
            if ending == "shutdown":
                AppStatus.should_exit = True
            await anyio.sleep_forever()

        previous = AppStatus.should_exit
        AppStatus.should_exit = False
        try:
            with anyio.fail_after(3):
                await EventSourceResponse(content(), ping=0)(
                    {"type": "http", "method": "GET"}, receive, send
                )
            assert closed.is_set()
            headers = dict(messages[0]["headers"])
            assert headers[b"content-type"].startswith(b"text/event-stream")
            assert b"data: hello\r\ndata: world" in messages[1]["body"]
            if ending != "disconnect":
                assert messages[-1]["more_body"] is False
        finally:
            AppStatus.should_exit = previous

    asyncio.run(run())


def test_completed_stream_final_send_is_bounded():
    async def run():
        async def content():
            yield {"data": "done"}

        async def receive():
            await anyio.sleep_forever()

        async def send(message):
            if message["type"] == "http.response.body" and not message.get("more_body"):
                await anyio.sleep_forever()

        with anyio.fail_after(2), pytest.raises(SendTimeoutError):
            await EventSourceResponse(content(), ping=0, send_timeout=0.01)(
                {"type": "http", "method": "GET"}, receive, send
            )

    asyncio.run(run())
