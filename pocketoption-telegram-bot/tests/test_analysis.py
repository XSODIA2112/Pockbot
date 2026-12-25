import math
import pytest
from analysis import ema, rsi, macd, aggregate, analyze


def candles(n=1500, start=0):
    out = []
    for i in range(n):
        c = 1.0 + i * 0.0001 + 0.0002 * math.sin(i / 5)
        out.append({"timestamp": (start + i) * 60, "open": c - 0.00005,
                    "high": c + 0.0001, "low": c - 0.0001, "close": c})
    return out


def test_ema():
    assert ema([1, 2, 3], 2)[0] == 1
    assert ema([1, 2, 3], 2)[-1] > 2


def test_rsi_uptrend():
    assert rsi(list(range(30))) == 100


def test_rsi_insufficient_history_is_neutral():
    assert rsi([1, 2, 3], 14) == 50


def test_macd_shape_and_histogram():
    result = macd(list(range(100)))
    assert set(result) == {"macd", "signal", "histogram"}
    assert result["histogram"] == pytest.approx(result["macd"] - result["signal"])


def test_aggregate():
    bars = aggregate(candles(10), 5)
    assert len(bars) == 2 and bars[0]["timestamp"] == 240


def test_aggregate_aligns_to_clock_boundaries():
    bars = aggregate(candles(10, start=1), 5)
    assert len(bars) == 1
    assert bars[0]["timestamp"] == 540


def test_aggregate_does_not_bridge_missing_minute():
    rows = candles(10)
    rows[5]["timestamp"] = rows[4]["timestamp"] + 120
    bars = aggregate(rows, 5)
    assert len(bars) == 1


def test_analyze_rejects_m1_gap():
    rows = candles()
    rows[100]["timestamp"] += 60
    with pytest.raises(ValueError, match="gap"):
        analyze(rows)


def test_analyze_exposes_full_indicator_set():
    result = analyze(candles())
    assert result["signal"] in {"CALL", "PUT", "WAIT"}
    assert 0 <= result["score"] <= 5
    for key in ("ema9", "ema20", "ema50", "ema200", "macd",
                "macd_signal", "support", "resistance", "atr", "volatility"):
        assert key in result


def test_analyze_requires_ema200_history():
    with pytest.raises(ValueError):
        analyze(candles(100))
