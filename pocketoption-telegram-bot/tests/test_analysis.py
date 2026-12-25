import math
import pytest

from analysis import ema, rsi, macd, aggregate, analyze


def candles(n=600):
    out = []
    for i in range(n):
        c = 1.0 + i * 0.0001 + 0.0002 * math.sin(i / 5)
        out.append({
            "timestamp": i * 60, "open": c - 0.00005,
            "high": c + 0.0001, "low": c - 0.0001, "close": c,
        })
    return out


def test_ema():
    assert ema([1, 2, 3], 2)[0] == 1
    assert ema([1, 2, 3], 2)[-1] > 2


def test_rsi_uptrend():
    assert rsi(list(range(30))) == 100


def test_rsi_rejects_short_history():
    with pytest.raises(ValueError):
        rsi([1, 2, 3], 14)


def test_macd_shape():
    result = macd(list(range(100)))
    assert set(result) == {"line", "signal", "histogram"}


def test_aggregate():
    bars = aggregate(candles(10), 5)
    assert len(bars) == 2 and bars[0]["timestamp"] == 240


def test_aggregate_skips_incomplete_bucket():
    rows = candles(7)
    assert len(aggregate(rows, 5)) == 1


def test_analyze_shape_and_indicators():
    result = analyze(candles())
    assert result["signal"] in {"CALL", "PUT", "WAIT"}
    assert 0 <= result["score"] <= 5
    assert set(result["ema"]) == {"9", "20", "50", "200"}
    assert set(result["macd"]) == {"line", "signal", "histogram"}
    assert "support" in result and "resistance" in result


def test_analyze_rejects_non_chronological_data():
    rows = candles()
    rows[10]["timestamp"] = rows[9]["timestamp"]
    with pytest.raises(ValueError, match="increasing"):
        analyze(rows)


def test_analyze_requires_ema200_history():
    with pytest.raises(ValueError, match="200"):
        analyze(candles(100))
