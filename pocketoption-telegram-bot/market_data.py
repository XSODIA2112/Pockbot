"""Market data providers. Synthetic data is test-only; OTCharts is read-only OTC data."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request


class MockMarketData:
    name = "mock"

    def get_candles(self, symbol: str, timeframe_minutes: int = 1,
                    limit: int = 240) -> list[dict]:
        import math
        base = 1.08 if "EUR" in symbol.upper() else 100.0
        out = []
        for i in range(limit):
            close = base + 0.00008 * i + 0.0015 * math.sin(i / 8)
            op = close - 0.0001 * math.cos(i)
            out.append({"timestamp": i * 60, "open": op,
                        "high": max(op, close) + 0.0002,
                        "low": min(op, close) - 0.0002, "close": close})
        return out


class LiveMarketData:
    """Generic JSON REST adapter; not a Pocket Option integration."""
    name = "live-adapter"

    def __init__(self, url: str, api_key: str = ""):
        if not url:
            raise ValueError("LIVE_DATA_URL is required for live mode")
        self.url = url
        self.api_key = api_key

    def get_candles(self, symbol: str, timeframe_minutes: int = 1,
                    limit: int = 240) -> list[dict]:
        query = urllib.parse.urlencode({
            "symbol": symbol, "timeframe": timeframe_minutes, "limit": limit
        })
        req = urllib.request.Request(
            self.url + ("&" if "?" in self.url else "?") + query,
            headers={"Accept": "application/json", "User-Agent": "Pockbot/1.0"}
        )
        if self.api_key:
            req.add_header("Authorization", "Bearer " + self.api_key)
        with urllib.request.urlopen(req, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        rows = payload.get("candles")
        if not isinstance(rows, list) or len(rows) < 200:
            raise ValueError("Provider must return at least 200 candles")
        return _normalize(rows[-limit:])


class OTChartsPocketOptionOTC:
    """Read-only Pocket Option OTC candles from OTCharts.

    Free plans do not include streaming. Do not poll this endpoint on a timer.
    """
    name = "otcharts-pocket-option-otc"
    base_url = "https://otcharts.com"
    venue = "otc"

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("OTCHARTS_API_KEY is required")
        self.api_key = api_key
        self._symbols = None

    def _get_json(self, path: str, params: dict | None = None) -> dict:
        query = urllib.parse.urlencode(params or {})
        url = self.base_url + path + (("?" + query) if query else "")
        request = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + self.api_key,
            "Accept": "application/json",
            "User-Agent": "Pockbot/1.0 (read-only market data)"
        })
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    def get_symbols(self, refresh: bool = False) -> list[dict]:
        if self._symbols is None or refresh:
            payload = self._get_json("/v1/symbols", {"venue": self.venue})
            rows = payload.get("symbols")
            if not isinstance(rows, list):
                raise ValueError("OTCharts returned an invalid symbol catalogue")
            self._symbols = rows
        return list(self._symbols)

    def get_candles(self, symbol: str, timeframe_minutes: int = 1,
                    limit: int = 240) -> list[dict]:
        available = {row.get("symbol"): row for row in self.get_symbols()}
        if symbol not in available:
            raise ValueError("Symbol is not listed in the Pocket Option OTC catalogue")
        if available[symbol].get("open") is False:
            raise ValueError("This OTC instrument is currently closed for trading")
        payload = self._get_json("/v1/candles", {
            "venue": self.venue, "symbol": symbol,
            "tf": timeframe_minutes * 60, "limit": min(max(limit, 1), 1500)
        })
        if payload.get("open") is False:
            raise ValueError("This OTC instrument is currently closed for trading")
        gaps = payload.get("gaps") or {}
        if int(gaps.get("missingBars", 0)) > 0:
            raise ValueError("OTCharts candle history contains gaps; analysis stopped")
        rows = payload.get("candles")
        if not isinstance(rows, list) or len(rows) < 200:
            raise ValueError("OTCharts returned fewer than 200 candles")
        normalized = _normalize(rows[-limit:])
        for item, raw in zip(normalized, rows[-limit:]):
            item["timestamp"] = raw.get("time")
        return normalized


def _normalize(rows: list[dict]) -> list[dict]:
    normalized = []
    previous_time = None
    for row in rows:
        item = {key: float(row[key]) for key in ("open", "high", "low", "close")}
        timestamp = row.get("timestamp", row.get("time"))
        if timestamp is not None:
            timestamp = int(timestamp)
            if previous_time is not None and timestamp <= previous_time:
                raise ValueError("Provider candles are not chronological")
            previous_time = timestamp
        item["timestamp"] = timestamp
        if (item["high"] < max(item["open"], item["close"])
                or item["low"] > min(item["open"], item["close"])
                or item["high"] < item["low"]):
            raise ValueError("Provider returned invalid OHLC candle")
        normalized.append(item)
    return normalized
