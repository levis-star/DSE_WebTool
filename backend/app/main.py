from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import timedelta, datetime
from typing import List, Optional
import statistics
import random

from app.database import engine, Base, get_db
from app.models import (
    User, Stock, StockPrice, Dividend, Announcement,
    Portfolio, PortfolioItem, Watchlist, Transaction, Alert, MarketOverview,
)
from app.schemas import (
    UserCreate, UserResponse, Token,
    StockResponse, StockCreate, StockUpdate, StockPriceResponse, StockAnalytics,
    DividendResponse, AnnouncementResponse,
    SectorResponse, SectorStock,
    WatchlistResponse, WatchlistCreate,
    AlertCreate, AlertResponse,
    MarketOverviewResponse, SearchResult,
    Suggestion, SuggestionsResponse,
    SignalFactor, StockSignal,
)
from app.security import (
    verify_password, get_password_hash, create_access_token,
    get_current_user, ACCESS_TOKEN_EXPIRE_MINUTES,
)

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="DSE Investor Intelligence API",
    version="1.0.0",
    description="Complete API for the DSE (Dar es Salaam Stock Exchange) investor platform",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== helpers ====================
def dse_tick(price: float) -> int:
    """DSE-style minimum price step (tick size) for a given price band, in TZS.
    Counters only move in whole multiples of these steps, so quoted prices never
    land on arbitrary shillings."""
    if price < 100:
        return 1
    if price < 500:
        return 5
    if price < 2000:
        return 10
    if price < 10000:
        return 20
    return 50


def round_to_tick(price: float) -> int:
    """Snap a raw price to the nearest valid DSE tick (always >= one tick)."""
    tick = dse_tick(price)
    return max(round(price / tick) * tick, tick)


def current_user(token_data=Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    user = db.query(User).filter(User.email == token_data.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def evaluate_alerts(db: Session):
    """Trigger any active alerts whose condition is now met. Called after price updates."""
    triggered = 0
    alerts = db.query(Alert).filter(Alert.is_active == True, Alert.is_triggered == False).all()
    for alert in alerts:
        if not alert.stock:
            continue
        price = alert.stock.price
        hit = (alert.condition == "ABOVE" and price >= alert.target_price) or \
              (alert.condition == "BELOW" and price <= alert.target_price)
        if hit:
            alert.is_triggered = True
            alert.triggered_at = datetime.utcnow()
            alert.triggered_price = price
            triggered += 1
    if triggered:
        db.commit()
    return triggered


# ==================== AUTH ====================
@app.post("/auth/register", response_model=UserResponse)
def register(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == user.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    db_user = User(
        email=user.email,
        username=user.username,
        hashed_password=get_password_hash(user.password),
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@app.post("/auth/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == form_data.username).first()
    if not db_user or not verify_password(form_data.password, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    access_token = create_access_token(
        data={"sub": db_user.email},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/auth/me", response_model=UserResponse)
def get_me(user: User = Depends(current_user)):
    return user


# ==================== STOCKS ====================
@app.get("/api/stocks", response_model=List[StockResponse])
def get_stocks(
    sector: Optional[str] = None,
    sort: Optional[str] = Query(None, description="price|change|volume|symbol"),
    db: Session = Depends(get_db),
):
    q = db.query(Stock)
    if sector:
        q = q.filter(Stock.sector == sector)
    stocks = q.all()
    if sort == "change":
        stocks.sort(key=lambda s: s.day_change_pct, reverse=True)
    elif sort == "price":
        stocks.sort(key=lambda s: s.price, reverse=True)
    elif sort == "volume":
        stocks.sort(key=lambda s: s.volume, reverse=True)
    else:
        stocks.sort(key=lambda s: s.symbol)
    return stocks


@app.get("/api/search", response_model=List[SearchResult])
def search(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    like = f"%{q}%"
    stocks = db.query(Stock).filter(
        (Stock.symbol.ilike(like)) | (Stock.name.ilike(like)) | (Stock.sector.ilike(like))
    ).limit(20).all()
    return [SearchResult(symbol=s.symbol, name=s.name, sector=s.sector, price=s.price) for s in stocks]


@app.get("/api/stocks/{symbol}", response_model=StockResponse)
def get_stock(symbol: str, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    return stock


@app.get("/api/stocks/{symbol}/history", response_model=List[StockPriceResponse])
def get_stock_history(
    symbol: str,
    range: str = Query("1y", description="1m|6m|1y|3y|5y|max"),
    db: Session = Depends(get_db),
):
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    days = {"1m": 30, "6m": 182, "1y": 365, "3y": 1095, "5y": 1825}.get(range)
    q = db.query(StockPrice).filter(StockPrice.stock_id == stock.id)
    if days:
        cutoff = datetime.utcnow() - timedelta(days=days)
        q = q.filter(StockPrice.date >= cutoff)
    return q.order_by(StockPrice.date).all()


@app.get("/api/stocks/{symbol}/analytics", response_model=StockAnalytics)
def get_stock_analytics(symbol: str, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    prices = db.query(StockPrice).filter(StockPrice.stock_id == stock.id).order_by(StockPrice.date).all()
    closes = [p.close for p in prices]
    current = stock.price or (closes[-1] if closes else 0.0)

    def ret_since(days: int) -> Optional[float]:
        if not prices:
            return None
        cutoff = datetime.utcnow() - timedelta(days=days)
        past = [p for p in prices if p.date <= cutoff]
        if not past:
            # History doesn't reach back this far (e.g. only ~1y of real data) —
            # report null rather than a misleading shorter-period return. A 30-day
            # tolerance still lets a ~1y series answer the 1-year window.
            if prices[0].date > cutoff + timedelta(days=30):
                return None
            base = prices[0].close
        else:
            base = past[-1].close
        return ((current - base) / base * 100) if base else None

    # daily-return volatility (annualised, %)
    volatility = 0.0
    if len(closes) > 2:
        rets = [(closes[i] - closes[i - 1]) / closes[i - 1] for i in range(1, len(closes)) if closes[i - 1]]
        if len(rets) > 1:
            volatility = statistics.pstdev(rets) * (252 ** 0.5) * 100

    return StockAnalytics(
        symbol=stock.symbol,
        current_price=current,
        return_1m=ret_since(30),
        return_6m=ret_since(182),
        return_1y=ret_since(365),
        return_3y=ret_since(1095),
        return_5y=ret_since(1825),
        return_all=(((current - closes[0]) / closes[0] * 100) if closes and closes[0] else None),
        highest=max(closes) if closes else current,
        lowest=min(closes) if closes else current,
        average=(sum(closes) / len(closes)) if closes else current,
        volatility=volatility,
    )


@app.get("/api/stocks/{symbol}/dividends", response_model=List[DividendResponse])
def get_stock_dividends(symbol: str, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    return db.query(Dividend).filter(Dividend.stock_id == stock.id).order_by(Dividend.record_date.desc()).all()


@app.get("/api/stocks/{symbol}/announcements", response_model=List[AnnouncementResponse])
def get_stock_announcements(symbol: str, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    return db.query(Announcement).filter(Announcement.stock_id == stock.id).order_by(Announcement.date.desc()).all()


@app.post("/api/stocks", response_model=StockResponse)
def create_stock(stock: StockCreate, db: Session = Depends(get_db)):
    if db.query(Stock).filter(Stock.symbol == stock.symbol.upper()).first():
        raise HTTPException(status_code=400, detail="Stock already exists")
    db_stock = Stock(**stock.dict())
    db_stock.symbol = db_stock.symbol.upper()
    db.add(db_stock)
    db.commit()
    db.refresh(db_stock)
    return db_stock


@app.put("/api/stocks/{symbol}", response_model=StockResponse)
def update_stock(symbol: str, stock_update: StockUpdate, db: Session = Depends(get_db)):
    db_stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not db_stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    for key, value in stock_update.dict(exclude_unset=True).items():
        setattr(db_stock, key, value)
    db.commit()
    db.refresh(db_stock)
    evaluate_alerts(db)
    return db_stock


# ==================== ANNOUNCEMENTS ====================
@app.get("/api/announcements", response_model=List[AnnouncementResponse])
def get_announcements(limit: int = 20, db: Session = Depends(get_db)):
    return db.query(Announcement).order_by(Announcement.date.desc()).limit(limit).all()


# ==================== SECTORS ====================
@app.get("/api/sectors", response_model=List[SectorResponse])
def get_sectors(db: Session = Depends(get_db)):
    stocks = db.query(Stock).all()
    by_sector: dict = {}
    for s in stocks:
        by_sector.setdefault(s.sector or "Other", []).append(s)

    out = []
    for sector, items in sorted(by_sector.items()):
        changes = [s.day_change_pct for s in items]
        avg_change = sum(changes) / len(changes) if changes else 0.0
        leader = max(items, key=lambda s: s.day_change_pct) if items else None
        out.append(SectorResponse(
            sector=sector,
            stock_count=len(items),
            avg_change_pct=avg_change,
            total_market_cap=sum((s.market_cap or 0) for s in items),
            leader=leader.symbol if leader else None,
            stocks=[SectorStock(symbol=s.symbol, name=s.name, price=s.price,
                                day_change_pct=s.day_change_pct) for s in items],
        ))
    return out


# ==================== MARKET OVERVIEW ====================
@app.get("/api/market/overview", response_model=MarketOverviewResponse)
def get_market_overview(db: Session = Depends(get_db)):
    stocks = db.query(Stock).all()
    gainers = [s for s in stocks if s.day_change_pct > 0]
    losers = [s for s in stocks if s.day_change_pct < 0]
    unchanged = [s for s in stocks if s.day_change_pct == 0]

    return MarketOverviewResponse(
        total_volume=sum(s.volume for s in stocks),
        total_turnover=sum(s.turnover for s in stocks),
        gainers_count=len(gainers),
        losers_count=len(losers),
        unchanged_count=len(unchanged),
        last_updated=datetime.utcnow(),
        top_gainers=sorted(gainers, key=lambda s: s.day_change_pct, reverse=True)[:5],
        top_losers=sorted(losers, key=lambda s: s.day_change_pct)[:5],
        most_active=sorted(stocks, key=lambda s: s.turnover, reverse=True)[:5],
    )


@app.post("/api/market/refresh", response_model=MarketOverviewResponse)
def refresh_market(db: Session = Depends(get_db)):
    """Pull the latest market data.

    When a live source is configured (DSE_DATA_SOURCE=eodhd, etc.) this fetches the
    real latest DSE prices via the scraper. With no live feed (demo mode) it simulates
    a new trading session: each stock's price moves with a small random walk. In both
    cases the daily snapshot + history row are updated and price alerts re-evaluated."""
    import os
    if os.getenv("DSE_DATA_SOURCE", "synthetic").lower() != "synthetic":
        from app.scraper import run_daily_import
        run_daily_import()
        return get_market_overview(db)

    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    for stock in db.query(Stock).all():
        prev = stock.price or 100.0

        # On a real DSE session many counters are thinly traded — ~35% are flat.
        if random.random() < 0.35:
            stock.prev_close = prev
            stock.day_change = 0.0
            stock.day_change_pct = 0.0
            stock.volume = 0.0
            stock.turnover = 0.0
            continue

        # Small, realistic move: ~0.35% std-dev, hard-capped at ±1.5% (DSE counters
        # are thinly traded and move gently). The raw move is then snapped to the
        # counter's tick size, so prices land on valid steps (e.g. 2720 -> 2740),
        # never arbitrary shillings like 2901. A move smaller than one tick simply
        # closes flat — exactly what happens on a quiet day.
        move = max(-0.015, min(0.015, random.gauss(0, 0.0035)))
        new_close = round_to_tick(prev * (1 + move))
        if new_close == prev:
            stock.prev_close = prev
            stock.day_change = 0.0
            stock.day_change_pct = 0.0
            stock.volume = 0.0
            stock.turnover = 0.0
            continue

        vol = round(random.uniform(1_000, 300_000))
        stock.prev_close = prev
        stock.price = new_close
        stock.day_change = round(new_close - prev, 2)
        stock.day_change_pct = round(stock.day_change / prev * 100, 2) if prev else 0.0
        stock.volume = vol
        stock.turnover = round(new_close * vol)

        prev_tick = round_to_tick(prev)
        row = (
            db.query(StockPrice)
            .filter(StockPrice.stock_id == stock.id, StockPrice.date == today)
            .first()
        )
        if row:
            row.close = new_close
            row.high = max(row.high, new_close)
            row.low = min(row.low, new_close)
            row.volume = vol
            row.turnover = stock.turnover
        else:
            db.add(StockPrice(
                stock_id=stock.id, date=today, open=prev_tick,
                high=max(prev_tick, new_close), low=min(prev_tick, new_close),
                close=new_close, volume=vol, turnover=stock.turnover,
                trades=random.randint(1, 120),
            ))
    db.commit()
    evaluate_alerts(db)
    return get_market_overview(db)


# ==================== SUGGESTIONS ====================
def _stock_signals(stock: Stock, db: Session):
    closes = [p.close for p in
              db.query(StockPrice).filter(StockPrice.stock_id == stock.id).order_by(StockPrice.date).all()]
    if len(closes) < 5:
        return None
    current = stock.price or closes[-1]
    avg = sum(closes) / len(closes)
    hi, lo = max(closes), min(closes)
    base_30 = closes[-31] if len(closes) > 31 else closes[0]
    base_1y = closes[-252] if len(closes) > 252 else closes[0]
    mom_30 = (current - base_30) / base_30 * 100 if base_30 else 0.0
    ret_1y = (current - base_1y) / base_1y * 100 if base_1y else 0.0
    pos = (current - lo) / (hi - lo) if hi > lo else 0.5  # 0=at 52w low, 1=at high
    return {"current": current, "avg": avg, "hi": hi, "lo": lo,
            "mom_30": mom_30, "ret_1y": ret_1y, "pos": pos,
            "yield": stock.dividend_yield or 0.0}


def _score_stock(sig: dict):
    """Run the trading algorithm on one stock's signals. Returns
    (buy_score, buy_reasons, sell_score, sell_reasons)."""
    discount = (sig["avg"] - sig["current"]) / sig["avg"] * 100 if sig["avg"] else 0.0

    # --- BUY score ---
    buy_score, buy_reasons = 0.0, []
    if discount > 0:
        buy_score += min(discount, 25) * 0.6
        buy_reasons.append(f"{discount:.0f}% below its average price")
    if sig["ret_1y"] > 0:
        buy_score += min(sig["ret_1y"], 60) * 0.15
        buy_reasons.append(f"up {sig['ret_1y']:.0f}% over 1 year")
    if sig["yield"] > 2:
        buy_score += sig["yield"] * 1.2
        buy_reasons.append(f"{sig['yield']:.1f}% dividend yield")
    if sig["pos"] < 0.4:
        buy_score += (0.4 - sig["pos"]) * 20
        buy_reasons.append("trading near its 52-week low")
    if sig["mom_30"] > 0:
        buy_score += min(sig["mom_30"], 30) * 0.2
        buy_reasons.append(f"up {sig['mom_30']:.0f}% in the last month")

    # --- SELL score ---
    sell_score, sell_reasons = 0.0, []
    if sig["pos"] > 0.85:
        sell_score += (sig["pos"] - 0.85) * 60
        sell_reasons.append("near its 52-week high")
    if sig["mom_30"] < 0:
        sell_score += min(abs(sig["mom_30"]), 30) * 0.4
        sell_reasons.append(f"down {abs(sig['mom_30']):.0f}% in the last month")
    if discount < -5:
        sell_score += min(-discount, 25) * 0.4
        sell_reasons.append(f"{-discount:.0f}% above its average price")

    return buy_score, buy_reasons, sell_score, sell_reasons


def _classify(sig: dict):
    """Collapse the buy/sell scores into a single verdict + the reasons behind it."""
    buy_score, buy_reasons, sell_score, sell_reasons = _score_stock(sig)
    net = buy_score - sell_score
    if net >= 6:
        return "BUY", buy_reasons, net
    if net <= -5:
        return "SELL", sell_reasons, net
    return "HOLD", (buy_reasons + sell_reasons), net


def _signal_timing(action: str, sig: dict):
    """Translate a verdict into a concrete action window + holding horizon, so the
    client knows *when* to act and how long to hold — and that once the window
    passes they should simply hold rather than chase. Returns (timing, horizon,
    valid_until)."""
    today = datetime.utcnow()
    if action == "BUY":
        days = 7 if sig["pos"] < 0.25 else 14 if sig["pos"] < 0.4 else 21
        valid = today + timedelta(days=days)
        timing = f"Buy within ~{days} days (by {valid:%d %b}). After that, hold — don't chase."
        if sig["yield"] > 4:
            horizon = "Hold 12+ months (income)"
        elif sig["ret_1y"] > 15:
            horizon = "Hold 6–12 months (trend)"
        else:
            horizon = "Hold 3–6 months"
        return timing, horizon, valid
    if action == "SELL":
        days = 5 if sig["pos"] > 0.95 else 7 if sig["mom_30"] < -10 else 14
        valid = today + timedelta(days=days)
        return f"Sell / take profit within ~{days} days (by {valid:%d %b}).", "Exit position", valid
    valid = today + timedelta(days=30)
    return f"No action now — re-check around {valid:%d %b}.", "Hold if owned", valid


def _suggestion(stock: Stock, sig: dict) -> Suggestion:
    action, reasons, net = _classify(sig)
    timing, horizon, valid = _signal_timing(action, sig)
    prefix = {"BUY": "Value pick: ", "SELL": "Consider trimming: ", "HOLD": "Neutral: "}[action]
    fallback = {"BUY": "Attractive setup.", "SELL": "Looks overextended.",
                "HOLD": "Fairly valued — mixed signals."}[action]
    reason = (prefix + ", ".join(reasons[:2]) + ".").capitalize() if reasons else fallback
    return Suggestion(
        symbol=stock.symbol, name=stock.name, price=sig["current"], action=action,
        reason=reason, score=round(abs(net), 1), timing=timing, horizon=horizon, valid_until=valid,
    )


def _rank_market(db: Session):
    """Classify every stock into buy / hold / sell buckets, each with timing."""
    buys, holds, sells = [], [], []
    for stock in db.query(Stock).all():
        sig = _stock_signals(stock, db)
        if not sig:
            continue
        item = _suggestion(stock, sig)
        if item.action == "BUY":
            buys.append(item)
        elif item.action == "SELL":
            sells.append(item)
        else:
            holds.append(item)

    buys.sort(key=lambda s: s.score, reverse=True)
    sells.sort(key=lambda s: s.score, reverse=True)
    holds.sort(key=lambda s: s.score)  # most neutral / settled first
    return buys, holds, sells


@app.get("/api/market/signals", response_model=SuggestionsResponse)
def get_market_signals(db: Session = Depends(get_db)):
    """Best-to-buy / hold / sell picks across the whole market, each with a
    suggested action window and holding horizon. Public — no login required."""
    buys, holds, sells = _rank_market(db)
    return SuggestionsResponse(
        buys=buys[:4], holds=holds[:4], sells=sells[:4], generated_at=datetime.utcnow()
    )


@app.get("/api/stocks/{symbol}/signal", response_model=StockSignal)
def get_stock_signal(symbol: str, db: Session = Depends(get_db)):
    """Single, explainable BUY / HOLD / SELL verdict for one stock — answers
    'is this the time to buy this share or not, and for how long?'. Public."""
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    sig = _stock_signals(stock, db)
    if not sig:
        return StockSignal(
            symbol=stock.symbol, name=stock.name, price=stock.price or 0.0,
            action="HOLD", score=0.0, confidence="Low",
            summary="Not enough price history yet to generate a reliable signal.",
            reasons=[], factors=[], generated_at=datetime.utcnow(),
        )

    discount = (sig["avg"] - sig["current"]) / sig["avg"] * 100 if sig["avg"] else 0.0
    action, raw_reasons, net = _classify(sig)
    reasons = [r.capitalize() for r in raw_reasons] or ["Signals are mixed — no clear edge right now."]
    timing, horizon, valid = _signal_timing(action, sig)

    strength = abs(net)
    confidence = "High" if strength >= 14 else "Moderate" if strength >= 7 else "Low"
    verb = {
        "BUY": "Looks like a good time to accumulate",
        "SELL": "Consider trimming or avoiding for now",
        "HOLD": "Hold — wait for a clearer entry",
    }[action]
    summary = f"{verb}. {confidence} conviction from the trading algorithm."

    def sentiment(good: bool, bad: bool):
        return "positive" if good else "negative" if bad else "neutral"

    factors = [
        SignalFactor(
            label="Price vs Average",
            value=(f"{discount:.0f}% below" if discount >= 0 else f"{-discount:.0f}% above"),
            sentiment=sentiment(discount > 2, discount < -2),
        ),
        SignalFactor(
            label="52-Week Position",
            value=f"{sig['pos'] * 100:.0f}% of range",
            sentiment=sentiment(sig["pos"] < 0.4, sig["pos"] > 0.85),
        ),
        SignalFactor(
            label="1-Month Momentum",
            value=f"{sig['mom_30']:+.1f}%",
            sentiment=sentiment(sig["mom_30"] > 0, sig["mom_30"] < 0),
        ),
        SignalFactor(
            label="1-Year Return",
            value=f"{sig['ret_1y']:+.1f}%",
            sentiment=sentiment(sig["ret_1y"] > 0, sig["ret_1y"] < 0),
        ),
        SignalFactor(
            label="Dividend Yield",
            value=f"{sig['yield']:.1f}%",
            sentiment=sentiment(sig["yield"] > 2, False),
        ),
    ]

    return StockSignal(
        symbol=stock.symbol, name=stock.name, price=sig["current"],
        action=action, score=round(net, 1), confidence=confidence,
        summary=summary, timing=timing, horizon=horizon, valid_until=valid,
        reasons=reasons[:3], factors=factors, generated_at=datetime.utcnow(),
    )


# ==================== WATCHLIST ====================
@app.post("/api/watchlist", response_model=WatchlistResponse)
def create_watchlist(watchlist: WatchlistCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db_watchlist = Watchlist(user_id=user.id, name=watchlist.name, description=watchlist.description)
    db.add(db_watchlist)
    db.commit()
    db.refresh(db_watchlist)
    return db_watchlist


@app.get("/api/watchlist", response_model=List[WatchlistResponse])
def get_user_watchlists(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Watchlist).filter(Watchlist.user_id == user.id).all()


@app.get("/api/watchlist/{watchlist_id}", response_model=WatchlistResponse)
def get_watchlist(watchlist_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    watchlist = db.query(Watchlist).filter(Watchlist.id == watchlist_id).first()
    if not watchlist:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    if watchlist.user_id != user.id:
        raise HTTPException(status_code=403, detail="Unauthorized")
    return watchlist


@app.post("/api/watchlist/{watchlist_id}/add/{stock_id}")
def add_to_watchlist(watchlist_id: int, stock_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    watchlist = db.query(Watchlist).filter(Watchlist.id == watchlist_id).first()
    if not watchlist or watchlist.user_id != user.id:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    if stock not in watchlist.stocks:
        watchlist.stocks.append(stock)
        db.commit()
    return {"message": "Stock added to watchlist"}


@app.delete("/api/watchlist/{watchlist_id}/remove/{stock_id}")
def remove_from_watchlist(watchlist_id: int, stock_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    watchlist = db.query(Watchlist).filter(Watchlist.id == watchlist_id).first()
    if not watchlist or watchlist.user_id != user.id:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if stock and stock in watchlist.stocks:
        watchlist.stocks.remove(stock)
        db.commit()
    return {"message": "Stock removed from watchlist"}


@app.delete("/api/watchlist/{watchlist_id}")
def delete_watchlist(watchlist_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    watchlist = db.query(Watchlist).filter(Watchlist.id == watchlist_id).first()
    if not watchlist or watchlist.user_id != user.id:
        raise HTTPException(status_code=404, detail="Watchlist not found")
    db.delete(watchlist)
    db.commit()
    return {"message": "Watchlist deleted"}


# ==================== ALERTS ====================
@app.post("/api/alerts", response_model=AlertResponse)
def create_alert(alert: AlertCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if alert.condition not in ("ABOVE", "BELOW"):
        raise HTTPException(status_code=400, detail="condition must be ABOVE or BELOW")
    stock = db.query(Stock).filter(Stock.id == alert.stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    db_alert = Alert(
        user_id=user.id, stock_id=alert.stock_id,
        condition=alert.condition, target_price=alert.target_price,
    )
    db.add(db_alert)
    db.commit()
    db.refresh(db_alert)
    evaluate_alerts(db)
    db.refresh(db_alert)
    return db_alert


@app.get("/api/alerts", response_model=List[AlertResponse])
def get_alerts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Alert).filter(Alert.user_id == user.id).order_by(Alert.created_at.desc()).all()


@app.delete("/api/alerts/{alert_id}")
def delete_alert(alert_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert or alert.user_id != user.id:
        raise HTTPException(status_code=404, detail="Alert not found")
    db.delete(alert)
    db.commit()
    return {"message": "Alert deleted"}


# ==================== HEALTH ====================
@app.get("/")
def root():
    return {"message": "DSE Investor Intelligence API is running", "version": "1.0.0"}


# ==================== AUTOMATIC DATA IMPORT (scheduler) ====================
@app.on_event("startup")
def _start_auto_import():
    """Optionally pull fresh DSE data automatically in the background.

    Enable with DSE_AUTO_IMPORT=1. By default it runs the import once per weekday
    after market close (17:00 server time). Set DSE_IMPORT_INTERVAL_MIN=N to instead
    poll every N minutes (useful with a real, intraday source).

    The job runs in a background thread and only does light, incremental DB writes,
    so it never blocks API requests — the app stays fast regardless of the feed.
    """
    import os
    if os.getenv("DSE_AUTO_IMPORT", "").lower() not in ("1", "true", "yes"):
        return
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
        from apscheduler.triggers.interval import IntervalTrigger
        from app.scraper import run_daily_import

        scheduler = BackgroundScheduler(daemon=True)
        interval = os.getenv("DSE_IMPORT_INTERVAL_MIN")
        if interval:
            scheduler.add_job(run_daily_import, IntervalTrigger(minutes=int(interval)),
                              id="dse_import", max_instances=1, coalesce=True)
            print(f"[scheduler] auto-import every {interval} min")
        else:
            scheduler.add_job(run_daily_import,
                              CronTrigger(day_of_week="mon-fri", hour=17, minute=0),
                              id="dse_import", max_instances=1, coalesce=True)
            print("[scheduler] auto-import Mon-Fri 17:00")
        scheduler.start()
        app.state.scheduler = scheduler
    except Exception as e:  # pragma: no cover
        print(f"[scheduler] not started: {e}")
