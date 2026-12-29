"""Bounded HTTPS retrieval for a single sequential run. No disk writes."""
from collections import Counter
from concurrent.futures import Future
from contextlib import closing
from threading import Thread
from datetime import UTC, datetime
from http.client import HTTPConnection, HTTPException, IncompleteRead
from ipaddress import IPv4Address, IPv4Network
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from .models import RetrievedPage
from .settings import RetrievalLimits
from .urls import RetrievalError, check_input, normalize_url

AGENT = "RecipeWiki"
REDIRECTS = {301, 302, 303, 307, 308}
TRANSIENT = {408, 500, 502, 503, 504}


def resolve(host):
    answers = socket.getaddrinfo(host + ".", 443, socket.AF_INET, socket.SOCK_STREAM)
    addresses = [IPv4Address(answer[4][0]) for answer in answers]
    if not addresses or any(not ip.is_global or ip.is_multicast or ip.is_reserved
                            or ip in SPECIAL or str(ip) == "168.63.129.16" for ip in addresses):
        raise RetrievalError("blocked destination")
    return str(addresses[0])


# Block the entire IETF protocol assignment block across Python versions.
SPECIAL = IPv4Network("192.0.0.0/24")


class PinnedConnection(HTTPConnection):
    default_port = 443

    def __init__(self, host, timeout, remaining):
        super().__init__(host, timeout=timeout)
        self.remaining = remaining

    def connect(self):
        address = resolve(self.host)
        context = ssl.create_default_context()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
            raw.settimeout(min(self.timeout, self.remaining()))
            raw.connect((address, 443))
            self.sock = context.wrap_socket(raw, server_hostname=self.host)
            self.remaining()


def read_body(response, limit, robots, run):
    for name in ("Content-Length", "Transfer-Encoding", "Content-Type", "Content-Encoding"):
        if len(response.headers.get_all(name, [])) > 1:
            raise RetrievalError("ambiguous response headers")
    transfer = response.headers.get("Transfer-Encoding")
    if transfer and (transfer.lower() != "chunked" or "Content-Length" in response.headers):
        raise RetrievalError("unsupported transfer framing")
    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
        raise RetrievalError("unsupported encoding")
    allowed = {"text/plain"} if robots else {"text/html", "application/xhtml+xml"}
    if response.headers.get_content_type() not in allowed:
        raise RetrievalError("unsupported content type")
    length = response.headers.get("Content-Length")
    if length is not None:
        if not length.isdigit() or not length.isascii() or len(length) > 16:
            raise RetrievalError("invalid content length")
        if int(length) > limit:
            raise RetrievalError("download too large")
    available = run.limits.max_total_bytes - run.bytes_used
    if length is not None and int(length) > available:
        raise RetrievalError("download budget exhausted")
    body = bytearray()
    while length is None or len(body) < int(length):
        run.remaining()
        size = min(65536, limit + 1 - len(body), available - len(body))
        if size == 0:
            raise RetrievalError("download budget exhausted")
        chunk = response.read1(size)
        if not chunk:
            break
        run.bytes_used += len(chunk)
        body.extend(chunk)
        if len(body) > limit:
            raise RetrievalError("download too large")
    if length is not None and len(body) != int(length):
        raise IncompleteRead(body)
    return bytes(body)


class Retriever:
    """Share one instance across candidates so every attempt counts."""

    def __init__(self, limits=None):
        self.limits = limits or RetrievalLimits.load()
        self.requests_used = 0
        self._rules = {}
        self.bytes_used = 0
        self.host_requests = Counter()
        self.run_end = time.monotonic() + self.limits.run_seconds
        self.deadline = self.run_end
        self.expired = False

    def remaining(self):
        left = self.deadline - time.monotonic()
        if self.expired or left <= 0:
            self.expired = True
            raise RetrievalError("retrieval deadline exceeded")
        return left

    def _once(self, url, robots):
        if self.requests_used >= self.limits.max_requests:
            raise RetrievalError("request budget exhausted")
        self.remaining()
        if self.bytes_used >= self.limits.max_total_bytes:
            raise RetrievalError("download budget exhausted")
        parts = urlsplit(url)
        host = parts.hostname
        if self.limits.allowed_hosts and host not in self.limits.allowed_hosts:
            raise RetrievalError("host not allowed")
        if self.host_requests[host] >= self.limits.max_host_requests:
            raise RetrievalError("host budget exhausted")
        self.host_requests[host] += 1
        self.requests_used += 1
        target = parts.path + ("?" + parts.query if parts.query else "")
        with closing(PinnedConnection(host, self.limits.timeout_seconds, self.remaining)) as conn:
            conn.request("GET", target, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
            with conn.getresponse() as response:
                body = b""
                if response.status == 200:
                    limit = min(self.limits.max_bytes, 512000) if robots else self.limits.max_bytes
                    body = read_body(response, limit, robots, self)
                return response.status, response.headers, body

    def _request(self, url, robots=False):
        for attempt in range(self.limits.max_retries + 1):
            try:
                status, headers, body = self._once(url, robots)
                if status not in TRANSIENT:
                    return status, headers, body
                error = RetrievalError("temporary server failure", status)
                if "Retry-After" in headers:
                    raise error
            except ValueError:
                raise RetrievalError("invalid response") from None
            except ssl.SSLError:
                raise RetrievalError("TLS failure") from None
            except (OSError, HTTPException):
                error = RetrievalError("network failure")
            if attempt == self.limits.max_retries or self.requests_used >= self.limits.max_requests:
                raise error
            time.sleep(min(self.remaining(), self.limits.retry_delay_seconds))

    def _check_access(self, url):
        host = urlsplit(url).hostname
        if host not in self._rules:
            status, _, body = self._request(f"https://{host}/robots.txt", robots=True)
            rules = RobotFileParser()
            if status in (404, 410):
                rules.allow_all = True
            elif status == 200:
                try:
                    lines = body.decode("utf-8-sig").splitlines()
                    if any("*" in line.split("#")[0].split(":", 1)[-1] or "$" in line
                           for line in lines if line.lower().strip().startswith(("allow", "disallow"))):
                        raise RetrievalError("unsupported robots pattern")
                    rules.parse(lines)
                except (ValueError, OverflowError):
                    raise RetrievalError("invalid robots policy") from None
            else:
                raise RetrievalError("robots policy unavailable", status)
            self._rules[host] = rules
        rules = self._rules[host]
        if not rules.can_fetch(AGENT, url) or rules.crawl_delay(AGENT) or rules.request_rate(AGENT):
            raise RetrievalError("robots restriction")

    def fetch(self, requested_url):
        """Bound caller wait even if the OS resolver or a socket stalls."""
        self.remaining()
        self.deadline = min(self.run_end, time.monotonic() + self.limits.page_seconds)
        result = Future()

        def retrieve():
            try:
                result.set_result(self._fetch(requested_url))
            except Exception as exc:
                result.set_exception(exc)

        Thread(target=retrieve, daemon=True).start()
        try:
            page = result.result(timeout=self.remaining())
        except TimeoutError:
            # No further fetches on this run, even if a system call returns late.
            self.expired = True
            raise RetrievalError("retrieval deadline exceeded") from None
        self.remaining()
        return page

    def _fetch(self, requested_url):
        url = normalize_url(requested_url)
        chain = [url]
        while True:
            self._check_access(url)
            status, headers, body = self._request(url)
            if status == 200:
                return RetrievedPage(requested_url, url, tuple(chain[1:]), datetime.now(UTC),
                                     headers["Content-Type"], body)
            if status not in REDIRECTS:
                reason = {401: "access restricted", 403: "access restricted",
                          404: "not found", 410: "gone", 429: "rate limited"}
                raise RetrievalError(reason.get(status, "unexpected response"), status)
            if len(chain) > self.limits.max_redirects:
                raise RetrievalError("redirect limit exceeded")
            if len(headers.get_all("Location", [])) != 1:
                raise RetrievalError("invalid redirect")
            target = headers.get("Location")
            check_input(target)
            try:
                url = normalize_url(urljoin(url, target))
            except ValueError:
                raise RetrievalError("invalid redirect") from None
            if url in chain:
                raise RetrievalError("redirect loop")
            chain.append(url)
