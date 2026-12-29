"""Pure URL handling. DNS checks belong to the transport."""
import re
from urllib.parse import quote, urlsplit, urlunsplit

from .security import plain


class RetrievalError(Exception):
    def __init__(self, reason, status=None):
        self.reason = reason
        self.status = status
        super().__init__(reason if status is None else f"{reason} (HTTP {status})")


def check_input(value):
    try:
        plain(value, 8192)
    except ValueError:
        raise RetrievalError("invalid URL") from None
    if re.search(r"[\s\\\x00-\x1f\x7f]|%(?![a-fA-F0-9]{2})", value):
        raise RetrievalError("invalid URL")


def normalize_url(value):
    check_input(value)
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if (parts.scheme != "https" or not parts.netloc.isascii()
                or parts.netloc.lower() not in (host, host + ":443")
                or re.fullmatch(r"0x[0-9a-f]+", host.split(".")[-1])
                or len(host) > 253 or "." not in host
                or not re.fullmatch(r"[a-z][a-z0-9-]*", host.split(".")[-1])
                or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                       for label in host.split("."))
                or host.endswith((".localhost", ".local", ".internal", ".home.arpa"))):
            raise RetrievalError("unsupported destination")
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="/?%:@!$&'()*+,;=-._~")
        result = urlunsplit(("https", host, path, query, ""))
        check_input(result)
        return result
    except ValueError:
        raise RetrievalError("invalid URL") from None


def source_key(parts):
    """Match the wiki's URL identity rules without changing the request path."""
    default = 443 if parts.scheme == "https" else 80
    port = None if parts.port == default else parts.port
    return parts.scheme, parts.hostname, port, parts.path.rstrip("/"), parts.query
