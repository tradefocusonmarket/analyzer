"""
Options Trading Analyzer — FastAPI Application
Session-based auth, caching, and analysis endpoints.
"""
import os
import time
import json
import numpy as np
from datetime import datetime

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from cachetools import TTLCache


def sanitize_for_json(obj):
    """Recursively convert numpy types to native Python types for JSON serialization."""
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_for_json(v) for v in obj]
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        v = float(obj)
        if np.isnan(v) or np.isinf(v):
            return None
        return v
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, float):
        if obj != obj or obj == float('inf') or obj == float('-inf'):
            return None
        return obj
    return obj

# Engine imports
from options_engine import analyze_options_chain
from technical_engine import analyze_technicals
from news_engine import analyze_news
from scoring import compute_composite_score, generate_trade_recommendation, generate_layman_analysis

app = FastAPI(title="Options Trading Analyzer")
app.add_middleware(SessionMiddleware, secret_key="options-analyzer-secret-key-2024-js-sig-optiver")

templates = Jinja2Templates(directory="templates")

# Cache: TTL 30 minutes, max 50 tickers
analysis_cache = TTLCache(maxsize=50, ttl=1800)

# Auth credentials
VALID_USERNAME = "bkarna"
VALID_PASSWORD = "malangwa"


def is_authenticated(request: Request) -> bool:
    return request.session.get("authenticated", False)


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "authenticated": is_authenticated(request),
    })


@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    if username == VALID_USERNAME and password == VALID_PASSWORD:
        request.session["authenticated"] = True
        request.session["username"] = username
        return JSONResponse({"success": True, "message": "Login successful"})
    return JSONResponse({"success": False, "message": "Invalid credentials"}, status_code=401)


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return JSONResponse({"success": True})


@app.post("/analyze")
async def analyze_ticker(request: Request):
    if not is_authenticated(request):
        raise HTTPException(status_code=401, detail="Not authenticated")

    body = await request.json()
    ticker = body.get("ticker", "").upper().strip()
    force_refresh = body.get("force", False)

    if not ticker or len(ticker) > 10:
        raise HTTPException(status_code=400, detail="Invalid ticker symbol")

    # Check cache
    cache_key = ticker
    cached = None
    if not force_refresh and cache_key in analysis_cache:
        cached = analysis_cache[cache_key]
        cached["_cached"] = True
        cached["_cache_age_seconds"] = int(time.time() - cached.get("_timestamp", time.time()))
        return JSONResponse(cached)

    # Run all three engines
    try:
        # Options chain analysis (primary)
        options_data = analyze_options_chain(ticker)
        if "error" in options_data:
            return JSONResponse({
                "error": options_data["error"],
                "ticker": ticker,
            }, status_code=400)

        # Technical analysis
        technical_data = analyze_technicals(ticker)

        # News + sentiment
        news_data = analyze_news(ticker)

        # Composite scoring
        score_data = compute_composite_score(options_data, technical_data, news_data)

        # Trade recommendation
        trade_rec = generate_trade_recommendation(
            score_data, options_data, technical_data, news_data
        )

        # Layman analysis
        layman = generate_layman_analysis(
            score_data, options_data, technical_data, news_data, trade_rec
        )

        result = {
            "ticker": ticker,
            "timestamp": datetime.now().isoformat(),
            "_timestamp": time.time(),
            "_cached": False,
            "_cache_age_seconds": 0,
            "options": options_data,
            "technicals": technical_data,
            "news": news_data,
            "score": score_data,
            "recommendation": trade_rec,
            "layman": layman,
        }

        # Sanitize numpy types for JSON serialization
        result = sanitize_for_json(result)

        # Store in cache
        analysis_cache[cache_key] = result

        return JSONResponse(result)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse({
            "error": f"Analysis failed: {str(e)}",
            "ticker": ticker,
        }, status_code=500)


@app.get("/health")
async def health():
    return {"status": "ok", "cached_tickers": list(analysis_cache.keys())}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8005, reload=True)
