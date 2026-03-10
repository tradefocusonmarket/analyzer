"""
Layer 3 — News Catalyst Engine
Yahoo Finance RSS headlines + FinBERT sentiment analysis.
"""
import feedparser
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings("ignore")

# Lazy-load FinBERT to avoid slow startup
_sentiment_pipeline = None


def _get_sentiment_pipeline():
    """Lazy-load FinBERT pipeline."""
    global _sentiment_pipeline
    if _sentiment_pipeline is None:
        try:
            from transformers import pipeline
            _sentiment_pipeline = pipeline(
                "sentiment-analysis",
                model="ProsusAI/finbert",
                tokenizer="ProsusAI/finbert",
                top_k=None,
            )
        except Exception as e:
            print(f"Warning: FinBERT load failed: {e}")
            _sentiment_pipeline = "failed"
    return _sentiment_pipeline


def _analyze_sentiment(text: str) -> dict:
    """Run FinBERT sentiment on a headline."""
    pipe = _get_sentiment_pipeline()
    if pipe == "failed" or pipe is None:
        return {"label": "neutral", "score": 0.5}

    try:
        results = pipe(text[:512])
        if isinstance(results, list) and len(results) > 0:
            if isinstance(results[0], list):
                results = results[0]
            best = max(results, key=lambda x: x["score"])
            return {"label": best["label"].lower(), "score": round(best["score"], 3)}
    except:
        pass
    return {"label": "neutral", "score": 0.5}


def analyze_news(ticker_symbol: str) -> dict:
    """Fetch news and run sentiment analysis."""
    headlines = []

    # Yahoo Finance RSS
    try:
        rss_url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker_symbol}&region=US&lang=en-US"
        feed = feedparser.parse(rss_url)
        for entry in feed.entries[:8]:
            headlines.append({
                "title": entry.get("title", ""),
                "source": "Yahoo Finance",
                "published": entry.get("published", ""),
                "link": entry.get("link", ""),
            })
    except:
        pass

    # If no RSS results, try yfinance news
    if not headlines:
        try:
            ticker = yf.Ticker(ticker_symbol)
            news = ticker.news
            if news:
                for item in news[:8]:
                    title = item.get("title", "")
                    if not title and "content" in item:
                        title = item["content"].get("title", "")
                    publisher = item.get("publisher", "")
                    if not publisher and "content" in item:
                        publisher = item["content"].get("provider", {}).get("displayName", "Unknown")
                    link = item.get("link", "")
                    if not link and "content" in item:
                        link = item["content"].get("canonicalUrl", {}).get("url", "")
                    if title:
                        headlines.append({
                            "title": title,
                            "source": publisher,
                            "published": "",
                            "link": link,
                        })
        except:
            pass

    # Run FinBERT sentiment on each headline
    analyzed = []
    for h in headlines[:10]:
        sentiment = _analyze_sentiment(h["title"])
        analyzed.append({
            "title": h["title"],
            "source": h["source"],
            "link": h["link"],
            "sentiment": sentiment["label"],
            "confidence": sentiment["score"],
        })

    # Aggregate sentiment
    pos_count = sum(1 for a in analyzed if a["sentiment"] == "positive")
    neg_count = sum(1 for a in analyzed if a["sentiment"] == "negative")
    neu_count = sum(1 for a in analyzed if a["sentiment"] == "neutral")
    total = len(analyzed) or 1

    avg_score = 50  # neutral baseline
    for a in analyzed:
        if a["sentiment"] == "positive":
            avg_score += a["confidence"] * 50 / total
        elif a["sentiment"] == "negative":
            avg_score -= a["confidence"] * 50 / total

    if pos_count > neg_count + 1:
        overall = "Bullish"
    elif neg_count > pos_count + 1:
        overall = "Bearish"
    else:
        overall = "Neutral"

    # Earnings date check
    earnings_date = None
    earnings_warning = False
    days_to_earnings = None
    try:
        ticker = yf.Ticker(ticker_symbol)
        cal = ticker.calendar
        if cal is not None and not (isinstance(cal, dict) and len(cal) == 0):
            if isinstance(cal, pd.DataFrame):
                if "Earnings Date" in cal.columns:
                    ed = cal["Earnings Date"].iloc[0]
                    if hasattr(ed, "date"):
                        earnings_date = str(ed.date())
                elif "Earnings Date" in cal.index:
                    ed = cal.loc["Earnings Date"].iloc[0]
                    if hasattr(ed, "date"):
                        earnings_date = str(ed.date())
            elif isinstance(cal, dict):
                ed_list = cal.get("Earnings Date", [])
                if ed_list and len(ed_list) > 0:
                    ed = ed_list[0]
                    if hasattr(ed, "date"):
                        earnings_date = str(ed.date())
                    elif isinstance(ed, str):
                        earnings_date = ed

            if earnings_date:
                try:
                    ed_dt = datetime.strptime(earnings_date, "%Y-%m-%d")
                    days_to_earnings = (ed_dt - datetime.now()).days
                    if 0 <= days_to_earnings <= 14:
                        earnings_warning = True
                except:
                    pass
    except:
        pass

    # Import pandas here for the calendar check


    return {
        "headlines": analyzed,
        "summary": {
            "positive": pos_count,
            "negative": neg_count,
            "neutral": neu_count,
            "total": total,
            "overall": overall,
            "sentiment_score": round(avg_score, 1),
        },
        "earnings": {
            "date": earnings_date,
            "days_away": days_to_earnings,
            "warning": earnings_warning,
            "message": f"⚠️ Earnings in {days_to_earnings} days — IV crush risk!" if earnings_warning else None,
        },
    }
