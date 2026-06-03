"""
DSE market-data import service.

This module pulls real Dar es Salaam Stock Exchange data into the platform's
database. It supports pluggable sources selected with the DSE_DATA_SOURCE
environment variable:

    DSE_DATA_SOURCE = "synthetic"   (default) demo mode — simulates a trading day
    DSE_DATA_SOURCE = "eodhd"       real data via the EODHD market-data API

Why EODHD? The DSE's own real-time feed (data.dse.co.tz) is a paid/contracted
product and the public dse.co.tz pages render prices with JavaScript (not directly
scrapeable). EODHD exposes DSE end-of-day and real-time data as clean JSON behind a
single API key, which makes it the most practical drop-in source. Any other provider
(or the official DSE feed once you have a contract) can be added the same way: just
implement a function that returns `PriceRecord`s.

Usage:
    python -m app.scraper              # import the latest prices (daily job)
    python -m app.scraper --bootstrap  # replace history with real OHLCV (run once)

Schedule the daily job Monday-Friday after market close, e.g. cron:
    0 17 * * 1-5  cd /path/backend && DSE_DATA_SOURCE=eodhd EODHD_API_KEY=xxx .venv/bin/python -m app.scraper
"""
from __future__ import annotations

import os
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional

import requests
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Stock, StockPrice

DATA_SOURCE = os.getenv("DSE_DATA_SOURCE", "synthetic").lower()
EODHD_API_KEY = os.getenv("EODHD_API_KEY", "")
EODHD_EXCHANGE = os.getenv("EODHD_EXCHANGE", "DSE")  # EODHD's code for Dar es Salaam
HTTP_TIMEOUT = 20


@dataclass
class PriceRecord:
    symbol: str
    date: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: float
    trades: int


# --------------------------------------------------------------------------- #
# EODHD adapter (real data)
# --------------------------------------------------------------------------- #
def _eodhd_symbol(symbol: str) -> str:
    return f"{symbol.upper()}.{EODHD_EXCHANGE}"


def _eodhd_realtime(symbol: str) -> Optional[PriceRecord]:
    """Latest quote for one symbol via EODHD real-time endpoint."""
    url = f"https://eodhd.com/api/real-time/{_eodhd_symbol(symbol)}"
    params = {"api_token": EODHD_API_KEY, "fmt": "json"}
    r = requests.get(url, params=params, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    d = r.json()
    close = _num(d.get("close"))
    if close is None:
        return None  # "NA" — not traded today
    vol = _num(d.get("volume")) or 0.0
    return PriceRecord(
        symbol=symbol.upper(),
        date=datetime.utcfromtimestamp(d["timestamp"]).replace(hour=0, minute=0, second=0, microsecond=0)
        if d.get("timestamp") else datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0),
        open=_num(d.get("open")) or close,
        high=_num(d.get("high")) or close,
        low=_num(d.get("low")) or close,
        close=close,
        volume=vol,
        turnover=round(close * vol, 2),
        trades=0,
    )


def _eodhd_bulk_latest() -> List[PriceRecord]:
    """Latest end-of-day prices for the WHOLE exchange in a single HTTP request.
    This is the efficient path for the daily job — one call instead of one per
    symbol (and no PDF report downloads), so it stays fast and light."""
    url = f"https://eodhd.com/api/eod-bulk-last-day/{EODHD_EXCHANGE}"
    params = {"api_token": EODHD_API_KEY, "fmt": "json"}
    r = requests.get(url, params=params, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    out: List[PriceRecord] = []
    for row in r.json():
        close = _num(row.get("close"))
        if close is None:
            continue
        vol = _num(row.get("volume")) or 0.0
        out.append(PriceRecord(
            symbol=str(row.get("code", "")).upper(),
            date=datetime.strptime(row["date"], "%Y-%m-%d") if row.get("date")
            else datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0),
            open=_num(row.get("open")) or close,
            high=_num(row.get("high")) or close,
            low=_num(row.get("low")) or close,
            close=close, volume=vol, turnover=round(close * vol, 2), trades=0,
        ))
    return out


def _eodhd_history(symbol: str, years: int = 5) -> List[PriceRecord]:
    """Full daily OHLCV history for one symbol via EODHD end-of-day endpoint."""
    frm = (datetime.utcnow() - timedelta(days=365 * years)).strftime("%Y-%m-%d")
    url = f"https://eodhd.com/api/eod/{_eodhd_symbol(symbol)}"
    params = {"api_token": EODHD_API_KEY, "fmt": "json", "from": frm, "period": "d"}
    r = requests.get(url, params=params, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    out: List[PriceRecord] = []
    for row in r.json():
        close = _num(row.get("close"))
        if close is None:
            continue
        vol = _num(row.get("volume")) or 0.0
        out.append(PriceRecord(
            symbol=symbol.upper(),
            date=datetime.strptime(row["date"], "%Y-%m-%d"),
            open=_num(row.get("open")) or close,
            high=_num(row.get("high")) or close,
            low=_num(row.get("low")) or close,
            close=close, volume=vol, turnover=round(close * vol, 2), trades=0,
        ))
    return out


def _eodhd_eod_latest(symbol: str) -> Optional[PriceRecord]:
    """Most recent end-of-day bar for one symbol via the EODHD `eod` endpoint.
    This is the reliable per-symbol path on plans without bulk access (the free
    tier blocks bulk, and DSE real-time often returns 'NA'). Costs ~1 API call."""
    frm = (datetime.utcnow() - timedelta(days=14)).strftime("%Y-%m-%d")
    url = f"https://eodhd.com/api/eod/{_eodhd_symbol(symbol)}"
    params = {"api_token": EODHD_API_KEY, "fmt": "json", "from": frm, "period": "d"}
    r = requests.get(url, params=params, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    rows = r.json()
    if not rows:
        return None
    row = rows[-1]
    close = _num(row.get("close"))
    if close is None:
        return None
    vol = _num(row.get("volume")) or 0.0
    return PriceRecord(
        symbol=symbol.upper(),
        date=datetime.strptime(row["date"], "%Y-%m-%d"),
        open=_num(row.get("open")) or close,
        high=_num(row.get("high")) or close,
        low=_num(row.get("low")) or close,
        close=close, volume=vol, turnover=round(close * vol, 2), trades=0,
    )


def _num(v) -> Optional[float]:
    try:
        if v in (None, "NA", ""):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Synthetic adapter (demo fallback)
# --------------------------------------------------------------------------- #
def _synthetic_next_day(db: Session) -> List[PriceRecord]:
    records: List[PriceRecord] = []
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    for stock in db.query(Stock).all():
        last = (db.query(StockPrice).filter(StockPrice.stock_id == stock.id)
                .order_by(StockPrice.date.desc()).first())
        base = last.close if last else (stock.price or 100.0)
        close = round(max(base * (1 + random.uniform(-0.03, 0.03)), 1.0), 2)
        vol = round(random.uniform(1_000, 500_000))
        records.append(PriceRecord(
            symbol=stock.symbol, date=today, open=round(base, 2),
            high=round(max(base, close) * random.uniform(1.0, 1.02), 2),
            low=round(min(base, close) * random.uniform(0.98, 1.0), 2),
            close=close, volume=vol, turnover=round(close * vol, 2),
            trades=random.randint(1, 120),
        ))
    return records


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def fetch_latest_prices(db: Session) -> List[PriceRecord]:
    """Return the latest price for every tracked stock from the configured source."""
    if DATA_SOURCE == "eodhd":
        if not EODHD_API_KEY:
            raise RuntimeError("DSE_DATA_SOURCE=eodhd but EODHD_API_KEY is not set.")
        tracked = {s.symbol.upper() for s in db.query(Stock.symbol).all()}
        # Preferred: one bulk request for the whole exchange (paid plans). On the
        # free tier this is blocked (HTTP 423), so we fall back to per-symbol EOD.
        try:
            return [r for r in _eodhd_bulk_latest() if r.symbol in tracked]
        except requests.RequestException as e:
            print(f"  ! bulk unavailable ({e}); using per-symbol end-of-day")
        # Fallback: per-symbol end-of-day (works on the free plan; ~1 call/symbol).
        records: List[PriceRecord] = []
        for stock in db.query(Stock).all():
            try:
                rec = _eodhd_eod_latest(stock.symbol)
                if rec:
                    records.append(rec)
            except requests.RequestException as e:
                print(f"  ! {stock.symbol}: {e}")
        return records
    return _synthetic_next_day(db)


def _apply_record(db: Session, stock: Stock, rec: PriceRecord) -> bool:
    """Insert a price row (if new for that date) and refresh the stock snapshot."""
    exists = (db.query(StockPrice)
              .filter(StockPrice.stock_id == stock.id, StockPrice.date == rec.date).first())
    if exists:
        return False
    db.add(StockPrice(stock_id=stock.id, date=rec.date, open=rec.open, high=rec.high,
                      low=rec.low, close=rec.close, volume=rec.volume,
                      turnover=rec.turnover, trades=rec.trades))
    prev = stock.price
    stock.prev_close = prev
    stock.price = rec.close
    stock.day_change = round(rec.close - prev, 2)
    stock.day_change_pct = round((stock.day_change / prev * 100), 2) if prev else 0.0
    stock.volume = rec.volume
    stock.turnover = rec.turnover
    return True


def run_daily_import() -> int:
    """Import the latest prices into the DB and re-evaluate alerts. Returns rows added."""
    from app.main import evaluate_alerts  # local import avoids circular import at load

    db = SessionLocal()
    imported = 0
    try:
        print(f"[scraper] source={DATA_SOURCE}")
        for rec in fetch_latest_prices(db):
            stock = db.query(Stock).filter(Stock.symbol == rec.symbol).first()
            if stock and _apply_record(db, stock, rec):
                imported += 1
        db.commit()
        evaluate_alerts(db)
        print(f"[scraper] imported {imported} price rows.")
    finally:
        db.close()
    return imported


def bootstrap_history(years: int = 5) -> int:
    """Replace stored history with REAL OHLCV from the data provider (run once).
    Only EODHD is wired; with the synthetic source this is a no-op."""
    if DATA_SOURCE != "eodhd":
        print("[scraper] bootstrap requires DSE_DATA_SOURCE=eodhd; nothing to do.")
        return 0
    if not EODHD_API_KEY:
        raise RuntimeError("EODHD_API_KEY is not set.")

    db = SessionLocal()
    total = 0
    try:
        for stock in db.query(Stock).all():
            try:
                rows = _eodhd_history(stock.symbol, years)
            except requests.RequestException as e:
                print(f"  ! {stock.symbol}: {e}")
                continue
            if not rows:
                print(f"  - {stock.symbol}: no data")
                continue
            db.query(StockPrice).filter(StockPrice.stock_id == stock.id).delete()
            for rec in rows:
                db.add(StockPrice(stock_id=stock.id, date=rec.date, open=rec.open, high=rec.high,
                                  low=rec.low, close=rec.close, volume=rec.volume,
                                  turnover=rec.turnover, trades=rec.trades))
            last, prev = rows[-1], (rows[-2] if len(rows) > 1 else rows[-1])
            stock.price = last.close
            stock.prev_close = prev.close
            stock.day_change = round(last.close - prev.close, 2)
            stock.day_change_pct = round(stock.day_change / prev.close * 100, 2) if prev.close else 0.0
            stock.volume = last.volume
            stock.turnover = last.turnover
            total += len(rows)
            print(f"  + {stock.symbol}: {len(rows)} rows")
        db.commit()
        print(f"[scraper] bootstrapped {total} real price rows.")
    finally:
        db.close()
    return total


if __name__ == "__main__":
    import sys
    if "--bootstrap" in sys.argv:
        bootstrap_history()
    else:
        run_daily_import()
