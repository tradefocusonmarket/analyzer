"""
Composite Scoring System & Trade Recommendation Logic
Weights: Options Chain 45%, Technical 30%, News 15%, Volume 10%
Always shows recommended strike/expiry even when guardrails block.
Generates layman-friendly analysis summary.
Swing trade optimized (30-60 DTE, no day trades).
"""
import math


def compute_composite_score(options_data: dict, technical_data: dict, news_data: dict) -> dict:
    """Compute composite 0–100 score from all three engines."""
    if "error" in options_data or "error" in technical_data:
        return {"score": 0, "tier": "Error", "breakdown": {}, "direction": None}

    options_score = _score_options(options_data)
    tech_score, tech_direction = _score_technicals(technical_data)
    news_score = _score_news(news_data)
    vol_score = _score_volume(technical_data)

    composite = (
        options_score["total"] * 0.45 +
        tech_score * 0.30 +
        news_score * 0.15 +
        vol_score * 0.10
    )

    # Determine direction
    options_direction = options_score.get("direction", "neutral")
    if options_direction == "bullish" and tech_direction == "bullish":
        direction = "CALL"
    elif options_direction == "bearish" and tech_direction == "bearish":
        direction = "PUT"
    elif options_direction == "bullish":
        direction = "CALL"
    elif options_direction == "bearish":
        direction = "PUT"
    elif tech_direction == "bullish":
        direction = "CALL"
    elif tech_direction == "bearish":
        direction = "PUT"
    else:
        direction = None

    if composite >= 80:
        tier = "Strong Buy" if direction == "CALL" else ("Strong Sell" if direction == "PUT" else "Strong Signal")
    elif composite >= 60:
        tier = "Buy" if direction == "CALL" else ("Sell" if direction == "PUT" else "Moderate Signal")
    elif composite >= 40:
        tier = "Neutral"
    else:
        tier = "Avoid"

    return {
        "score": round(composite, 1),
        "tier": tier,
        "direction": direction,
        "breakdown": {
            "options_chain": {
                "score": round(options_score["total"], 1),
                "weight": "45%",
                "weighted": round(options_score["total"] * 0.45, 1),
                "details": options_score["details"],
            },
            "technical": {
                "score": round(tech_score, 1),
                "weight": "30%",
                "weighted": round(tech_score * 0.30, 1),
            },
            "news": {
                "score": round(news_score, 1),
                "weight": "15%",
                "weighted": round(news_score * 0.15, 1),
            },
            "volume": {
                "score": round(vol_score, 1),
                "weight": "10%",
                "weighted": round(vol_score * 0.10, 1),
            },
        },
    }


def _score_options(data: dict) -> dict:
    score = 50
    details = []
    direction = "neutral"

    iv = data.get("iv_analysis", {})
    oi = data.get("oi_analysis", {})
    flow = data.get("flow_analysis", {})
    greeks = data.get("greeks_analysis", {})

    ivr = iv.get("iv_rank", 50)
    if ivr < 30:
        score += 15
        details.append(f"IV Rank {ivr:.0f} — cheap, favorable for buying options")
    elif ivr > 70:
        score -= 10
        details.append(f"IV Rank {ivr:.0f} — expensive, consider spreads")
    else:
        details.append(f"IV Rank {ivr:.0f} — neutral")

    skew = iv.get("iv_skew", 0)
    if skew > 3:
        score += 5
        details.append(f"IV Skew {skew:.1f} — elevated put premium (fear)")
    elif skew < -3:
        score += 5
        details.append(f"IV Skew {skew:.1f} — call premium elevated")

    oi_ratio = oi.get("call_put_oi_ratio", 1)
    if oi_ratio > 1.3:
        score += 10
        direction = "bullish"
        details.append(f"Call/Put OI Ratio {oi_ratio} — bullish positioning")
    elif oi_ratio < 0.7:
        score += 10
        direction = "bearish"
        details.append(f"Call/Put OI Ratio {oi_ratio} — bearish positioning")

    delta_flow = flow.get("delta_adjusted_flow", 0)
    if delta_flow > 200:
        score += 15
        direction = "bullish"
        details.append(f"Delta-adj flow +{delta_flow:.0f} — strong bullish flow")
    elif delta_flow < -200:
        score += 15
        direction = "bearish"
        details.append(f"Delta-adj flow {delta_flow:.0f} — strong bearish flow")
    elif abs(delta_flow) > 50:
        score += 5
        details.append(f"Delta-adj flow {delta_flow:.0f} — moderate flow")

    uoa = flow.get("unusual_activity", [])
    if len(uoa) > 2:
        score += 10
        details.append(f"{len(uoa)} unusual activity signals detected")

    gex_signal = greeks.get("gex_signal", "")
    if "Negative" in gex_signal:
        score += 5
        details.append("Negative GEX — volatility expansion expected")
    elif "Positive" in gex_signal:
        details.append("Positive GEX — range-bound, pinning likely")

    return {"total": max(0, min(100, score)), "direction": direction, "details": details}


def _score_technicals(data: dict) -> tuple:
    score = 50
    direction = "neutral"
    trend = data.get("trend", {})
    ma = data.get("moving_averages", {})
    mom = data.get("momentum", {})
    bb = data.get("bollinger", {})

    if trend.get("strength") == "Strong Uptrend":
        score += 15; direction = "bullish"
    elif trend.get("strength") == "Strong Downtrend":
        score += 15; direction = "bearish"
    elif trend.get("daily") == "Bullish":
        score += 5; direction = "bullish"
    elif trend.get("daily") == "Bearish":
        score += 5; direction = "bearish"

    if ma.get("overall") == "Bullish":
        score += 10
        if direction == "neutral": direction = "bullish"
    elif ma.get("overall") == "Bearish":
        score += 10
        if direction == "neutral": direction = "bearish"

    if mom.get("overall") == "Bullish":
        score += 10
    elif mom.get("overall") == "Bearish":
        score += 10

    rsi = mom.get("rsi", 50)
    if rsi > 70 or rsi < 30:
        score += 5

    if mom.get("macd_crossover"):
        score += 10

    if bb.get("squeeze"):
        score += 5

    return max(0, min(100, score)), direction


def _score_news(data: dict) -> float:
    if not data:
        return 50
    summary = data.get("summary", {})
    sentiment_score = summary.get("sentiment_score", 50)
    earnings = data.get("earnings", {})
    if earnings.get("warning"):
        sentiment_score -= 15
    return max(0, min(100, sentiment_score))


def _score_volume(data: dict) -> float:
    vol = data.get("volume", {})
    if not vol:
        return 50
    score = 50
    if vol.get("overall") == "Bullish":
        score += 20
    elif vol.get("overall") == "Bearish":
        score += 20
    vol_ratio = vol.get("volume_ratio", 1)
    if vol_ratio > 1.5:
        score += 15
    elif vol_ratio > 1.0:
        score += 5
    elif vol_ratio < 0.5:
        score -= 10
    return max(0, min(100, score))


def generate_trade_recommendation(
    score_data: dict,
    options_data: dict,
    technical_data: dict,
    news_data: dict,
    account_size: float = 500.0,
) -> dict:
    """Generate trade recommendation — ALWAYS shows best strike/expiry even when guardrails block."""
    direction = score_data.get("direction")
    score = score_data.get("score", 0)

    # Get trade chain data
    trade_chain = options_data.get("trade_chain", {})
    target_expiry = trade_chain.get("expiry")
    target_dte = trade_chain.get("dte", 0)
    current_price = options_data.get("current_price", 0)

    # ─── ALWAYS find the best contract (even if we won't recommend trading it) ───
    if direction == "PUT":
        candidates = trade_chain.get("puts", [])
        alt_candidates = trade_chain.get("calls", [])
    else:
        candidates = trade_chain.get("calls", [])
        alt_candidates = trade_chain.get("puts", [])
        if not direction:
            direction = "CALL"  # default

    if not candidates:
        candidates = alt_candidates

    if not candidates:
        return {
            "trade": False,
            "reason": "No contracts found in target expiry range. Try a more liquid ticker.",
            "tier": score_data.get("tier"),
            "score": score,
            "direction": direction,
            "best_contract": None,
        }

    # Sort by delta proximity to 0.40-0.50
    for c in candidates:
        c["_delta_dist"] = abs(abs(c.get("delta", 0)) - 0.45)

    # Filter by delta range 0.25-0.55 (wider for more options on small accounts)
    delta_filtered = [c for c in candidates if 0.25 <= abs(c.get("delta", 0)) <= 0.55]
    if not delta_filtered:
        delta_filtered = sorted(candidates, key=lambda x: x["_delta_dist"])[:5]

    # Prefer contracts with actual OI, but don't require it
    oi_sorted = sorted(delta_filtered, key=lambda x: (-x.get("oi", 0), -x.get("volume", 0), x["_delta_dist"]))

    # Find best: prioritize (1) affordable, (2) OI, (3) delta proximity
    best = None
    max_risk = account_size * 0.10  # $50

    # First pass: find contract within guardrails
    for c in oi_sorted:
        premium = c.get("best_price", 0) or c.get("ask", 0) or c.get("last", 0)
        if premium <= 0:
            continue
        cost = premium * 100
        if cost <= max_risk and premium <= 2.50:
            best = c
            break

    # Second pass: find cheapest contract if nothing within guardrails
    affordable_best = None
    if not best:
        priced = [c for c in oi_sorted if (c.get("best_price", 0) or c.get("ask", 0) or c.get("last", 0)) > 0]
        if priced:
            priced.sort(key=lambda x: x.get("best_price", 0) or x.get("ask", 0) or x.get("last", 0))
            affordable_best = priced[0]  # cheapest available
            # Also pick the best delta contract regardless of price
            best_delta = min(oi_sorted, key=lambda x: x["_delta_dist"])
            if best_delta.get("best_price", 0) or best_delta.get("ask", 0) or best_delta.get("last", 0):
                best = best_delta

    if not best and not affordable_best:
        return {
            "trade": False,
            "reason": "No contracts with valid pricing found.",
            "tier": score_data.get("tier"),
            "score": score,
            "direction": direction,
            "best_contract": None,
        }

    # Use the best contract for analysis
    contract = best or affordable_best
    premium = contract.get("best_price", 0) or contract.get("ask", 0) or contract.get("last", 0)
    strike = contract["strike"]
    delta = contract.get("delta", 0)
    theta = contract.get("theta", 0)
    iv = contract.get("iv", 0)
    oi = contract.get("oi", 0)
    bid_price = contract.get("bid", 0)
    ask_price = contract.get("ask", 0)
    last_price = contract.get("last", 0)

    # ─── GUARDRAILS CHECK ───
    warnings_list = []
    violations = []

    cost_per_contract = premium * 100
    max_contracts = max(1, int(math.floor(max_risk / cost_per_contract))) if cost_per_contract > 0 else 0
    max_contracts = min(max_contracts, 2)

    if premium > 2.50:
        violations.append(f"Premium ${premium:.2f} exceeds $2.50/contract limit — look for cheaper OTM strikes or cheaper tickers")
    if target_dte < 14:
        violations.append(f"DTE {target_dte} is below 14-day minimum for swing trades")
    if cost_per_contract > max_risk:
        violations.append(f"Contract cost ${cost_per_contract:.0f} exceeds max risk ${max_risk:.0f} — need premium ≤ ${max_risk/100:.2f}")

    # IV warning
    iv_rank = options_data.get("iv_analysis", {}).get("iv_rank", 50)
    if iv_rank > 70:
        warnings_list.append(f"⚠️ IV Rank {iv_rank:.0f} — options are expensive. Consider a vertical spread instead.")

    # Earnings warning
    earnings = news_data.get("earnings", {})
    if earnings.get("warning"):
        warnings_list.append(earnings.get("message", "⚠️ Earnings within 14 days — IV crush risk"))

    # Stop loss and profit target
    stop_loss_premium = round(premium * 0.60, 2)
    profit_target_80 = round(premium * 1.80, 2)
    profit_target_100 = round(premium * 2.00, 2)

    sr = technical_data.get("support_resistance", {})
    if direction == "CALL":
        sr_stop = sr.get("nearest_support", current_price * 0.97)
    else:
        sr_stop = sr.get("nearest_resistance", current_price * 1.03)

    oi_data = options_data.get("oi_analysis", {})
    max_pain = oi_data.get("max_pain", current_price)

    risk = premium - stop_loss_premium
    reward = profit_target_80 - premium
    rr_ratio = round(reward / risk, 2) if risk > 0 else 0

    # Determine if trade is viable
    trade_viable = len(violations) == 0 and score >= 60

    # ─── AFFORDABLE ALTERNATIVE ───
    # If the best contract is too expensive, show the cheapest alternative
    cheaper_alternative = None
    if cost_per_contract > max_risk and affordable_best and affordable_best != contract:
        alt_p = affordable_best.get("best_price", 0) or affordable_best.get("ask", 0) or affordable_best.get("last", 0)
        if alt_p > 0 and alt_p * 100 <= max_risk:
            cheaper_alternative = {
                "strike": affordable_best["strike"],
                "premium": round(alt_p, 2),
                "delta": round(affordable_best.get("delta", 0), 4),
                "total_cost": round(alt_p * 100, 2),
                "note": f"Cheaper OTM option — lower delta ({abs(affordable_best.get('delta', 0)):.2f}) means lower probability but fits $500 account",
            }

    return {
        "trade": trade_viable,
        "direction": direction,
        "strike": strike,
        "expiry": target_expiry,
        "dte": target_dte,
        "entry_premium": round(premium, 2),
        "bid": round(bid_price, 2),
        "ask": round(ask_price, 2),
        "last": round(last_price, 2),
        "delta": round(delta, 4),
        "theta": round(theta, 4),
        "iv": round(iv, 2),
        "oi": oi,
        "volume": contract.get("volume", 0),
        "stop_loss": {
            "premium": stop_loss_premium,
            "underlying_level": round(sr_stop, 2),
            "description": f"Exit if premium drops to ${stop_loss_premium:.2f} (40% loss) OR underlying breaks ${sr_stop:.2f}",
        },
        "profit_target": {
            "premium_80pct": profit_target_80,
            "premium_100pct": profit_target_100,
            "max_pain": max_pain,
            "description": f"Take profit at ${profit_target_80:.2f}–${profit_target_100:.2f} (80–100% gain) or at max pain ${max_pain}",
        },
        "risk_reward": rr_ratio,
        "max_contracts": max_contracts,
        "total_cost": round(cost_per_contract * max(max_contracts, 1), 2),
        "max_risk_amount": round(max_risk, 2),
        "theta_cost_per_day": round(abs(theta) * max(max_contracts, 1), 2),
        "warnings": warnings_list,
        "violations": violations,
        "tier": score_data.get("tier"),
        "score": score,
        "cheaper_alternative": cheaper_alternative,
        "swing_note": f"Swing trade setup: hold 3–10 days toward target. {target_dte} DTE gives you time without excessive theta decay.",
    }


def generate_layman_analysis(
    score_data: dict,
    options_data: dict,
    technical_data: dict,
    news_data: dict,
    recommendation: dict,
) -> dict:
    """Generate a plain-English analysis summary for non-expert users."""
    ticker = "this stock"
    current_price = options_data.get("current_price", 0)
    score = score_data.get("score", 0)
    tier = score_data.get("tier", "Neutral")
    direction = score_data.get("direction")

    # ─── OVERALL SUMMARY ───
    if score >= 80:
        overall = f"The analysis shows a STRONG signal ({score:.0f}/100). Multiple indicators align for a high-conviction trade setup."
    elif score >= 60:
        overall = f"The analysis shows a MODERATE signal ({score:.0f}/100). There's a potential trade, but it's not a slam dunk — smaller position size recommended."
    elif score >= 40:
        overall = f"The analysis is NEUTRAL ({score:.0f}/100). Signals are mixed — no clear edge right now. Best to wait for a better setup."
    else:
        overall = f"The analysis says AVOID ({score:.0f}/100). Signals are conflicting or negative. Stay on the sidelines."

    # ─── WHAT THE STOCK IS DOING (Technicals) ───
    trend = technical_data.get("trend", {})
    ma = technical_data.get("moving_averages", {})
    mom = technical_data.get("momentum", {})

    trend_str = trend.get("strength", "Sideways")
    rsi = mom.get("rsi", 50)

    if "Uptrend" in trend_str:
        price_story = f"The stock is in an uptrend — price has been climbing and is trading above its key moving averages. "
    elif "Downtrend" in trend_str:
        price_story = f"The stock is in a downtrend — price has been falling and is below its key moving averages. "
    else:
        price_story = f"The stock is moving sideways — no clear direction yet. "

    if rsi > 70:
        price_story += "⚠️ It's currently overbought (RSI > 70), meaning it may be due for a pullback."
    elif rsi < 30:
        price_story += "The stock is oversold (RSI < 30), meaning it could be due for a bounce."
    elif rsi > 55:
        price_story += "Momentum is mildly bullish."
    elif rsi < 45:
        price_story += "Momentum is mildly bearish."
    else:
        price_story += "Momentum is neutral."

    # ─── WHAT THE OPTIONS MARKET IS SAYING ───
    iv_analysis = options_data.get("iv_analysis", {})
    oi_analysis = options_data.get("oi_analysis", {})
    flow = options_data.get("flow_analysis", {})
    ivr = iv_analysis.get("iv_rank", 50)
    delta_flow = flow.get("delta_adjusted_flow", 0)

    if ivr < 25:
        iv_story = "Options are CHEAP right now (low IV Rank) — this is a good time to buy options because you're getting them at a discount. "
    elif ivr > 70:
        iv_story = "Options are EXPENSIVE right now (high IV Rank) — buying options here means overpaying. Consider selling spreads instead, or wait for IV to drop. "
    else:
        iv_story = "Options pricing is FAIR right now (moderate IV Rank) — no extreme bargain or rip-off. "

    if delta_flow > 200:
        iv_story += "Big money (institutional traders) is BUYING calls aggressively — this is a bullish signal."
    elif delta_flow < -200:
        iv_story += "Big money (institutional traders) is BUYING puts aggressively — this is a bearish signal."
    elif delta_flow > 50:
        iv_story += "There's moderate bullish options flow from larger traders."
    elif delta_flow < -50:
        iv_story += "There's moderate bearish options flow from larger traders."
    else:
        iv_story += "Options flow is balanced — no strong institutional signal."

    # ─── MAX PAIN & OI WALLS ───
    max_pain = oi_analysis.get("max_pain", current_price)
    call_walls = oi_analysis.get("call_oi_walls", [])
    put_walls = oi_analysis.get("put_oi_walls", [])

    levels_story = f"Max Pain is at ${max_pain} — this is the price where most options expire worthless, so the stock tends to drift toward this level near expiration. "
    if call_walls:
        levels_story += f"Major call wall (resistance) at ${call_walls[0]['strike']}. "
    if put_walls:
        levels_story += f"Major put wall (support) at ${put_walls[0]['strike']}. "

    # ─── TRADE EXPLANATION ───
    rec = recommendation
    if rec.get("trade"):
        dir_word = "going up" if rec["direction"] == "CALL" else "going down"
        trade_story = (
            f"✅ TRADE RECOMMENDED: Buy a {rec['direction']} option (betting the stock is {dir_word}). "
            f"Strike ${rec['strike']}, expiring {rec['expiry']} ({rec['dte']} days out). "
            f"This costs ${rec['entry_premium']:.2f} per share (${rec['total_cost']:.0f} total for {rec['max_contracts']} contract(s)). "
            f"Swing trade: hold 3-10 days. "
            f"If it works → sell at ${rec['profit_target']['premium_80pct']:.2f} for ~80% profit. "
            f"If it doesn't → cut losses at ${rec['stop_loss']['premium']:.2f} (40% loss max)."
        )
    elif rec.get("strike"):
        dir_word = "going up" if rec.get("direction") == "CALL" else "going down"
        trade_story = (
            f"⚠️ IDEAL TRADE (blocked by account size): The best setup is a {rec.get('direction', 'CALL')} at "
            f"strike ${rec['strike']}, expiring {rec['expiry']} ({rec['dte']} days out). "
            f"However, at ${rec['entry_premium']:.2f}/share (${rec['total_cost']:.0f}/contract), "
            f"this exceeds our $50 max risk per trade on a $500 account. "
        )
        if rec.get("cheaper_alternative"):
            alt = rec["cheaper_alternative"]
            trade_story += (
                f"\n\n💡 CHEAPER ALTERNATIVE: Strike ${alt['strike']} at ${alt['premium']:.2f}/share "
                f"(${alt['total_cost']:.0f} total). Lower probability (delta {abs(alt['delta']):.2f}) but fits the budget."
            )
        else:
            trade_story += "Look at cheaper tickers (under $30 stock price) like SOFI, PLTR, F, NIO for affordable options."
    else:
        trade_story = "❌ No trade recommended right now. Wait for signals to align better."

    # ─── NEWS ───
    news_summary = news_data.get("summary", {})
    earnings = news_data.get("earnings", {})
    news_overall = news_summary.get("overall", "Neutral")

    if news_overall == "Bullish":
        news_story = "Recent news is positive — headlines are generally favorable."
    elif news_overall == "Bearish":
        news_story = "Recent news is negative — headlines are concerning."
    else:
        news_story = "Recent news is mixed/neutral — no strong catalyst from headlines."

    if earnings.get("warning"):
        news_story += f" ⚠️ EARNINGS WARNING: Earnings report in {earnings.get('days_away', '?')} days. Options prices will crash after earnings (IV crush), making this risky."

    return {
        "overall": overall,
        "price_action": price_story,
        "options_market": iv_story,
        "key_levels": levels_story,
        "trade_idea": trade_story,
        "news": news_story,
        "bottom_line": _get_bottom_line(score, direction, rec),
    }


def _get_bottom_line(score, direction, rec):
    """One-sentence final verdict."""
    if score >= 80 and rec.get("trade"):
        return f"🟢 STRONG SETUP — High-confidence {rec['direction']} trade. Enter at ${rec['entry_premium']:.2f}, target 80-100% gain, max loss 40%."
    elif score >= 80:
        return f"🟡 STRONG SIGNAL but contract too expensive for $500 account. Watch for pullback or try cheaper tickers."
    elif score >= 60 and rec.get("trade"):
        return f"🟡 DECENT SETUP — Moderate confidence {rec['direction']}. Use smaller position (1 contract max)."
    elif score >= 60:
        return f"🟡 MODERATE SIGNAL but no affordable contract found. Paper trade this setup or watch for entry."
    elif score >= 40:
        return "⚪ NEUTRAL — No edge detected. Wait for a clearer setup before risking capital."
    else:
        return "🔴 AVOID — Signals are weak or conflicting. Preserve your capital."
