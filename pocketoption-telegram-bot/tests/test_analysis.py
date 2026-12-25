import math
from analysis import ema, rsi, aggregate, analyze

def candles(n=240):
    out=[]
    for i in range(n):
        c=1.0+i*0.0001+0.0002*math.sin(i/5)
        out.append({"timestamp":i*60,"open":c-0.00005,"high":c+0.0001,"low":c-0.0001,"close":c})
    return out

def test_ema():
    assert ema([1,2,3],2)[0] == 1
    assert ema([1,2,3],2)[-1] > 2

def test_rsi_uptrend():
    assert rsi(list(range(30))) == 100

def test_aggregate():
    bars=aggregate(candles(10),5)
    assert len(bars)==2 and bars[0]["timestamp"]==240

def test_analyze_shape():
    result=analyze(candles())
    assert result["signal"] in {"CALL","PUT","WAIT"}
    assert 0 <= result["score"] <= 5
