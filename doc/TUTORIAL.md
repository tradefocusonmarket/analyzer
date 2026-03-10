# Options Trading Analyzer — Tutorial

## How to Read & Use Every Number on the Dashboard

This tutorial explains each metric on the dashboard in plain English, what it means for your trading decision, and how all the signals come together to form a recommendation.

---

## 📊 Left Panel: Technical Analysis

### Trend Analysis
> **What it shows**: Is the stock going up, down, or sideways?

| Value | Meaning | Action |
|-------|---------|--------|
| **Strong Uptrend** | Price rising consistently across all timeframes | Favor CALL options |
| **Mild Uptrend** | Generally rising, but some mixed signals | Lean CALL, but be cautious |
| **Sideways** | No clear direction | Avoid directional plays |
| **Mild Downtrend** | Generally falling, but not crashing | Lean PUT |
| **Strong Downtrend** | Price dropping consistently | Favor PUT options |

- **Daily/Weekly/Monthly** = Trend on each timeframe. Best trades happen when all three agree.

### Moving Averages (EMAs)
> **What it shows**: The average price over 20, 50, and 200 days. These act as dynamic support/resistance.

| Signal | Meaning |
|--------|---------|
| **Price ABOVE 20 EMA** | Short-term bullish momentum |
| **Price BELOW 20 EMA** | Short-term bearish momentum |
| **20 EMA crosses above 50 EMA** | "Golden crossover" — bullish signal |
| **20 EMA crosses below 50 EMA** | "Death crossover" — bearish signal |
| **Price above 200 EMA** | Long-term uptrend intact |

**Decision rule**: If price is above all EMAs → strongly bullish. Below all → strongly bearish.

### RSI (Relative Strength Index)
> **What it shows**: A 0–100 momentum score. Think of it as "how overbought or oversold the stock is."

| RSI Range | Meaning | Action |
|-----------|---------|--------|
| **Above 70** | Overbought — stock went up too fast | Be cautious buying calls. Possible pullback. |
| **50–70** | Bullish momentum | Supports CALL trades |
| **30–50** | Bearish momentum | Supports PUT trades |
| **Below 30** | Oversold — stock dropped too much | Possible bounce. Contrarian CALL opportunity. |

### MACD (Moving Average Convergence Divergence)
> **What it shows**: Momentum direction and strength.

| Signal | Meaning |
|--------|---------|
| **MACD > Signal line** | Bullish momentum |
| **MACD < Signal line** | Bearish momentum |
| **Histogram positive & growing** | Momentum accelerating upward |
| **Histogram negative & shrinking** | Bearish momentum weakening (possible reversal) |
| **Bullish crossover** | MACD just crossed above signal — buy signal |
| **Bearish crossover** | MACD just crossed below signal — sell signal |

### Bollinger Bands
> **What it shows**: A volatility envelope around the price.

| Metric | Meaning |
|--------|---------|
| **%B > 0.8** | Price near upper band — overbought, possible reversal down |
| **%B < 0.2** | Price near lower band — oversold, possible bounce |
| **Bandwidth squeezing** | Low volatility — expect a big move soon (breakout) |

### Support & Resistance
> **What it shows**: Price levels where the stock tends to bounce (support) or get rejected (resistance).

- **S1, S2** = Support levels. If price drops here, it may bounce.
- **R1, R2** = Resistance levels. If price rises here, it may reverse.
- **Pivot** = The balance point between bulls and bears.

**Decision**: Buy calls near support, buy puts near resistance.

### Fibonacci Retracement
> **What it shows**: Key retracement levels after a swing move.

- **0.382** = Shallow pullback (strong trend)
- **0.500** = Moderate pullback
- **0.618** = "Golden ratio" — the most important level. Price often reverses here.

---

## 🔗 Center Panel: Options Chain Analysis

### Implied Volatility (IV)
> **What it shows**: How expensive options are RIGHT NOW compared to history.

| Metric | What It Means | Decision |
|--------|---------------|----------|
| **Current IV** | Today's implied volatility percentage | Higher = more expensive options |
| **IV Rank (IVR)** | Where current IV sits vs. 52-week range (0–100%) | **< 30 = CHEAP** → buy options. **> 70 = EXPENSIVE** → sell/use spreads |
| **IV Percentile (IVP)** | % of days in the past year with lower IV | Similar to IVR, confirms if IV is high or low |

🔑 **KEY INSIGHT**: IVR is the most important options metric. Low IVR = you're getting a discount on options. High IVR = you're overpaying.

### IV Skew
> **What it shows**: Are traders paying more for protection (puts) or speculation (calls)?

| Skew | Meaning |
|------|---------|
| **Positive (>2)** | "Fear" — puts are expensive. Traders are hedging for a drop. |
| **Negative (<-2)** | "Greed" — calls are expensive. Traders are betting on rally. |
| **Near 0** | Balanced/Neutral |

### Term Structure
> **What it shows**: How IV compares between near-term and far-term expirations.

| Structure | Meaning |
|-----------|---------|
| **Contango** | Far-out options have higher IV. Normal market. |
| **Backwardation** | Near-term IV is higher than far-out. Unusual — suggests a near-term event (earnings, news). |

### Open Interest (OI)
> **What it shows**: The total number of outstanding option contracts at each strike. Think of these as "walls" where market makers and institutions have big positions.

| Metric | Meaning | Decision |
|--------|---------|----------|
| **Call OI Walls** | Heavy call positions at these strikes. Acts as **resistance** — stock may struggle to break above. | Don't buy calls with strikes above the biggest call wall |
| **Put OI Walls** | Heavy put positions at these strikes. Acts as **support** — stock may bounce here. | Don't buy puts with strikes below the biggest put wall |
| **Max Pain** | The price where the most options expire worthless. Stock tends to drift here near expiration. | Useful for selecting strikes and setting targets |
| **Call/Put OI Ratio** | Ratio > 1.2 = more call activity (bullish). < 0.8 = more put activity (bearish). | Confirms direction |

### Volume & Flow
> **What it shows**: Today's trading activity and which direction the money is flowing.

| Metric | Meaning |
|--------|---------|
| **Call Volume** | Total call contracts traded today |
| **Put Volume** | Total put contracts traded today |
| **Put/Call Vol Ratio** | < 0.7 = bullish flow. > 1.3 = bearish flow |
| **Delta-Adj Flow** | Net flow weighted by delta. Positive = bullish money flow. Negative = bearish. |

🔑 **KEY INSIGHT**: Delta-adjusted flow > +200 means big institutional money is betting bullish. < -200 means bearish.

### Unusual Options Activity (UOA)
> **What it shows**: Strikes where volume is way higher than open interest (3x+). This often signals that someone with big money (institutions, hedge funds) is opening new large positions.

- **High ratio on CALLS** = Someone is making a big bullish bet
- **High ratio on PUTS** = Someone is making a big bearish bet

### GEX (Gamma Exposure)
> **What it shows**: How market makers are positioned and whether they'll amplify or dampen price moves.

| Signal | Meaning |
|--------|---------|
| **Positive GEX** | Market makers hedge by selling into rallies and buying dips → price gets **pinned/range-bound** |
| **Negative GEX** | Market makers hedge by buying into rallies and selling into dips → **volatility expands**, bigger moves |
| **GEX Wall** | Strike with highest positive GEX — price tends to gravitate here |

---

## 🎯 Right Panel: Trade Recommendation

### Composite Score (0–100)
> **How the score is calculated**:

| Component | Weight | What It Measures |
|-----------|--------|-----------------|
| Options Chain | **45%** | IV rank, OI positioning, flow, GEX |
| Technical Analysis | **30%** | Trend, momentum, pattern signals |
| News & Sentiment | **15%** | Headlines, FinBERT AI sentiment |
| Volume | **10%** | Volume confirmation of trend |

| Score Range | Tier | Action |
|-------------|------|--------|
| **80–100** | Strong Buy/Sell | High confidence trade |
| **60–79** | Buy/Sell | Moderate confidence, smaller position |
| **40–59** | Neutral | No clear edge — wait |
| **0–39** | Avoid | Signals conflicting — don't trade |

### Trade Details

| Field | What It Means | What You Want |
|-------|--------------|---------------|
| **Direction** | CALL = betting stock goes up. PUT = betting stock goes down. | Aligned with score direction |
| **Strike** | The price level you're betting the stock will reach/pass | Near current price (ATM) for higher probability, further OTM for cheaper |
| **Expiry** | When the option expires. Longer = more time but more expensive. | 21–45 DTE for swing trades |
| **Premium** | Price per share (multiply by 100 for total cost) | Under $2.50 for $500 account |
| **Delta** | Probability proxy. 0.40 delta ≈ 40% chance of being in-the-money | 0.35–0.50 is the sweet spot |
| **Theta** | How much you lose per day from time decay | Lower is better. Avoid high theta. |
| **R:R (Risk/Reward)** | Potential reward ÷ potential risk | Minimum 1:2 (risk $1 to make $2) |

### Stop Loss & Profit Target
- **Stop Loss**: Exit if premium drops 40% from entry. This caps your loss.
- **Profit Target**: Sell when premium doubles (100% gain) or at 80% gain for safety.
- **Underlying Stop**: Also exit if stock price breaks through a key support/resistance level.

---

## 💰 $500 Account Guardrails

These rules protect a small account from blowing up:

| Rule | Value | Why |
|------|-------|-----|
| Max Risk Per Trade | $50 (10% of account) | Never risk more than 10% on one trade |
| Max Contracts | 2 | Limit exposure |
| Max Premium | $2.50/contract | Keeps total cost under $50 per contract |
| Min DTE | 14 days | Avoid rapid theta decay; enables swing trades |
| Min R:R | 1:2 | Only take trades where reward > risk |

---

## 🧠 Decision-Making Checklist

Before taking any trade, check ALL of these:

### ✅ Green Lights (need at least 4 of 6)
1. ☐ Composite score ≥ 60
2. ☐ IV Rank < 50 (options aren't overpriced)
3. ☐ Delta-adjusted flow agrees with direction
4. ☐ Trend aligns with direction (at least 2 of 3 timeframes)
5. ☐ No earnings within 14 days
6. ☐ Premium fits within $50 max risk

### 🚫 Red Flags (any one = don't trade)
- ❌ Score below 40
- ❌ IV Rank > 80 (options way too expensive)
- ❌ Earnings within 7 days (IV crush risk)
- ❌ RSI > 80 for calls or RSI < 20 for puts (extreme overbought/oversold)
- ❌ No unusual activity or flow confirmation
- ❌ Stock price is pinned at a GEX wall (won't move)

---

## 📋 Example: Reading an AAPL Analysis

```
Score: 83 (Strong Buy) → CALL direction
IVR: 0% → Options are cheap ✅
Delta Flow: +1786 → Heavy bullish institutional flow ✅
Trend: Mild Downtrend → ⚠️ Mixed (monthly bullish but daily bearish)
OI Walls: $265 call wall (resistance), $260 put wall (support)
Max Pain: $257.50
Best Contract: CALL $265, April 17 (37 DTE), $7.15

Decision: Strong signal, but AAPL is too expensive for $500 account
($7.15 × 100 = $715 per contract, exceeds $50 max risk).
Action: Try cheaper tickers like SOFI ($5 stock), PLTR ($18), or F ($10)
where options cost $0.20–$1.50 per share.
```
