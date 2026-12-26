"""mcp hides the text of every exception that is not a ToolError. Failures the agent can act on
(network, disk, a slow ffmpeg) must still reach it; a bug in our code stays on the server."""

import asyncio
import subprocess

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from clapper import files, media, server, tts


def error_of(tool, **arguments):
    with pytest.raises(ToolError) as e:
        asyncio.run(server.mcp.call_tool(tool, arguments))
    return str(e.value)


def groq_fails_with(monkeypatch, error):
    def handler(request):
        raise error

    monkeypatch.setenv("GROQ_API_KEY", "secret-key")
    monkeypatch.setattr(
        tts, "client", lambda _: httpx.Client(transport=httpx.MockTransport(handler))
    )


@pytest.mark.parametrize(
    "error", [httpx.ReadTimeout("read timed out"), httpx.ConnectError("name not known")]
)
def test_a_network_error_says_what_went_wrong(monkeypatch, error):
    groq_fails_with(monkeypatch, error)
    message = error_of("voiceover", text="hi", filename="a")
    assert type(error).__name__ in message and str(error) in message


def test_a_rejected_header_does_not_show_the_key(monkeypatch):
    groq_fails_with(monkeypatch, httpx.LocalProtocolError("Illegal header value b'secret-key'"))
    message = error_of("voiceover", text="hi", filename="a")
    assert "LocalProtocolError" in message and "secret-key" not in message


@pytest.mark.parametrize("tool", ["video_info", "video_frame"])
def test_a_slow_ffmpeg_says_it_timed_out(monkeypatch, tool):
    def slow(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    files.write_file("default", "out/a.mp4", "x")
    monkeypatch.setattr(media.shutil, "which", lambda name: name)
    monkeypatch.setattr(media.subprocess, "run", slow)
    message = error_of(tool, path="out/a.mp4")
    assert "ff" in message and "longer than" in message


def test_a_disk_error_says_what_went_wrong():
    files.write_file("default", "src/a", "x")
    message = error_of("write_file", path="src/a/b.tsx", content="x")
    assert "src/a" in message and "Error executing tool write_file: " in message


def test_a_bug_in_our_code_stays_on_the_server(monkeypatch):
    def bug(*_):
        raise KeyError("internal detail")

    monkeypatch.setattr(files, "read_file", bug)
    assert "internal detail" not in error_of("read_file", path="a")
