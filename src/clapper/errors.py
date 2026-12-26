from mcp.server.mcpserver.exceptions import ToolError


class ClapperError(ToolError):
    """A problem the agent can act on. The message is shown to it verbatim.

    It must be a ToolError: mcp hides the message of every other exception from the client.
    """
