"""Technical analysis helpers for closed OHLC candles.

Signals are educational decision support, never execution instructions.
"""
from __future__ import annotations

from typing import Sequence


def ema(values: Sequence[float], period: int) -> list[float]:
    if period <= 0:
        raise ValueError("period must be positive")
    if not values:
        return []
    alpha = 2.0 / (period + 1)
    out = [float(values[0])]
    for value in values[1:]:
        out.append(alpha * float(value) + (1 - alpha) * out[-1])
    return out


def rsi(values: Sequence[float], period: int = 14) -> float:
    """Wilder RSI; returns neutral 50 when history is insufficient."""
    if period <= 0:
        raise ValueError("period must be positive")
    if len(values) < period + 1:
        return 50.0
    changes = [float(b) - float(a) for a, b in zip(values[:-1], values[1:])]
    gains = [max(x, 0.0) for x in changes]
    losses = [max(-x, 0.0) for x in changes]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for gain, loss in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


def macd(values: Sequence[float], fast: int = 12, slow: int = 26,
         signal: int = 9) -> dict:
    if min(fast, slow, signal) <= 0 or fast >= slow:
        raise ValueError("MACD periods must be positive and fast < slow")
    if len(values) < slow + signal:
        raise ValueError("Insufficient history for MACD")
    fast_line, slow_line = ema(values, fast), ema(values, slow)
    line = [a - b for a, b in zip(fast_line, slow_line)]
    signal_line = ema(line, signal)
    return {"macd": line[-1], "signal": signal_line[-1],
            "histogram": line[-1] - signal_line[-1]}


def aggregate(candles: list[dict], minutes: int) -> list[dict]:
    """Aggregate only complete, correctly aligned N-minute bars."""
    if minutes < 1:
        raise ValueError("minutes must be >= 1")
    if not candles:
        return []
    if any(row.get("timestamp") is None for row in candles):
        # Without timestamps, only positional aggregation is possible.
        groups = [candles[i:i + minutes]
                  for i in range(0, len(candles) - minutes + 1, minutes)]
    else:
        buckets: dict[int, list[dict]] = {}
        span = minutes * 60
        for row in candles:
            timestamp = int(row["timestamp"])
            buckets.setdefault(timestamp // span, []).append(row)
        groups = []
        for bucket in sorted(buckets):
            group = buckets[bucket]
            times = [int(row["timestamp"]) for row in group]
            if (len(group) == minutes
                    and times == list(range(bucket * span,
                                            (bucket + 1) * span, 60))):
                groups.append(group)
    return [{
        "open": float(group[0]["open"]),
        "high": max(float(row["high"]) for row in group),
        "low": min(float(row["low"]) for row in group),
        "close": float(group[-1]["close"]),
        "timestamp": group[-1].get("timestamp"),
    } for group in groups]


def _atr(candles: list[dict], period: int = 14) -> float:
    if len(candles) < period + 1:
        return 0.0
    true_ranges = []
    for previous, current in zip(candles[:-1], candles[1:]):
        high, low = float(current["high"]), float(current["low"])
        prev_close = float(previous["close"])
        true_ranges.append(max(high - low, abs(high - prev_close),
                               abs(low - prev_close)))
    value = sum(true_ranges[:period]) / period
    for tr in true_ranges[period:]:
        value = (value * (period - 1) + tr) / period
    return value


def _levels(candles: list[dict], lookback: int = 50) -> tuple[float, float]:
    window = candles[-lookback:]
    return (min(float(x["low"]) for x in window),
            max(float(x["high"]) for x in window))


def analyze(candles: list[dict]) -> dict:
    """Analyze chronological M1 candles; callers must exclude forming bars."""
    if len(candles) < 200:
        raise ValueError("Need at least 200 M1 candles for EMA200")
    required = ("open", "high", "low", "close")
    normalized = []
    previous_time = None
    for candle in candles:
        if any(k not in candle for k in required):
            raise ValueError("Candle is missing OHLC fields")
        row = {key: float(candle[key]) for key in required}
        if (row["high"] < max(row["open"], row["close"])
                or row["low"] > min(row["open"], row["close"])
                or row["high"] < row["low"]):
            raise ValueError("Invalid OHLC candle")
        timestamp = candle.get("timestamp")
        if timestamp is not None and previous_time is not None:
            if int(timestamp) - int(previous_time) != 60:
                raise ValueError("M1 candle history contains a gap")
        if timestamp is not None:
            previous_time = timestamp
        row["timestamp"] = timestamp
        normalized.append(row)

    closes = [row["close"] for row in normalized]
    e9, e20 = ema(closes, 9)[-1], ema(closes, 20)[-1]
    e50, e200 = ema(closes, 50)[-1], ema(closes, 200)[-1]
    r = rsi(closes, 14)
    m = macd(closes)
    m5 = aggregate(normalized, 5)
    m15 = aggregate(normalized, 15)
    if len(m5) < 40 or len(m15) < 21:
        raise ValueError("Need at least 40 complete M5 and 21 complete M15 candles")
    m5_closes = [row["close"] for row in m5]
    m15_closes = [row["close"] for row in m15]
    trend = "UP" if e20 > e50 > e200 else "DOWN" if e20 < e50 < e200 else "FLAT"
    momentum = "UP" if ema(m5_closes, 9)[-1] > ema(m5_closes, 21)[-1] else "DOWN"
    htf = "UP" if ema(m15_closes, 9)[-1] > ema(m15_closes, 21)[-1] else "DOWN"
    macd_up = m["macd"] > m["signal"] and m["histogram"] > 0
    macd_down = m["macd"] < m["signal"] and m["histogram"] < 0
    direction = "WAIT"
    if trend == momentum == htf == "UP" and r > 50 and macd_up:
        direction = "CALL"
    elif trend == momentum == htf == "DOWN" and r < 50 and macd_down:
        direction = "PUT"
    support, resistance = _levels(normalized)
    atr = _atr(normalized)
    price = closes[-1]
    volatility = ("HIGH" if price and atr / price > 0.002 else
                  "LOW" if price and atr / price < 0.0003 else "NORMAL")
    score = sum((trend != "FLAT", momentum == htf,
                 (direction == "CALL" and r >= 55) or
                 (direction == "PUT" and r <= 45),
                 macd_up if direction == "CALL" else
                 macd_down if direction == "PUT" else False,
                 direction != "WAIT"))
    return {
        "signal": direction, "score": int(score), "trend": trend,
        "momentum": momentum, "higher_timeframe": htf, "rsi": r,
        "ema9": e9, "ema20": e20, "ema50": e50, "ema200": e200,
        "macd": m["macd"], "macd_signal": m["signal"],
        "macd_histogram": m["histogram"], "support": support,
        "resistance": resistance, "atr": atr, "volatility": volatility,
    }
