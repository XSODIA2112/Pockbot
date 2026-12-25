"""Validated technical indicators and conservative multi-timeframe analysis.

This module analyses supplied candles only. It never fetches or fabricates market data.
"""
from __future__ import annotations

from math import isfinite
from typing import Sequence


def _numbers(values: Sequence[float]) -> list[float]:
    result = [float(v) for v in values]
    if any(not isfinite(v) for v in result):
        raise ValueError("indicator input contains non-finite values")
    return result


def ema(values: Sequence[float], period: int) -> list[float]:
    if period <= 0:
        raise ValueError("period must be positive")
    vals = _numbers(values)
    if not vals:
        return []
    alpha = 2.0 / (period + 1)
    out = [vals[0]]
    for value in vals[1:]:
        out.append(alpha * value + (1 - alpha) * out[-1])
    return out


def rsi(values: Sequence[float], period: int = 14) -> float:
    vals = _numbers(values)
    if period <= 0:
        raise ValueError("period must be positive")
    if len(vals) < period + 1:
        raise ValueError("insufficient data for RSI")
    changes = [b - a for a, b in zip(vals[-period-1:-1], vals[-period:])]
    avg_gain = sum(max(x, 0.0) for x in changes) / period
    avg_loss = sum(max(-x, 0.0) for x in changes) / period
    if avg_loss == 0:
        return 100.0 if avg_gain else 50.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


def macd(values: Sequence[float], fast: int = 12, slow: int = 26,
         signal: int = 9) -> dict:
    vals = _numbers(values)
    if fast <= 0 or slow <= fast or signal <= 0:
        raise ValueError("MACD periods must satisfy 0 < fast < slow and signal > 0")
    if len(vals) < slow + signal:
        raise ValueError("insufficient data for MACD")
    fast_line, slow_line = ema(vals, fast), ema(vals, slow)
    line = [a - b for a, b in zip(fast_line, slow_line)]
    signal_line = ema(line, signal)
    return {"line": line[-1], "signal": signal_line[-1],
            "histogram": line[-1] - signal_line[-1]}


def _validate_candles(candles: list[dict]) -> list[dict]:
    if not isinstance(candles, list) or not candles:
        raise ValueError("no candles supplied")
    result = []
    previous_ts = None
    for candle in candles:
        try:
            row = {key: float(candle[key]) for key in ("open", "high", "low", "close")}
            ts = int(candle["timestamp"])
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError("each candle needs timestamp and numeric OHLC") from None
        if any(not isfinite(v) for v in row.values()):
            raise ValueError("candle contains non-finite OHLC")
        if row["high"] < max(row["open"], row["close"], row["low"]):
            raise ValueError("invalid candle high")
        if row["low"] > min(row["open"], row["close"], row["high"]):
            raise ValueError("invalid candle low")
        if previous_ts is not None and ts <= previous_ts:
            raise ValueError("candles must have strictly increasing timestamps")
        previous_ts = ts
        result.append({**row, "timestamp": ts})
    return result


def aggregate(candles: list[dict], minutes: int) -> list[dict]:
    """Aggregate timestamped M1 candles into complete clock-aligned bars."""
    if minutes < 1:
        raise ValueError("minutes must be >= 1")
    rows = _validate_candles(candles)
    width = minutes * 60
    buckets: dict[int, list[dict]] = {}
    for row in rows:
        start = (row["timestamp"] // width) * width
        buckets.setdefault(start, []).append(row)
    result = []
    for start in sorted(buckets):
        group = buckets[start]
        # Only accept full, consecutive minute bars in a clock-aligned bucket.
        if len(group) != minutes:
            continue
        if [x["timestamp"] for x in group] != list(range(start, start + width, 60)):
            continue
        result.append({
            "open": group[0]["open"],
            "high": max(x["high"] for x in group),
            "low": min(x["low"] for x in group),
            "close": group[-1]["close"],
            "timestamp": group[-1]["timestamp"],
        })
    return result


def _levels(candles: list[dict], window: int = 50) -> dict:
    sample = candles[-window:]
    return {"support": min(x["low"] for x in sample),
            "resistance": max(x["high"] for x in sample)}


def analyze(candles: list[dict]) -> dict:
    rows = _validate_candles(candles)
    if len(rows) < 200:
        raise ValueError("Need at least 200 validated M1 candles for EMA200")
    closes = [x["close"] for x in rows]
    m5 = aggregate(rows, 5)
    m15 = aggregate(rows, 15)
    if len(m5) < 50 or len(m15) < 20:
        raise ValueError("Insufficient complete clock-aligned M5/M15 history")

    e9 = ema(closes, 9)[-1]
    e20 = ema(closes, 20)[-1]
    e50 = ema(closes, 50)[-1]
    e200 = ema(closes, 200)[-1]
    e20_15, e50_15 = ema([x["close"] for x in m15], 20)[-1], ema([x["close"] for x in m15],  min(50, len(m15)))[-1]
    e9_5, e20_5 = ema([x["close"] for x in m5], 9)[-1], ema([x["close"] for x in m5], 20)[-1]
    trend = "UP" if e20_15 > e50_15 else "DOWN" if e20_15 < e50_15 else "FLAT"
    momentum = "UP" if e9_5 > e20_5 else "DOWN" if e9_5 < e20_5 else "FLAT"
    r = rsi(closes, 14)
    m = macd(closes)
    last = rows[-1]
    previous = rows[-2]
    bullish_candle = last["close"] > last["open"] and last["close"] > previous["high"]
    bearish_candle = last["close"] < last["open"] and last["close"] < previous["low"]
    recent = closes[-20:]
    mean = sum(recent) / len(recent)
    volatility = (sum((x - mean) ** 2 for x in recent) / len(recent)) ** 0.5
    avg_range = sum(x["high"] - x["low"] for x in rows[-20:]) / 20
    noisy = avg_range == 0 or volatility < avg_range * 0.15
    above_long_trend = closes[-1] > e200
    call_ok = trend == momentum == "UP" and r > 52 and m["histogram"] > 0 and above_long_trend and not noisy
    put_ok = trend == momentum == "DOWN" and r < 48 and m["histogram"] < 0 and not above_long_trend and not noisy
    direction = "CALL" if call_ok else "PUT" if put_ok else "WAIT"
    levels = _levels(rows)
    score = sum((trend == "UP" if direction == "CALL" else trend == "DOWN",
                 momentum == "UP" if direction == "CALL" else momentum == "DOWN",
                 r > 55 if direction == "CALL" else r < 45,
                 m["histogram"] > 0 if direction == "CALL" else m["histogram"] < 0,
                 bullish_candle if direction == "CALL" else bearish_candle)) if direction != "WAIT" else 0
    return {
        "signal": direction, "score": int(score), "trend": trend,
        "momentum": momentum, "rsi": r,
        "ema": {"9": e9, "20": e20, "50": e50, "200": e200},
        "macd": m, "support": levels["support"],
        "resistance": levels["resistance"], "volatility": volatility,
        "noisy": noisy, "candle_confirmation": bullish_candle if direction == "CALL" else bearish_candle if direction == "PUT" else False,
        "timestamp": last["timestamp"],
    }
