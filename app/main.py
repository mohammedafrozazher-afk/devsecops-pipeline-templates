"""fx-quote: a tiny currency-quote service, the sample app the pipeline builds, scans and ships.

GET /health                                  -> {"status": "ok"}
GET /quote?from=USD&to=CAD&amount=100        -> {"from": "USD", "to": "CAD", "amount": "100", "quote": "137.20", ...}

Rates come from rates.yaml. Inputs are validated strictly; amounts use Decimal.
"""

from __future__ import annotations

import json
import os
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

RATES_FILE = Path(os.environ.get("RATES_FILE", Path(__file__).with_name("rates.yaml")))
MAX_AMOUNT = Decimal("1000000")


class QuoteError(ValueError):
    pass


def load_rates(path: Path = RATES_FILE) -> dict[str, Decimal]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {code.upper(): Decimal(str(rate)) for code, rate in raw["usd_rates"].items()}


def quote(rates: dict[str, Decimal], src: str, dst: str, amount: str) -> dict:
    src, dst = src.upper(), dst.upper()
    for code in (src, dst):
        if code not in rates:
            raise QuoteError(f"unsupported currency: {code[:8]}")
    try:
        value = Decimal(amount)
    except (InvalidOperation, TypeError):
        raise QuoteError("amount must be a number") from None
    if not value.is_finite() or value <= 0 or value > MAX_AMOUNT:
        raise QuoteError(f"amount must be between 0 and {MAX_AMOUNT}")
    converted = (value / rates[src] * rates[dst]).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    return {"from": src, "to": dst, "amount": str(value), "quote": str(converted),
            "rate": str((rates[dst] / rates[src]).quantize(Decimal("0.000001")))}


def make_server(host: str, port: int, rates: dict[str, Decimal]) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "fx-quote"
        sys_version = ""  # do not advertise the Python version

        def _send(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/health":
                return self._send(200, {"status": "ok"})
            if url.path == "/quote":
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                try:
                    return self._send(200, quote(rates, q.get("from", ""), q.get("to", ""), q.get("amount", "")))
                except QuoteError as exc:
                    return self._send(400, {"error": str(exc)})
            self._send(404, {"error": "not found"})

        def log_message(self, fmt, *args):
            pass

    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    print(f"fx-quote listening on {host}:{port}")
    make_server(host, port, load_rates()).serve_forever()


if __name__ == "__main__":
    main()
