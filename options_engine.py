"""
Layer 1 — Options Chain Analysis Engine
Primary signal layer: IV analysis, OI walls, Greeks, GEX, flow detection.
Supports swing trading (30-60 DTE), handles off-market hours gracefully.
"""
import yfinance as yf
import numpy as np
import pandas as pd
import mibian
from datetime import datetime, timedelta
from scipy.stats import norm
import warnings
warnings.filterwarnings("ignore")


def _safe_float(val, default=0.0):
    try:
        v = float(val)
        return v if np.isfinite(v) else default
    except:
        return default


def _safe_int(val, default=0):
    try:
        v = int(val)
        return v if v >= 0 else default
    except:
        return default


def _get_price(row):
    """Get best available price: ask > mid > lastPrice."""
    ask = _safe_float(row.get("ask", 0))
    bid = _safe_float(row.get("bid", 0))
    last = _safe_float(row.get("lastPrice", 0))
    if ask > 0 and bid > 0:
        return ask  # use ask for entry
    if last > 0:
        return last
    if ask > 0:
        return ask
    return bid


def _compute_greeks_mibian(S, K, T_days, r, iv_pct):
    """Compute Greeks using mibian Black-Scholes."""
    try:
        if T_days <= 0 or iv_pct <= 0 or S <= 0 or K <= 0:
            return {}
        bs = mibian.BS([S, K, r, T_days], volatility=iv_pct)
        return {
            "call_delta": _safe_float(bs.callDelta),
            "put_delta": _safe_float(bs.putDelta),
            "gamma": _safe_float(bs.gamma),
            "theta": _safe_float(bs.callTheta),
            "vega": _safe_float(bs.vega),
        }
    except:
        return {}


def _compute_iv_from_price(S, K, T_days, r, option_price, option_type="call"):
    """Compute implied volatility from option price using mibian."""
    try:
        if T_days <= 0 or option_price <= 0.01 or S <= 0 or K <= 0:
            return None
        if option_type == "call":
            iv_obj = mibian.BS([S, K, r, T_days], callPrice=option_price)
        else:
            iv_obj = mibian.BS([S, K, r, T_days], putPrice=option_price)
        iv = _safe_float(iv_obj.impliedVolatility, 0)
        if 0 < iv < 500:
            return iv
        return None
    except:
        return None


def _find_best_expiry(ticker, exp_dates, min_dte=14, max_dte=60, prefer_dte=35):
    """Find the best expiry with actual OI data, preferring swing-trade range."""
    candidates = [e for e in exp_dates if min_dte <= e["dte"] <= max_dte]
    if not candidates:
        candidates = [e for e in exp_dates if e["dte"] >= min_dte][:5]
    if not candidates:
        candidates = exp_dates[:5]

    best = None
    best_oi = -1

    for e in candidates:
        try:
            chain = ticker.option_chain(e["date"])
            total_oi = int(chain.calls["openInterest"].sum()) + int(chain.puts["openInterest"].sum())
            total_vol = int(chain.calls["volume"].fillna(0).sum()) + int(chain.puts["volume"].fillna(0).sum())
            # Score based on OI + volume (volume matters when OI is stale)
            score = total_oi * 2 + total_vol
            if score > best_oi:
                best_oi = score
                best = e
        except:
            continue

    # If no good OI found, pick closest to preferred DTE
    if best is None or best_oi == 0:
        best = min(candidates, key=lambda x: abs(x["dte"] - prefer_dte)) if candidates else exp_dates[0]

    return best


def analyze_options_chain(ticker_symbol: str) -> dict:
    """Full options chain analysis for a ticker."""
    ticker = yf.Ticker(ticker_symbol)

    # Get current price with multiple fallbacks
    current_price = None
    try:
        info = ticker.info
        current_price = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
    except:
        pass
    if not current_price:
        try:
            hist = ticker.history(period="5d")
            if len(hist) > 0:
                current_price = float(hist["Close"].iloc[-1])
        except:
            pass
    if not current_price:
        current_price = 100

    expirations = ticker.options
    if not expirations:
        return {"error": "No options data available for this ticker"}

    today = datetime.now()
    exp_dates = []
    for exp in expirations:
        exp_dt = datetime.strptime(exp, "%Y-%m-%d")
        dte = (exp_dt - today).days
        if dte >= 1:
            exp_dates.append({"date": exp, "dte": dte})

    if not exp_dates:
        return {"error": "No valid expiration dates found"}

    exp_dates.sort(key=lambda x: x["dte"])

    # ─── SMART EXPIRY SELECTION (swing trade optimized) ───
    # Front month: nearest with DTE >= 7 (for IV analysis)
    front_exp = next((e for e in exp_dates if e["dte"] >= 7), exp_dates[0])

    # Analysis expiry: best available with OI data in 14-60 DTE swing range
    analysis_exp = _find_best_expiry(ticker, exp_dates, min_dte=14, max_dte=60, prefer_dte=35)

    # Back month: 45-90 DTE for term structure comparison
    back_exp = next((e for e in exp_dates if e["dte"] >= 60), exp_dates[-1])

    # Target expiry for trade rec: 21-60 DTE (swing trade window)
    target_exp = _find_best_expiry(ticker, exp_dates, min_dte=21, max_dte=60, prefer_dte=35)

    # Use analysis_exp for the main chain analysis (where OI data is best)
    try:
        chain = ticker.option_chain(analysis_exp["date"])
        calls = chain.calls.copy()
        puts = chain.puts.copy()
    except Exception as e:
        return {"error": f"Failed to fetch options chain: {str(e)}"}

    r = 5.0
    T_days = max(analysis_exp["dte"], 1)

    # ─── IV ANALYSIS ───
    iv_analysis = _compute_iv_analysis(calls, puts, current_price, T_days, r, ticker, expirations, exp_dates, analysis_exp, back_exp)

    # ─── OI ANALYSIS (aggregate across multiple expirations for better data) ───
    oi_analysis = _compute_oi_analysis_multi(ticker, exp_dates, calls, puts, current_price)

    # ─── VOLUME & FLOW ANALYSIS ───
    flow_analysis = _compute_flow_analysis(calls, puts, current_price, T_days, r)

    # ─── GREEKS ANALYSIS ───
    greeks_analysis = _compute_greeks_analysis(calls, puts, current_price, T_days, r)

    # ─── VOLATILITY SURFACE ───
    vol_surface = _compute_vol_surface(calls, puts, current_price, T_days, r)

    # ─── TARGET EXPIRY CHAIN (for trade recommendations) ───
    trade_chain = _get_trade_chain(ticker, target_exp, current_price, r)

    return {
        "current_price": current_price,
        "analysis_expiry": analysis_exp["date"],
        "analysis_dte": analysis_exp["dte"],
        "front_expiry": front_exp["date"],
        "front_dte": front_exp["dte"],
        "target_expiry": target_exp["date"],
        "target_dte": target_exp["dte"],
        "iv_analysis": iv_analysis,
        "oi_analysis": oi_analysis,
        "flow_analysis": flow_analysis,
        "greeks_analysis": greeks_analysis,
        "vol_surface": vol_surface,
        "trade_chain": trade_chain,
        "all_expirations": [e["date"] for e in exp_dates[:10]],
        "market_note": _get_market_note(calls),
    }


def _get_market_note(calls):
    """Detect if market is closed (bid/ask = 0) and add note."""
    sample = calls.head(5)
    if sample["bid"].sum() == 0 and sample["ask"].sum() == 0:
        return "Market is closed — showing last traded prices. OI updates at market open."
    return None


def _compute_iv_analysis(calls, puts, S, T_days, r, ticker, expirations, exp_dates, front_exp, back_exp):
    """Compute IV metrics: ATM IV, IVR, IVP, skew, term structure."""
    all_strikes = sorted(calls["strike"].unique())
    atm_strike = min(all_strikes, key=lambda x: abs(x - S)) if all_strikes else S

    atm_call_iv = None
    atm_put_iv = None

    atm_calls = calls[calls["strike"] == atm_strike]
    atm_puts = puts[puts["strike"] == atm_strike]

    if len(atm_calls) > 0:
        row = atm_calls.iloc[0]
        iv = row.get("impliedVolatility", None)
        if iv and _safe_float(iv) > 0.0001:
            atm_call_iv = _safe_float(iv) * 100
        else:
            price = _get_price(row)
            if price > 0:
                atm_call_iv = _compute_iv_from_price(S, atm_strike, T_days, r, price, "call")

    if len(atm_puts) > 0:
        row = atm_puts.iloc[0]
        iv = row.get("impliedVolatility", None)
        if iv and _safe_float(iv) > 0.0001:
            atm_put_iv = _safe_float(iv) * 100
        else:
            price = _get_price(row)
            if price > 0:
                atm_put_iv = _compute_iv_from_price(S, atm_strike, T_days, r, price, "put")

    current_iv = atm_call_iv or atm_put_iv or 30.0

    # IV Rank & Percentile
    iv_rank, iv_percentile = _compute_ivr_ivp(ticker, current_iv)

    # IV Skew
    otm_put_strike = min(all_strikes, key=lambda x: abs(x - S * 0.95)) if all_strikes else S * 0.95
    otm_call_strike = min(all_strikes, key=lambda x: abs(x - S * 1.05)) if all_strikes else S * 1.05
    otm_put_iv = _get_iv_at_strike(puts, otm_put_strike, S, T_days, r, "put")
    otm_call_iv = _get_iv_at_strike(calls, otm_call_strike, S, T_days, r, "call")
    iv_skew = (otm_put_iv or current_iv) - (otm_call_iv or current_iv)

    # Term structure
    front_iv = current_iv
    back_iv = current_iv
    if back_exp["date"] != front_exp["date"]:
        try:
            back_chain = ticker.option_chain(back_exp["date"])
            back_calls = back_chain.calls
            back_atm = back_calls.iloc[(back_calls["strike"] - S).abs().argsort()[:1]]
            if len(back_atm) > 0:
                biv = back_atm.iloc[0].get("impliedVolatility", None)
                if biv and _safe_float(biv) > 0.0001:
                    back_iv = _safe_float(biv) * 100
                else:
                    price = _get_price(back_atm.iloc[0])
                    if price > 0:
                        back_iv = _compute_iv_from_price(S, back_atm.iloc[0]["strike"], max(back_exp["dte"], 1), r, price, "call") or current_iv
        except:
            pass

    term_structure = "contango" if back_iv > front_iv else "backwardation"

    if iv_rank < 30:
        iv_signal = "IV is cheap — buy options (debit strategies)"
    elif iv_rank > 70:
        iv_signal = "IV is expensive — sell premium / use spreads"
    else:
        iv_signal = "IV is neutral — no strong IV edge"

    return {
        "atm_strike": atm_strike,
        "atm_call_iv": round(atm_call_iv, 2) if atm_call_iv else None,
        "atm_put_iv": round(atm_put_iv, 2) if atm_put_iv else None,
        "current_iv": round(current_iv, 2),
        "iv_rank": round(iv_rank, 1),
        "iv_percentile": round(iv_percentile, 1),
        "iv_skew": round(iv_skew, 2),
        "skew_interpretation": "Fear (put premium)" if iv_skew > 2 else ("Greed (call premium)" if iv_skew < -2 else "Neutral"),
        "front_iv": round(front_iv, 2),
        "back_iv": round(back_iv, 2),
        "term_structure": term_structure,
        "iv_signal": iv_signal,
    }


def _compute_ivr_ivp(ticker, current_iv):
    """Compute IV Rank and IV Percentile using historical volatility as proxy."""
    try:
        hist = ticker.history(period="1y")
        if len(hist) < 30:
            return 50.0, 50.0
        returns = hist["Close"].pct_change().dropna()
        rolling_vol = returns.rolling(window=20).std() * np.sqrt(252) * 100
        rolling_vol = rolling_vol.dropna()
        if len(rolling_vol) < 10:
            return 50.0, 50.0
        vol_min = rolling_vol.min()
        vol_max = rolling_vol.max()
        if vol_max - vol_min > 0:
            iv_rank = ((current_iv - vol_min) / (vol_max - vol_min)) * 100
        else:
            iv_rank = 50.0
        iv_percentile = (rolling_vol < current_iv).sum() / len(rolling_vol) * 100
        return max(0, min(100, iv_rank)), max(0, min(100, iv_percentile))
    except:
        return 50.0, 50.0


def _get_iv_at_strike(chain_df, strike, S, T_days, r, opt_type):
    """Get IV at a specific strike."""
    rows = chain_df[chain_df["strike"] == strike]
    if len(rows) > 0:
        row = rows.iloc[0]
        iv = row.get("impliedVolatility", None)
        if iv and _safe_float(iv) > 0.0001:
            return _safe_float(iv) * 100
        price = _get_price(row)
        if price > 0:
            return _compute_iv_from_price(S, strike, T_days, r, price, opt_type)
    return None


def _compute_oi_analysis_multi(ticker, exp_dates, primary_calls, primary_puts, S):
    """OI analysis across multiple expirations for richer data."""
    all_call_oi = {}
    all_put_oi = {}
    total_call_oi = 0
    total_put_oi = 0

    # Aggregate OI across top 4 expirations for better wall detection
    exps_to_check = exp_dates[:6]
    for e in exps_to_check:
        try:
            chain = ticker.option_chain(e["date"])
            for _, row in chain.calls.iterrows():
                strike = row["strike"]
                oi = _safe_int(row.get("openInterest", 0))
                vol = _safe_int(row.get("volume", 0))
                # Use volume as proxy when OI is 0 (off-hours)
                effective = oi if oi > 0 else vol
                all_call_oi[strike] = all_call_oi.get(strike, 0) + effective
                total_call_oi += oi

            for _, row in chain.puts.iterrows():
                strike = row["strike"]
                oi = _safe_int(row.get("openInterest", 0))
                vol = _safe_int(row.get("volume", 0))
                effective = oi if oi > 0 else vol
                all_put_oi[strike] = all_put_oi.get(strike, 0) + effective
                total_put_oi += oi
        except:
            continue

    # If total OI is still 0, fall back to volume-only from primary chain
    if total_call_oi == 0 and total_put_oi == 0:
        for _, row in primary_calls.iterrows():
            strike = row["strike"]
            vol = _safe_int(row.get("volume", 0))
            all_call_oi[strike] = all_call_oi.get(strike, 0) + vol
        for _, row in primary_puts.iterrows():
            strike = row["strike"]
            vol = _safe_int(row.get("volume", 0))
            all_put_oi[strike] = all_put_oi.get(strike, 0) + vol

    # Top 3 walls
    call_sorted = sorted(all_call_oi.items(), key=lambda x: x[1], reverse=True)[:3]
    put_sorted = sorted(all_put_oi.items(), key=lambda x: x[1], reverse=True)[:3]

    call_oi_walls = [{"strike": s, "oi": o} for s, o in call_sorted]
    put_oi_walls = [{"strike": s, "oi": o} for s, o in put_sorted]

    # Max Pain (evaluate at each strike for minimum total pain)
    all_strikes = sorted(set(list(all_call_oi.keys()) + list(all_put_oi.keys())))
    max_pain_strike = S
    min_pain_value = float("inf")

    for eval_strike in all_strikes:
        c_pain = sum(max(eval_strike - k, 0) * v for k, v in all_call_oi.items())
        p_pain = sum(max(k - eval_strike, 0) * v for k, v in all_put_oi.items())
        total = c_pain + p_pain
        if total < min_pain_value:
            min_pain_value = total
            max_pain_strike = eval_strike

    sum_call = sum(all_call_oi.values())
    sum_put = sum(all_put_oi.values())
    oi_ratio = round(sum_call / max(sum_put, 1), 2)

    # Use volume as label when OI is stale
    data_source = "OI" if total_call_oi + total_put_oi > 0 else "Volume (OI unavailable off-hours)"

    return {
        "call_oi_walls": call_oi_walls,
        "put_oi_walls": put_oi_walls,
        "max_pain": max_pain_strike,
        "total_call_oi": sum_call,
        "total_put_oi": sum_put,
        "call_put_oi_ratio": oi_ratio,
        "oi_bias": "Bullish (more call activity)" if oi_ratio > 1.2 else ("Bearish (more put activity)" if oi_ratio < 0.8 else "Neutral"),
        "data_source": data_source,
        "expirations_scanned": len(exps_to_check),
    }


def _compute_flow_analysis(calls, puts, S, T_days, r):
    """Volume analysis, unusual activity, delta-adjusted flow."""
    calls_with_ratio = calls.copy()
    oi_col = calls_with_ratio["openInterest"].replace(0, np.nan)
    vol_col = calls_with_ratio["volume"].fillna(0)
    calls_with_ratio["vol_oi_ratio"] = vol_col / oi_col.fillna(vol_col.clip(lower=1))

    puts_with_ratio = puts.copy()
    oi_col_p = puts_with_ratio["openInterest"].replace(0, np.nan)
    vol_col_p = puts_with_ratio["volume"].fillna(0)
    puts_with_ratio["vol_oi_ratio"] = vol_col_p / oi_col_p.fillna(vol_col_p.clip(lower=1))

    # High-volume strikes (volume > 3x OI, or just high volume when OI=0)
    uoa_calls = calls_with_ratio[
        (calls_with_ratio["vol_oi_ratio"] > 3) | ((calls_with_ratio["openInterest"] == 0) & (calls_with_ratio["volume"].fillna(0) > 100))
    ][["strike", "volume", "openInterest", "vol_oi_ratio"]].nlargest(5, "volume")

    uoa_puts = puts_with_ratio[
        (puts_with_ratio["vol_oi_ratio"] > 3) | ((puts_with_ratio["openInterest"] == 0) & (puts_with_ratio["volume"].fillna(0) > 100))
    ][["strike", "volume", "openInterest", "vol_oi_ratio"]].nlargest(5, "volume")

    uoa_list = []
    for _, row in uoa_calls.iterrows():
        if _safe_int(row.get("volume", 0)) > 0:
            uoa_list.append({"type": "CALL", "strike": row["strike"],
                "volume": _safe_int(row["volume"]), "oi": _safe_int(row["openInterest"]),
                "ratio": round(_safe_float(row["vol_oi_ratio"], 0), 1)})
    for _, row in uoa_puts.iterrows():
        if _safe_int(row.get("volume", 0)) > 0:
            uoa_list.append({"type": "PUT", "strike": row["strike"],
                "volume": _safe_int(row["volume"]), "oi": _safe_int(row["openInterest"]),
                "ratio": round(_safe_float(row["vol_oi_ratio"], 0), 1)})

    # Delta-adjusted net flow
    net_call_flow = 0
    net_put_flow = 0
    for _, row in calls.iterrows():
        vol = _safe_float(row.get("volume", 0))
        iv = _safe_float(row.get("impliedVolatility", 0))
        if iv > 0.0001 and vol > 0:
            greeks = _compute_greeks_mibian(S, row["strike"], T_days, r, iv * 100)
            delta = greeks.get("call_delta", 0.5)
            net_call_flow += vol * delta
    for _, row in puts.iterrows():
        vol = _safe_float(row.get("volume", 0))
        iv = _safe_float(row.get("impliedVolatility", 0))
        if iv > 0.0001 and vol > 0:
            greeks = _compute_greeks_mibian(S, row["strike"], T_days, r, iv * 100)
            delta = abs(greeks.get("put_delta", -0.5))
            net_put_flow += vol * delta

    delta_adj_flow = net_call_flow - net_put_flow
    total_call_vol = int(calls["volume"].fillna(0).sum())
    total_put_vol = int(puts["volume"].fillna(0).sum())

    return {
        "total_call_volume": total_call_vol,
        "total_put_volume": total_put_vol,
        "put_call_vol_ratio": round(total_put_vol / max(total_call_vol, 1), 2),
        "unusual_activity": uoa_list,
        "delta_adjusted_flow": round(delta_adj_flow, 0),
        "flow_signal": "Bullish institutional flow" if delta_adj_flow > 100 else ("Bearish institutional flow" if delta_adj_flow < -100 else "Neutral flow"),
    }


def _compute_greeks_analysis(calls, puts, S, T_days, r):
    """Greeks per strike, GEX computation."""
    greeks_data = []
    gex_data = []

    for _, row in calls.iterrows():
        strike = row["strike"]
        iv = _safe_float(row.get("impliedVolatility", 0)) * 100
        oi = _safe_int(row.get("openInterest", 0))
        vol = _safe_int(row.get("volume", 0))
        effective_size = oi if oi > 0 else vol

        if iv > 0.01:
            g = _compute_greeks_mibian(S, strike, T_days, r, iv)
            if g:
                greeks_data.append({
                    "type": "CALL", "strike": strike,
                    "delta": round(g.get("call_delta", 0), 4),
                    "gamma": round(g.get("gamma", 0), 6),
                    "theta": round(g.get("theta", 0), 4),
                    "vega": round(g.get("vega", 0), 4),
                    "iv": round(iv, 2), "oi": oi, "volume": vol,
                })
                gamma = g.get("gamma", 0)
                gex = gamma * effective_size * 100 * S * S * 0.01
                gex_data.append({"strike": strike, "call_gex": round(gex, 0), "put_gex": 0, "net_gex": round(gex, 0)})

    for _, row in puts.iterrows():
        strike = row["strike"]
        iv = _safe_float(row.get("impliedVolatility", 0)) * 100
        oi = _safe_int(row.get("openInterest", 0))
        vol = _safe_int(row.get("volume", 0))
        effective_size = oi if oi > 0 else vol

        if iv > 0.01:
            g = _compute_greeks_mibian(S, strike, T_days, r, iv)
            if g:
                greeks_data.append({
                    "type": "PUT", "strike": strike,
                    "delta": round(g.get("put_delta", 0), 4),
                    "gamma": round(g.get("gamma", 0), 6),
                    "theta": round(g.get("theta", 0), 4),
                    "vega": round(g.get("vega", 0), 4),
                    "iv": round(iv, 2), "oi": oi, "volume": vol,
                })
                gamma = g.get("gamma", 0)
                gex = -gamma * effective_size * 100 * S * S * 0.01
                found = False
                for gd in gex_data:
                    if gd["strike"] == strike:
                        gd["put_gex"] = round(gex, 0)
                        gd["net_gex"] = round(gd["call_gex"] + gex, 0)
                        found = True
                        break
                if not found:
                    gex_data.append({"strike": strike, "call_gex": 0, "put_gex": round(gex, 0), "net_gex": round(gex, 0)})

    gex_wall = None
    max_gex = 0
    negative_gex_zones = []
    for gd in gex_data:
        if gd["net_gex"] > max_gex:
            max_gex = gd["net_gex"]
            gex_wall = gd["strike"]
        if gd["net_gex"] < 0:
            negative_gex_zones.append(gd["strike"])

    recommended_calls = [g for g in greeks_data if g["type"] == "CALL" and 0.35 <= g["delta"] <= 0.50]
    recommended_puts = [g for g in greeks_data if g["type"] == "PUT" and -0.50 <= g["delta"] <= -0.35]

    return {
        "chain_greeks": greeks_data[:30],
        "gex_data": sorted(gex_data, key=lambda x: x["strike"]),
        "gex_wall": gex_wall,
        "gex_wall_value": max_gex,
        "negative_gex_zones": negative_gex_zones[:5],
        "recommended_call_strikes": recommended_calls[:3],
        "recommended_put_strikes": recommended_puts[:3],
        "gex_signal": "Positive GEX — price likely pinned/range-bound" if max_gex > 0 and len(negative_gex_zones) < 3 else "Negative GEX — expect volatility expansion",
    }


def _compute_vol_surface(calls, puts, S, T_days, r):
    """IV smile/skew data for charting."""
    smile_data = []
    for _, row in calls.iterrows():
        strike = row["strike"]
        iv = _safe_float(row.get("impliedVolatility", 0)) * 100
        if iv > 0.01 and 0.8 * S <= strike <= 1.2 * S:
            moneyness = round((strike / S - 1) * 100, 1)
            smile_data.append({"strike": strike, "iv": round(iv, 2), "moneyness": moneyness, "type": "call"})
    for _, row in puts.iterrows():
        strike = row["strike"]
        iv = _safe_float(row.get("impliedVolatility", 0)) * 100
        if iv > 0.01 and 0.8 * S <= strike <= 1.2 * S:
            moneyness = round((strike / S - 1) * 100, 1)
            smile_data.append({"strike": strike, "iv": round(iv, 2), "moneyness": moneyness, "type": "put"})
    smile_data.sort(key=lambda x: x["strike"])

    left_ivs = [d["iv"] for d in smile_data if d["moneyness"] < -3]
    right_ivs = [d["iv"] for d in smile_data if d["moneyness"] > 3]
    avg_left = np.mean(left_ivs) if left_ivs else 0
    avg_right = np.mean(right_ivs) if right_ivs else 0

    if avg_left > avg_right + 2:
        skew_type = "Normal (put skew) — typical risk-off positioning"
    elif avg_right > avg_left + 2:
        skew_type = "Reverse (call skew) — bullish squeeze risk"
    else:
        skew_type = "Flat — no strong directional skew"

    return {"smile_data": smile_data, "skew_type": skew_type}


def _get_trade_chain(ticker, target_exp, S, r):
    """Get the chain for trade recommendation expiry."""
    try:
        chain = ticker.option_chain(target_exp["date"])
        calls = chain.calls
        puts = chain.puts
        trade_calls = []
        trade_puts = []
        t_days = max(target_exp["dte"], 1)

        for _, row in calls.iterrows():
            strike = row["strike"]
            iv = _safe_float(row.get("impliedVolatility", 0)) * 100
            if iv > 0.01 and 0.85 * S <= strike <= 1.15 * S:
                g = _compute_greeks_mibian(S, strike, t_days, r, iv)
                price = _get_price(row)
                trade_calls.append({
                    "strike": strike, "bid": _safe_float(row.get("bid", 0)),
                    "ask": _safe_float(row.get("ask", 0)), "last": _safe_float(row.get("lastPrice", 0)),
                    "best_price": price, "iv": round(iv, 2),
                    "delta": round(g.get("call_delta", 0), 4) if g else 0,
                    "gamma": round(g.get("gamma", 0), 6) if g else 0,
                    "theta": round(g.get("theta", 0), 4) if g else 0,
                    "vega": round(g.get("vega", 0), 4) if g else 0,
                    "oi": _safe_int(row.get("openInterest", 0)),
                    "volume": _safe_int(row.get("volume", 0)),
                })

        for _, row in puts.iterrows():
            strike = row["strike"]
            iv = _safe_float(row.get("impliedVolatility", 0)) * 100
            if iv > 0.01 and 0.85 * S <= strike <= 1.15 * S:
                g = _compute_greeks_mibian(S, strike, t_days, r, iv)
                price = _get_price(row)
                trade_puts.append({
                    "strike": strike, "bid": _safe_float(row.get("bid", 0)),
                    "ask": _safe_float(row.get("ask", 0)), "last": _safe_float(row.get("lastPrice", 0)),
                    "best_price": price, "iv": round(iv, 2),
                    "delta": round(g.get("put_delta", 0), 4) if g else 0,
                    "gamma": round(g.get("gamma", 0), 6) if g else 0,
                    "theta": round(g.get("theta", 0), 4) if g else 0,
                    "vega": round(g.get("vega", 0), 4) if g else 0,
                    "oi": _safe_int(row.get("openInterest", 0)),
                    "volume": _safe_int(row.get("volume", 0)),
                })

        return {"expiry": target_exp["date"], "dte": target_exp["dte"], "calls": trade_calls, "puts": trade_puts}
    except:
        return {"expiry": target_exp["date"], "dte": target_exp["dte"], "calls": [], "puts": []}
