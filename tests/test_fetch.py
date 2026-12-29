"""No real DNS, TLS or HTTP calls."""
from dataclasses import replace
from io import BytesIO
from http.client import HTTPConnection
from email.message import Message
from unittest.mock import MagicMock
from urllib.parse import urlsplit

import pytest

from agent import fetch
from agent.fetch import Retriever, RetrievalError
from agent.settings import RetrievalLimits
from agent.urls import normalize_url, source_key

URL = "https://example.org/dish"


def response(status=200, body=b"recipe", content="text/html", **headers):
    reply = MagicMock(status=status)
    reply.__enter__.return_value = reply
    reply.headers = Message()
    reply.headers["Content-Type"] = content
    for name, value in headers.items():
        reply.headers[name.replace("_", "-")] = value
    reply.read.side_effect = lambda size: body[:size]
    return reply


@pytest.fixture(autouse=True)
def network(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(fetch.socket, "getaddrinfo", fake.dns)
    monkeypatch.setattr(fetch.socket, "socket", fake.socket)
    monkeypatch.setattr(fetch.ssl, "create_default_context", fake.context)
    monkeypatch.setattr(fetch.time, "sleep", fake.sleep)
    monkeypatch.setattr(fetch.PinnedConnection, "getresponse", fake.reply)
    fake.dns.return_value = [(2, 1, 6, "", ("93.184.216.34", 443))]
    fake.reply.side_effect = [response(404), response()]
    return fake


def test_normalization_and_identity():
    url = normalize_url("HTTPS://Example.ORG:443/dish/?n=2#steps")
    assert url == URL + "/?n=2"
    assert source_key(urlsplit(url)) == source_key(urlsplit(URL + "?n=2"))
    assert source_key(urlsplit(url)) != source_key(urlsplit(URL + "?n=1"))


@pytest.mark.parametrize("value", ["file:///x", "http://example.org", "https://localhost",
    "https://127.0.0.1", "https://[::1]/", "https://example.org:8080",
    "https://user:pass@example.org", "https://bad.local", "https://a.org\\@example.org",
    URL + "\r\nHeader:x", "https://127.0x1", "https://[", URL + "%zz"])
def test_reject_before_dns(network, value):
    with pytest.raises(RetrievalError):
        Retriever().fetch(value)
    network.dns.assert_not_called()


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254",
    "192.168.1.1", "100.64.0.1", "224.0.0.1", "0.0.0.0", "168.63.129.16"])
def test_mixed_dns(network, address):
    network.dns.return_value.append((2, 1, 6, "", (address, 443)))
    with pytest.raises(RetrievalError, match="blocked"):
        Retriever().fetch(URL)
    network.socket.assert_not_called()


def test_pinned_connection_and_evidence(network):
    page = Retriever().fetch(URL + "#tips")
    raw = network.socket.return_value.__enter__.return_value
    raw.connect.assert_called_with(("93.184.216.34", 443))
    raw.settimeout.assert_called_with(10)
    network.context.return_value.wrap_socket.assert_called_with(raw, server_hostname="example.org")
    assert network.dns.call_count == 2
    assert page.body == b"recipe" and page.final_url == URL
    assert page.requested_url == URL + "#tips" and page.retrieved_at.tzinfo
    assert "b'recipe'" not in repr(page)


def test_rebinding(network):
    network.dns.side_effect = [network.dns.return_value, [(2, 1, 6, "", ("10.0.0.1", 443))]]
    with pytest.raises(RetrievalError, match="blocked"):
        Retriever().fetch(URL)
    assert network.reply.call_count == 1


def test_redirect_and_retry(network):
    network.reply.side_effect = [response(404), response(302, Location="/other"),
                                 response(503), response()]
    run = Retriever()
    page = run.fetch(URL)
    assert page.redirects == ("https://example.org/other",)
    assert run.requests_used == 4
    network.sleep.assert_called_once_with(1)


@pytest.mark.parametrize("target", [URL, "http://example.org", "//127.0.0.1/", "https://["])
def test_invalid_redirect(network, target):
    network.reply.side_effect = [response(404), response(301, Location=target)]
    with pytest.raises(RetrievalError):
        Retriever().fetch(URL)
    assert network.reply.call_count == 2


def test_redirect_rechecks_robots(network):
    network.reply.side_effect = [response(404), response(302, Location="https://other.org/"),
        response(200, b"User-agent: *\nDisallow: /", "text/plain")]
    with pytest.raises(RetrievalError, match="robots restriction"):
        Retriever().fetch(URL)


def test_shared_budget(network):
    run = Retriever(replace(RetrievalLimits.load(), max_requests=2))
    run.fetch(URL)
    with pytest.raises(RetrievalError, match="budget"):
        run.fetch(URL + "2")
    assert run.requests_used == 2


@pytest.mark.parametrize("reply,reason", [
    (response(403), "restricted"), (response(429), "rate limited"),
    (response(503, Retry_After="10"), "temporary"),
    (response(content="application/octet-stream"), "content type"),
    (response(Content_Length="99999999"), "too large"),
    (response(body=b"x" * 33), "too large"),
    (response(Content_Encoding="gzip"), "encoding"),
    (fetch.ssl.SSLError("private details"), "TLS"),
])
def test_failures(network, reply, reason):
    network.reply.side_effect = [response(404), reply]
    with pytest.raises(RetrievalError, match=reason):
        Retriever(replace(RetrievalLimits.load(), max_bytes=32)).fetch(URL)
    network.sleep.assert_not_called()


def test_timeout_retries_bounded(network):
    network.reply.side_effect = [response(404), TimeoutError(), TimeoutError()]
    with pytest.raises(RetrievalError, match="network failure"):
        Retriever().fetch(URL)
    assert network.reply.call_count == 3


@pytest.mark.parametrize("bad", [-1, True, 0, "2"])
def test_invalid_limits(bad):
    with pytest.raises(ValueError):
        replace(RetrievalLimits.load(), max_requests=bad)


def test_http_exchange(network, monkeypatch):
    monkeypatch.setattr(fetch.PinnedConnection, "getresponse", HTTPConnection.getresponse)
    tls = network.context.return_value.wrap_socket.return_value
    tls.makefile.side_effect = [
        BytesIO(b"HTTP/1.1 404 Missing\r\nContent-Length: 0\r\n\r\n"),
        BytesIO(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n"
                b"Transfer-Encoding: chunked\r\n\r\n4\r\ntest\r\n0\r\n\r\n"),
    ]
    page = Retriever().fetch(URL + "/?n=2#steps")
    assert page.body == b"test"
    sent = tls.sendall.call_args.args[0]
    assert sent.startswith(b"GET /dish/?n=2 HTTP/1.1\r\nHost: example.org\r\n")
    assert b"User-Agent: RecipeWiki" in sent


def test_redirect_cap(network):
    network.reply.side_effect = [response(404), response(302, Location="/other")]
    with pytest.raises(RetrievalError, match="redirect limit"):
        Retriever(replace(RetrievalLimits.load(), max_redirects=0)).fetch(URL)


@pytest.mark.parametrize("policy", [b"Disallow: /*.html", b"Crawl-delay: 5",
                                     b"Disallow: /dish", b"Request-rate: 1/60"])
def test_restricted_robots(network, policy):
    network.reply.side_effect = [response(200, b"User-agent: *\n" + policy, "text/plain")]
    with pytest.raises(RetrievalError, match="robots"):
        Retriever().fetch(URL)
    assert network.reply.call_count == 1


def test_no_wiki_writes(network, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Retriever().fetch(URL)
    assert not list(tmp_path.iterdir())
