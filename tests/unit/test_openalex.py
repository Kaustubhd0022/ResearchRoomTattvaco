"""OpenAlex provider with a fake HTTP transport (no network)."""

import pytest

from integrations.sources.base import (
    HttpResponse,
    ProviderRateLimitError,
    ProviderUnavailableError,
    SourceProviderError,
    get_with_retries,
)
from integrations.sources.openalex import (
    MAX_PER_PAGE,
    OpenAlexProvider,
    normalize_doi,
    normalize_work,
    reconstruct_abstract,
)
from tests.fixtures.openalex import HEADERS_OK, search_body, work


class FakeHttp:
    def __init__(self, *responses: HttpResponse):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, params, headers, timeout):
        self.calls.append({"url": url, "params": dict(params), "headers": dict(headers), "timeout": timeout})
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


def ok(body, headers=HEADERS_OK):
    return HttpResponse(200, headers, body)


def provider(http, **kw):
    return OpenAlexProvider(http_get=http, sleep=lambda s: None, **kw)


def test_search_normalises_results():
    http = FakeHttp(ok(search_body([work(1), work(2, is_retracted=True, doi=None)], count=7409)))
    resp = provider(http).search("  monsoon trade  ")

    assert resp.query == "monsoon trade"
    assert resp.total_count == 7409
    assert resp.budget_remaining_usd == pytest.approx(0.087)
    first, second = resp.results
    assert first.provider == "openalex" and first.external_id == "W1000000001"
    assert first.title == "Test work 1"
    assert first.authors == ("A. Author", "B. Raw")
    assert first.venue == "Journal of Examples" and first.venue_type == "journal"
    assert first.doi == "10.1234/example.1"
    assert first.landing_url == "https://journal.example/1"
    assert first.open_access_url == "https://oa.example/1.pdf" and first.is_open_access
    assert first.abstract_preview == "Monsoon winds shaped trade."
    assert first.license == "cc-by"
    assert second.is_retracted and second.doi is None


def test_request_parameters_and_privacy():
    http = FakeHttp(ok(search_body([])))
    provider(http).search("ports", limit=500)
    call = http.calls[0]
    assert call["url"] == "https://api.openalex.org/works"
    assert call["params"]["search"] == "ports"
    assert call["params"]["per_page"] == MAX_PER_PAGE
    assert "abstract_inverted_index" in call["params"]["select"]
    assert "api_key" not in call["params"]
    assert "mailto" not in call["params"], "no email is sent to the provider"
    assert "@" not in call["headers"]["User-Agent"]


def test_api_key_sent_when_configured():
    http = FakeHttp(ok(search_body([])))
    resp = provider(http, api_key="oa-key").search("x")
    assert http.calls[0]["params"]["api_key"] == "oa-key"
    assert resp.notices == ()


def test_keyless_notice():
    resp = provider(FakeHttp(ok(search_body([])))).search("x")
    assert any("$0.10/day" in n for n in resp.notices)


def test_empty_query_rejected():
    with pytest.raises(ValueError):
        provider(FakeHttp(ok(search_body([])))).search("   ")


def test_retries_then_succeeds_on_server_error():
    http = FakeHttp(HttpResponse(503, {}, None), ok(search_body([work(1)])))
    assert len(provider(http).search("x").results) == 1
    assert len(http.calls) == 2


def test_budget_exhausted_raises_rate_limit_after_retries():
    http = FakeHttp(HttpResponse(429, {"x-ratelimit-remaining-usd": "0", "retry-after": "1"}, {}))
    with pytest.raises(ProviderRateLimitError, match="budget"):
        provider(http).search("x")
    assert len(http.calls) == 3


def test_forbidden_is_not_retried():
    http = FakeHttp(HttpResponse(403, {}, {"error": "key_not_activated"}))
    with pytest.raises(SourceProviderError, match="OPENALEX_API_KEY"):
        provider(http).search("x")
    assert len(http.calls) == 1


def test_malformed_body_is_unavailable():
    with pytest.raises(ProviderUnavailableError):
        provider(FakeHttp(HttpResponse(200, {}, None))).search("x")


def test_retry_wait_honours_retry_after_and_cap():
    waits = []
    http = FakeHttp(HttpResponse(429, {"retry-after": "60"}, {}), HttpResponse(200, {}, {}))
    get_with_retries(http, "u", {}, {}, timeout=1, sleep=waits.append, max_wait=5)
    assert waits == [5]


def test_reconstruct_abstract_orders_and_truncates():
    idx = {"world": [1], "Hello": [0], "again": [2, 4], "and": [3]}
    assert reconstruct_abstract(idx) == "Hello world again and again"
    assert reconstruct_abstract(None) is None
    long_idx = {f"w{i}": [i] for i in range(400)}
    text = reconstruct_abstract(long_idx, limit=50)
    assert len(text) <= 50 and text.endswith("…")


def test_normalize_doi_and_missing_fields():
    assert normalize_doi("https://doi.org/10.5/ABC") == "10.5/abc"
    assert normalize_doi("doi:10.5/x") == "10.5/x"
    assert normalize_doi(None) is None
    minimal = normalize_work({"id": "https://openalex.org/W9"})
    assert minimal.title == "(untitled)" and minimal.authors == () and minimal.venue is None
    assert minimal.landing_url == "https://openalex.org/W9"
    assert normalize_work({}) is None
