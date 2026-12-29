from dataclasses import replace
from email.message import Message
from io import BytesIO
from threading import Event
from unittest.mock import MagicMock

import pytest

from agent import fetch
from agent.fetch import Retriever, RetrievalError
from agent.settings import RetrievalLimits

URL = "https://example.org/page"


@pytest.fixture(autouse=True)
def transport(monkeypatch):
    connection = MagicMock()
    monkeypatch.setattr(fetch, "PinnedConnection", connection)
    return connection.return_value


def reply(status=200, body=b"abc", **fields):
    response = MagicMock(status=status)
    response.__enter__.return_value = response
    response.headers = Message()
    response.headers["Content-Type"] = "text/html"
    for key, value in fields.items():
        response.headers[key] = value
    response.read1.side_effect = BytesIO(body).read
    return response


def run(**changes):
    return Retriever(replace(RetrievalLimits.load(), **changes))


def test_redirect_host_policy(transport):
    transport.getresponse.side_effect = [reply(404), reply(302, Location="https://other.org/")]
    with pytest.raises(RetrievalError, match="not allowed"):
        run(allowed_hosts=["example.org"]).fetch(URL)
    assert transport.request.call_count == 2


def test_shared_host_counter(transport):
    transport.getresponse.return_value = reply(404)
    with pytest.raises(RetrievalError, match="host budget"):
        run(max_host_requests=1).fetch(URL)
    assert transport.request.call_count == 1


def test_cumulative_bytes(transport):
    transport.getresponse.side_effect = [reply(404), reply(), reply()]
    session = run(max_total_bytes=5)
    session.fetch(URL)
    with pytest.raises(RetrievalError, match="download budget"):
        session.fetch(URL)
    assert session.bytes_used == 5


def test_run_deadline(transport, monkeypatch):
    monkeypatch.setattr(fetch.time, "monotonic", lambda: 100)
    session = run(run_seconds=5)
    monkeypatch.setattr(fetch.time, "monotonic", lambda: 106)
    with pytest.raises(RetrievalError, match="deadline"):
        session.fetch(URL)
    transport.request.assert_not_called()


def test_stalled_call_expires_run(transport):
    release = Event()
    session = run(page_seconds=1)

    def stalled():
        release.wait(5)
        return reply(404)

    transport.getresponse.side_effect = stalled
    try:
        with pytest.raises(RetrievalError, match="deadline"):
            session.fetch(URL)
        with pytest.raises(RetrievalError, match="deadline"):
            session.fetch(URL)
    finally:
        release.set()
    assert transport.request.call_count == 1


@pytest.mark.parametrize("hosts", ["example.org", ["*.example.org"], ["site.local"], [None]])
def test_bad_host_config(hosts):
    with pytest.raises(ValueError):
        run(allowed_hosts=hosts)
