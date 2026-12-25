"""Market data providers. Mock data is deterministic; live HTTP adapter is opt-in."""
from __future__ import annotations
import json, math, time, urllib.request, urllib.error
from datetime import datetime, timezone

class MockMarketData:
    name="mock"
    def get_candles(self, symbol: str, timeframe_minutes: int=1, limit: int=240) -> list[dict]:
        # Deterministic synthetic series, clearly NOT real quotes.
        base=1.08 if "EUR" in symbol.upper() else 100.0
        out=[]
        for i in range(limit):
            close=base + 0.00008*i + 0.0015*math.sin(i/8)
            op=close-0.0001*math.cos(i)
            out.append({"timestamp":i*60,"open":op,"high":max(op,close)+0.0002,
                        "low":min(op,close)-0.0002,"close":close})
        return out

class LiveMarketData:
    """Generic JSON REST adapter. Expects {candles:[{timestamp,open,high,low,close},...]}.
    Configure only with a provider whose API schema and usage terms you have verified.
    This does not connect to Pocket Option or bypass its controls.
    """
    name="live-adapter"
    def __init__(self, url: str, api_key: str=""):
        if not url: raise ValueError("LIVE_DATA_URL is required for live mode")
        self.url=url; self.api_key=api_key
    def get_candles(self, symbol: str, timeframe_minutes: int=1, limit: int=240) -> list[dict]:
        from urllib.parse import urlencode
        query=urlencode({"symbol":symbol,"timeframe":timeframe_minutes,"limit":limit})
        req=urllib.request.Request(self.url + ("&" if "?" in self.url else "?") + query)
        if self.api_key: req.add_header("Authorization", "Bearer "+self.api_key)
        req.add_header("Accept","application/json")
        with urllib.request.urlopen(req, timeout=15) as response:
            payload=json.loads(response.read().decode("utf-8"))
        rows=payload.get("candles")
        if not isinstance(rows,list) or len(rows)<60: raise ValueError("Provider must return at least 60 candles in 'candles'")
        normalized=[]
        for row in rows:
            item={k:float(row[k]) for k in ("open","high","low","close")}
            item["timestamp"]=row.get("timestamp")
            if item["high"] < max(item["open"],item["close"]) or item["low"] > min(item["open"],item["close"]):
                raise ValueError("Invalid OHLC candle")
            normalized.append(item)
        return normalized[-limit:]
