import functools
import sqlite3
import subprocess

import httpx
from mcp.server.mcpserver.exceptions import ToolError


class ClapperError(ToolError):
    """A problem the agent can act on. The message is shown to it verbatim.

    It must be a ToolError: mcp hides the message of every other exception from the client.
    """


def explained(fn):
    """Turn failures of the network, the disk or a subprocess into a ClapperError, so the agent
    sees what went wrong. Anything else is a bug: mcp logs it and keeps its text on the server."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except subprocess.TimeoutExpired as e:
            raise ClapperError(f"{e.cmd[0]} took longer than {e.timeout:g} seconds.") from e
        except httpx.LocalProtocolError as e:  # its text can quote a header, so also the API key
            raise ClapperError(
                "LocalProtocolError: the request could not be sent. Does the API key contain a "
                "line break or another odd character?"
            ) from e
        except (httpx.HTTPError, OSError, sqlite3.Error, ValueError) as e:
            raise ClapperError(f"{type(e).__name__}: {e}") from e

    return wrapper
