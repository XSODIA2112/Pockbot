"""Multi-timeframe indicators using closed candles only."""
from __future__ import annotations
from typing import Sequence

def ema(values: Sequence[float], period: int) -> list[float]:
    if period <= 0: raise ValueError("period must be positive")
    if not values: return []
    alpha = 2.0/(period+1)
    out = [float(values[0])]
    for value in values[1:]:
        out.append(alpha*float(value)+(1-alpha)*out[-1])
    return out

def rsi(values: Sequence[float], period: int = 14) -> float:
    if len(values) < period+1: return 50.0
    gains=[]; losses=[]
    for a,b in zip(values[-period-1:-1], values[-period:]):
        d=b-a; gains.append(max(d,0)); losses.append(max(-d,0))
    ag=sum(gains)/period; al=sum(losses)/period
    if al == 0: return 100.0 if ag else 50.0
    return 100 - 100/(1+ag/al)

def aggregate(candles: list[dict], minutes: int) -> list[dict]:
    """Aggregate chronological M1 candles into closed N-minute bars."""
    if minutes < 1: raise ValueError("minutes must be >= 1")
    result=[]
    for i in range(0, len(candles)-minutes+1, minutes):
        group=candles[i:i+minutes]
        if len(group) != minutes: continue
        result.append({"open":group[0]["open"], "high":max(x["high"] for x in group),
                       "low":min(x["low"] for x in group), "close":group[-1]["close"],
                       "timestamp":group[-1].get("timestamp")})
    return result

def analyze(candles: list[dict]) -> dict:
    if len(candles) < 60: raise ValueError("Need at least 60 M1 candles")
    closes=[float(c["close"]) for c in candles]
    m5=[x["close"] for x in aggregate(candles,5)]
    m15=[x["close"] for x in aggregate(candles,15)]
    if len(m5)<20 or len(m15)<10: raise ValueError("Insufficient closed M5/M15 history")
    e20_15=ema(m15,20)[-1]; e50_15=ema(m15, min(50,len(m15)))[-1]
    trend="UP" if e20_15>e50_15 else "DOWN" if e20_15<e50_15 else "FLAT"
    e9_5=ema(m5,9)[-1]; e21_5=ema(m5,21)[-1]
    momentum="UP" if e9_5>e21_5 else "DOWN" if e9_5<e21_5 else "FLAT"
    r=rsi(closes,14)
    direction="CALL" if trend=="UP" and momentum=="UP" and r>50 else \
              "PUT" if trend=="DOWN" and momentum=="DOWN" and r<50 else "WAIT"
    score=sum([trend!="FLAT",momentum!="FLAT", (direction=="CALL" and r>55) or (direction=="PUT" and r<45),
               abs(closes[-1]-closes[-5])>0, direction!="WAIT"])
    return {"signal":direction,"score":int(score),"trend":trend,"momentum":momentum,"rsi":r}
