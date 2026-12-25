"""Market data adapters. No Pocket Option integration is implied by the generic REST adapter."""
from __future__ import annotations

import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone


class MockMarketData:
    """Synthetic data for tests only. Never use this as a live market feed."""
    name = "mock-test-only"

    def get_candles(self, symbol: str, timeframe_minutes: int = 1,
                    limit: int = 600) -> list[dict]:
        base = 1.08 if "EUR" in symbol.upper() else 100.0
        now = int(time.time()) // 60 * 60
        out = []
        for i in range(limit):
            close = base + 0.00008 * i + 0.0015 * math.sin(i / 8)
            op = close - 0.0001 * math.cos(i)
            out.append({
                "timestamp": now - (limit - i) * 60,
                "open": op, "high": max(op, close) + 0.0002,
                "low": min(op, close) - 0.0002, "close": close,
            })
        return out


class LiveMarketData:
    """Generic JSON REST adapter, not an official Pocket Option connector.

    Expected payload: {"candles":[{"timestamp": epoch_seconds,
    "open": number, "high": number, "low": number, "close": number}, ...]}.
    Configure only with a provider whose source, schema, permissions and terms
    have been independently verified. OTC data must be explicitly sourced from
    Pocket Option itself; this adapter does not infer or substitute OTC quotes.
    """
    name = "configured-third-party-live-adapter"

    def __init__(self, url: str, api_key: str = "", max_age_seconds: int = 180):
        if not url:
            raise ValueError("LIVE_DATA_URL is required for live mode")
        self.url = url
        self.api_key = api_key
        self.max_age_seconds = max(1, int(max_age_seconds))

    def get_candles(self, symbol: str, timeframe_minutes: int = 1,
                    limit: int = 600) -> list[dict]:
        from urllib.parse import urlencode

        if timeframe_minutes not in {1, 5, 15, 60}:
            raise ValueError("Unsupported timeframe; use 1, 5, 15 or 60 minutes")
        if limit < 200:
            raise ValueError("At least 200 candles are required for EMA200")
        query = urlencode({"symbol": symbol, "timeframe": timeframe_minutes, "limit": limit})
        req = urllib.request.Request(self.url + ("&" if "?" in self.url else "?") + query)
        if self.api_key:
            req.add_header("Authorization", "Bearer " + self.api_key)
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        rows = payload.get("candles") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or len(rows) < 200:
            raise ValueError("Provider must return at least 200 candles")
        normalized = []
        previous_ts = None
        for row in rows:
            try:
                item = {k: float(row[k]) for k in ("open", "high", "low", "close")}
                ts = int(row["timestamp"])
            except (KeyError, TypeError, ValueError, OverflowError):
                raise ValueError("Provider returned malformed OHLC data") from None
            if not all(math.isfinite(v) for v in item.values()):
                raise ValueError("Provider returned non-finite OHLC data")
            if item["high"] < max(item["open"], item["close"], item["low"]):
                raise ValueError("Provider returned invalid candle high")
            if item["low"] > min(item["open"], item["close"], item["high"]):
                raise ValueError("Provider returned invalid candle low")
            if previous_ts is not None and ts <= previous_ts:
                raise ValueError("Provider candles are not strictly chronological")
            previous_ts = ts
            normalized.append({**item, "timestamp": ts})
        now = int(time.time())
        if now - normalized[-1]["timestamp"] > self.max_age_seconds:
            raise ValueError("Market data is stale; signal generation blocked")
        if normalized[-1]["timestamp"] > now + 30:
            raise ValueError("Provider timestamp is in the future")
        return normalized[-limit:]
