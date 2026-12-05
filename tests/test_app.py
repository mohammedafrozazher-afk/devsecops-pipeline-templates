import json
import threading
import urllib.error
import urllib.request
from decimal import Decimal

import pytest

from app.main import QuoteError, load_rates, make_server, quote

RATES = load_rates()


def test_quote_math_and_rounding():
    q = quote(RATES, "usd", "cad", "100")
    assert q == {"from": "USD", "to": "CAD", "amount": "100", "quote": "137.20", "rate": "1.372000"}
    assert Decimal(quote(RATES, "CAD", "USD", "137.20")["quote"]) == Decimal("100.00")


@pytest.mark.parametrize("src,dst,amount,msg", [
    ("USD", "XYZ", "1", "unsupported currency"),
    ("USD", "CAD", "abc", "must be a number"),
    ("USD", "CAD", "-5", "between 0"),
    ("USD", "CAD", "NaN", "between 0"),
    ("USD", "CAD", "1e9", "between 0"),
])
def test_quote_rejects_bad_input(src, dst, amount, msg):
    with pytest.raises(QuoteError, match=msg):
        quote(RATES, src, dst, amount)


@pytest.fixture
def base_url():
    server = make_server("127.0.0.1", 0, RATES)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def get(url):
    try:
        with urllib.request.urlopen(url) as r:
            return r.status, json.loads(r.read()), r.headers
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), e.headers


def test_http_endpoints(base_url):
    assert get(base_url + "/health")[:2] == (200, {"status": "ok"})
    status, body, headers = get(base_url + "/quote?from=EUR&to=GBP&amount=50")
    assert status == 200 and body["quote"] == "42.78"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "Python" not in headers.get("Server", "")
    assert get(base_url + "/quote?from=EUR&to=GBP&amount=oops")[0] == 400
    assert get(base_url + "/admin")[0] == 404
