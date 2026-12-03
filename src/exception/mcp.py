"""MCP-related exceptions with actionable error messages."""


class MCPClientError(Exception):
    """Client or API error surfaced to MCP tools.

    Attributes
    ----------
    message : str
        User-facing error text.
    status_code : int | None
        HTTP status when applicable.
    """

    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class MCPLoginError(MCPClientError):
    """Raised when BMC JWT login fails at startup or refresh."""
