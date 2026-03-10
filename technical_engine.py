"""
Layer 2 — Technical Analysis Engine
Standard equity signals to confirm options chain signals.
"""
import yfinance as yf
import numpy as np
import pandas as pd
import ta
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")


def analyze_technicals(ticker_symbol: str) -> dict:
    """Full technical analysis for a ticker."""
    ticker = yf.Ticker(ticker_symbol)

    # Fetch historical data
    hist_daily = ticker.history(period="6mo", interval="1d")
    hist_weekly = ticker.history(period="2y", interval="1wk")

    if len(hist_daily) < 30:
        return {"error": "Insufficient price history for analysis"}

    close = hist_daily["Close"]
    high = hist_daily["High"]
    low = hist_daily["Low"]
    volume = hist_daily["Volume"]
    current_price = close.iloc[-1]

    # ─── TREND ANALYSIS ───
    trend = _analyze_trend(close, hist_weekly)

    # ─── MOVING AVERAGES ───
    ma_analysis = _analyze_moving_averages(close, current_price)

    # ─── MOMENTUM INDICATORS ───
    momentum = _analyze_momentum(hist_daily)

    # ─── SUPPORT & RESISTANCE ───
    sr_levels = _find_support_resistance(high, low, close, current_price)

    # ─── VOLUME ANALYSIS ───
    vol_analysis = _analyze_volume(hist_daily)

    # ─── FIBONACCI RETRACEMENT ───
    fib_levels = _compute_fibonacci(high, low, close)

    # ─── PATTERN DETECTION ───
    patterns = _detect_patterns(hist_daily)

    # ─── BOLLINGER BANDS ───
    bb = _analyze_bollinger(close)

    return {
        "current_price": round(current_price, 2),
        "trend": trend,
        "moving_averages": ma_analysis,
        "momentum": momentum,
        "support_resistance": sr_levels,
        "volume": vol_analysis,
        "fibonacci": fib_levels,
        "patterns": patterns,
        "bollinger": bb,
    }


def _analyze_trend(close, weekly_close):
    """Daily/weekly trend direction."""
    daily_trend = "Bullish" if close.iloc[-1] > close.iloc[-20] else "Bearish"

    if len(weekly_close) > 12:
        weekly_c = weekly_close["Close"]
        weekly_trend = "Bullish" if weekly_c.iloc[-1] > weekly_c.iloc[-12] else "Bearish"
        monthly_trend = "Bullish" if weekly_c.iloc[-1] > weekly_c.iloc[0] else "Bearish"
    else:
        weekly_trend = daily_trend
        monthly_trend = daily_trend

    # Trend strength
    sma20 = close.rolling(20).mean().iloc[-1]
    sma50 = close.rolling(50).mean().iloc[-1] if len(close) >= 50 else sma20

    if close.iloc[-1] > sma20 > sma50:
        strength = "Strong Uptrend"
    elif close.iloc[-1] < sma20 < sma50:
        strength = "Strong Downtrend"
    elif close.iloc[-1] > sma20:
        strength = "Mild Uptrend"
    elif close.iloc[-1] < sma20:
        strength = "Mild Downtrend"
    else:
        strength = "Sideways"

    return {
        "daily": daily_trend,
        "weekly": weekly_trend,
        "monthly": monthly_trend,
        "strength": strength,
    }


def _analyze_moving_averages(close, current_price):
    """20, 50, 200 EMA analysis."""
    ema20 = close.ewm(span=20).mean().iloc[-1]
    ema50 = close.ewm(span=50).mean().iloc[-1] if len(close) >= 50 else None
    ema200 = close.ewm(span=200).mean().iloc[-1] if len(close) >= 200 else None

    signals = []
    if current_price > ema20:
        signals.append("Price above 20 EMA — short-term bullish")
    else:
        signals.append("Price below 20 EMA — short-term bearish")

    if ema50:
        if current_price > ema50:
            signals.append("Price above 50 EMA — medium-term bullish")
        else:
            signals.append("Price below 50 EMA — medium-term bearish")

        if ema20 > ema50:
            signals.append("20/50 EMA bullish crossover")
        else:
            signals.append("20/50 EMA bearish crossover")

    if ema200:
        if current_price > ema200:
            signals.append("Price above 200 EMA — long-term bullish (golden zone)")
        else:
            signals.append("Price below 200 EMA — long-term bearish (death zone)")

    return {
        "ema20": round(ema20, 2),
        "ema50": round(ema50, 2) if ema50 else None,
        "ema200": round(ema200, 2) if ema200 else None,
        "signals": signals,
        "overall": "Bullish" if current_price > ema20 and (ema50 is None or current_price > ema50) else "Bearish",
    }


def _analyze_momentum(df):
    """RSI, MACD analysis."""
    close = df["Close"]

    # RSI
    rsi_series = ta.momentum.RSIIndicator(close, window=14).rsi()
    rsi = rsi_series.iloc[-1]

    if rsi > 70:
        rsi_signal = "Overbought — potential reversal down"
    elif rsi > 60:
        rsi_signal = "Bullish momentum — strong buying pressure"
    elif rsi < 30:
        rsi_signal = "Oversold — potential reversal up"
    elif rsi < 40:
        rsi_signal = "Bearish momentum — strong selling pressure"
    else:
        rsi_signal = "Neutral — no extreme momentum"

    # MACD
    macd_ind = ta.trend.MACD(close, window_slow=26, window_fast=12, window_sign=9)
    macd_line = macd_ind.macd().iloc[-1]
    signal_line = macd_ind.macd_signal().iloc[-1]
    histogram = macd_ind.macd_diff().iloc[-1]

    if macd_line > signal_line and histogram > 0:
        macd_signal = "Bullish — MACD above signal, positive histogram"
    elif macd_line < signal_line and histogram < 0:
        macd_signal = "Bearish — MACD below signal, negative histogram"
    else:
        macd_signal = "Mixed — watch for crossover"

    # Check for crossover
    prev_macd = macd_ind.macd().iloc[-2]
    prev_signal = macd_ind.macd_signal().iloc[-2]
    crossover = None
    if prev_macd < prev_signal and macd_line > signal_line:
        crossover = "Bullish crossover just occurred!"
    elif prev_macd > prev_signal and macd_line < signal_line:
        crossover = "Bearish crossover just occurred!"

    return {
        "rsi": round(rsi, 2),
        "rsi_signal": rsi_signal,
        "macd": round(macd_line, 4),
        "macd_signal_line": round(signal_line, 4),
        "macd_histogram": round(histogram, 4),
        "macd_signal": macd_signal,
        "macd_crossover": crossover,
        "overall": "Bullish" if rsi > 50 and macd_line > signal_line else ("Bearish" if rsi < 50 and macd_line < signal_line else "Neutral"),
    }


def _find_support_resistance(high, low, close, current_price):
    """Swing high/low detection + pivot points."""
    supports = []
    resistances = []

    # Swing highs and lows (last 60 bars, window of 5)
    n = min(len(high), 60)
    h = high.iloc[-n:].values
    l = low.iloc[-n:].values

    for i in range(2, n - 2):
        if h[i] > h[i - 1] and h[i] > h[i - 2] and h[i] > h[i + 1] and h[i] > h[i + 2]:
            resistances.append(round(float(h[i]), 2))
        if l[i] < l[i - 1] and l[i] < l[i - 2] and l[i] < l[i + 1] and l[i] < l[i + 2]:
            supports.append(round(float(l[i]), 2))

    # Pivot points (classic)
    prev_high = high.iloc[-2]
    prev_low = low.iloc[-2]
    prev_close = close.iloc[-2]
    pivot = (prev_high + prev_low + prev_close) / 3
    r1 = 2 * pivot - prev_low
    s1 = 2 * pivot - prev_high
    r2 = pivot + (prev_high - prev_low)
    s2 = pivot - (prev_high - prev_low)

    # Deduplicate and sort
    supports = sorted(set(supports), reverse=True)[:5]
    resistances = sorted(set(resistances))[:5]

    return {
        "supports": supports,
        "resistances": resistances,
        "pivot": round(pivot, 2),
        "r1": round(r1, 2),
        "r2": round(r2, 2),
        "s1": round(s1, 2),
        "s2": round(s2, 2),
        "nearest_support": supports[0] if supports else round(s1, 2),
        "nearest_resistance": resistances[0] if resistances else round(r1, 2),
    }


def _analyze_volume(df):
    """Volume trend and OBV."""
    volume = df["Volume"]
    close = df["Close"]

    avg_vol_20 = volume.rolling(20).mean().iloc[-1]
    current_vol = volume.iloc[-1]
    vol_ratio = current_vol / avg_vol_20 if avg_vol_20 > 0 else 1

    # OBV
    obv = ta.volume.OnBalanceVolumeIndicator(close, volume).on_balance_volume()
    obv_current = obv.iloc[-1]
    obv_prev = obv.iloc[-5]
    obv_direction = "Rising" if obv_current > obv_prev else "Falling"

    if vol_ratio > 1.5:
        vol_signal = "High volume — strong conviction in current move"
    elif vol_ratio < 0.5:
        vol_signal = "Low volume — weak conviction, potential reversal"
    else:
        vol_signal = "Average volume — normal trading activity"

    return {
        "current_volume": int(current_vol),
        "avg_volume_20d": int(avg_vol_20),
        "volume_ratio": round(vol_ratio, 2),
        "obv_direction": obv_direction,
        "volume_signal": vol_signal,
        "overall": "Bullish" if obv_direction == "Rising" and vol_ratio > 0.8 else ("Bearish" if obv_direction == "Falling" else "Neutral"),
    }


def _compute_fibonacci(high, low, close):
    """Fibonacci retracement from recent swing."""
    # Find recent swing high and low (last 60 bars)
    n = min(len(high), 60)
    swing_high = high.iloc[-n:].max()
    swing_low = low.iloc[-n:].min()
    current = close.iloc[-1]

    diff = swing_high - swing_low
    levels = {
        "0.0": round(swing_high, 2),
        "0.236": round(swing_high - 0.236 * diff, 2),
        "0.382": round(swing_high - 0.382 * diff, 2),
        "0.5": round(swing_high - 0.5 * diff, 2),
        "0.618": round(swing_high - 0.618 * diff, 2),
        "0.786": round(swing_high - 0.786 * diff, 2),
        "1.0": round(swing_low, 2),
    }

    # Determine nearest fib level
    current_pct = (swing_high - current) / diff if diff > 0 else 0.5
    if current_pct < 0.3:
        fib_signal = "Price near swing high — 0.236 retracement support below"
    elif current_pct < 0.5:
        fib_signal = "Price at 0.382–0.5 retracement — key decision zone"
    elif current_pct < 0.7:
        fib_signal = "Price at 0.618 golden ratio — strong support/bounce zone"
    else:
        fib_signal = "Price near swing low — deep retracement"

    return {
        "swing_high": round(swing_high, 2),
        "swing_low": round(swing_low, 2),
        "levels": levels,
        "signal": fib_signal,
    }


def _detect_patterns(df):
    """Simple chart pattern detection."""
    close = df["Close"].values
    high = df["High"].values
    low = df["Low"].values
    n = len(close)
    patterns = []

    if n < 20:
        return patterns

    # Double Top
    recent_highs = []
    for i in range(max(n - 30, 2), n - 2):
        if high[i] > high[i - 1] and high[i] > high[i + 1]:
            recent_highs.append((i, high[i]))
    if len(recent_highs) >= 2:
        h1, h2 = recent_highs[-2][1], recent_highs[-1][1]
        if abs(h1 - h2) / h1 < 0.02:
            patterns.append({"pattern": "Double Top", "signal": "Bearish reversal", "confidence": "Medium"})

    # Double Bottom
    recent_lows = []
    for i in range(max(n - 30, 2), n - 2):
        if low[i] < low[i - 1] and low[i] < low[i + 1]:
            recent_lows.append((i, low[i]))
    if len(recent_lows) >= 2:
        l1, l2 = recent_lows[-2][1], recent_lows[-1][1]
        if abs(l1 - l2) / l1 < 0.02:
            patterns.append({"pattern": "Double Bottom", "signal": "Bullish reversal", "confidence": "Medium"})

    # Consolidation / Triangle (narrowing range)
    recent_range = high[-10:] - low[-10:]
    older_range = high[-20:-10] - low[-20:-10]
    if np.mean(recent_range) < 0.7 * np.mean(older_range):
        patterns.append({"pattern": "Triangle / Consolidation", "signal": "Breakout imminent", "confidence": "Medium"})

    # Higher highs/lows (uptrend flag)
    if n >= 15:
        last5_highs = [high[i] for i in range(n - 5, n)]
        prev5_highs = [high[i] for i in range(n - 10, n - 5)]
        if min(last5_highs) > min(prev5_highs) and max(last5_highs) > max(prev5_highs):
            patterns.append({"pattern": "Higher Highs/Lows", "signal": "Bullish continuation", "confidence": "Medium"})
        elif max(last5_highs) < max(prev5_highs) and min(last5_highs) < min(prev5_highs):
            patterns.append({"pattern": "Lower Highs/Lows", "signal": "Bearish continuation", "confidence": "Medium"})

    if not patterns:
        patterns.append({"pattern": "No clear pattern", "signal": "Wait for confirmation", "confidence": "Low"})

    return patterns


def _analyze_bollinger(close):
    """Bollinger Bands analysis."""
    bb = ta.volatility.BollingerBands(close, window=20, window_dev=2)
    upper = bb.bollinger_hband().iloc[-1]
    middle = bb.bollinger_mavg().iloc[-1]
    lower = bb.bollinger_lband().iloc[-1]
    bandwidth = bb.bollinger_wband().iloc[-1]
    pct_b = bb.bollinger_pband().iloc[-1]
    current = close.iloc[-1]

    if current > upper:
        signal = "Price above upper band — overbought / strong momentum"
    elif current < lower:
        signal = "Price below lower band — oversold / strong selling"
    elif current > middle:
        signal = "Price in upper band zone — bullish bias"
    else:
        signal = "Price in lower band zone — bearish bias"

    squeeze = bandwidth < 0.1
    if squeeze:
        signal += " | Bollinger Squeeze detected — volatility expansion incoming"

    return {
        "upper": round(upper, 2),
        "middle": round(middle, 2),
        "lower": round(lower, 2),
        "bandwidth": round(bandwidth, 4),
        "percent_b": round(pct_b, 4),
        "signal": signal,
        "squeeze": squeeze,
    }
