"""
Seed the DSE platform database with the listed companies, ~5.5 years of daily
price history, dividend history, announcements and a demo user (portfolio +
watchlist). Run from the backend directory:

    .venv/bin/python -m app.seed
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.database import Base, engine, SessionLocal
from app.models import (
    User, Stock, StockPrice, Dividend, Announcement,
    Portfolio, PortfolioItem, Watchlist, Alert,
)
from app.security import get_password_hash

random.seed(42)

# symbol, name, sector, base_price(TZS), shares_outstanding, listing_year, description
# Prices anchored to real DSE closing levels (mid-2026) so the platform reflects
# realistic values. For live data, configure the EODHD source (see README / scraper.py).
COMPANIES = [
    ("CRDB", "CRDB Bank PLC", "Banking", 2720, 2_611_840_000, 2009,
     "The largest bank in Tanzania by assets, offering retail, corporate and microfinance services."),
    ("NMB", "NMB Bank PLC", "Banking", 13800, 500_000_000, 2008,
     "One of Tanzania's largest banks with the widest branch network across the country."),
    ("DCB", "DCB Commercial Bank PLC", "Banking", 230, 200_000_000, 2008,
     "Community-focused commercial bank serving SMEs and individuals."),
    ("MKCB", "Mkombozi Commercial Bank PLC", "Banking", 4930, 20_000_000, 2017,
     "Faith-based commercial bank serving SMEs, individuals and institutions."),
    ("MBP", "Maendeleo Bank PLC", "Banking", 880, 35_000_000, 2013,
     "A growing commercial bank focused on development and SME financing."),
    ("NICO", "National Investments Company Ltd (NICOL)", "Financial Services", 850, 200_000_000, 2008,
     "Investment company holding a diversified portfolio of Tanzanian assets."),
    ("DSE", "Dar es Salaam Stock Exchange PLC", "Financial Services", 6670, 24_192_000, 2016,
     "The self-listed national securities exchange of Tanzania."),
    ("JHL", "Jubilee Holdings Ltd", "Insurance", 5500, 72_472_950, 2006,
     "Leading East African insurance and financial services group (cross-listed)."),
    ("VODA", "Vodacom Tanzania PLC", "Telecommunications", 800, 2_240_000_000, 2017,
     "The largest mobile network operator in Tanzania, including M-Pesa mobile money."),
    ("TBL", "Tanzania Breweries Ltd", "Industrial & Allied", 10350, 295_122_500, 1998,
     "Tanzania's leading brewer and a subsidiary of AB InBev."),
    ("TCC", "Tanzania Cigarette Company PLC", "Industrial & Allied", 12600, 100_000_000, 2000,
     "The dominant cigarette manufacturer in Tanzania."),
    ("TPCC", "Tanzania Portland Cement PLC (Twiga)", "Industrial & Allied", 7400, 179_923_100, 2006,
     "Manufacturer of the Twiga cement brand, a market leader in construction materials."),
    ("TOL", "TOL Gases Ltd", "Industrial & Allied", 670, 65_000_000, 1998,
     "Producer of industrial and medical gases across Tanzania."),
    ("SWIS", "Swissport Tanzania PLC", "Transport & Logistics", 2630, 36_000_000, 2003,
     "Provider of ground handling and cargo services at Tanzanian airports."),
    ("EABL", "East African Breweries Ltd", "Industrial & Allied", 3000, 790_774_356, 2005,
     "Regional beverage giant, cross-listed from the Nairobi Securities Exchange."),
    ("KCB", "KCB Group PLC", "Banking", 1770, 3_213_462_815, 2008,
     "Pan-African banking group, cross-listed from Nairobi."),
    ("KA", "Kenya Airways PLC", "Transport & Logistics", 100, 5_681_738_063, 2004,
     "East African flag carrier airline, cross-listed from Nairobi."),
    ("NMG", "Nation Media Group PLC", "Commercial Services", 1900, 188_542_286, 2011,
     "The largest independent media house in East and Central Africa (cross-listed)."),
]

ANNOUNCEMENT_TEMPLATES = [
    ("{name} announces full-year financial results", "Annual Report"),
    ("{name} board recommends dividend for shareholders", "Dividend"),
    ("Notice of Annual General Meeting - {name}", "AGM"),
    ("{name} releases quarterly trading update", "Trading Update"),
    ("{name} announces changes to its board of directors", "Corporate"),
]

HISTORY_DAYS = 365 * 5 + 180  # ~5.5 years


def _is_trading_day(d: datetime) -> bool:
    return d.weekday() < 5  # Mon-Fri


def _round_to_tick(price: float) -> int:
    """Snap a price to a realistic DSE tick step so closes never land on
    arbitrary shillings. Mirrors backend/app/main.py:round_to_tick."""
    if price < 100:
        tick = 1
    elif price < 500:
        tick = 5
    elif price < 2000:
        tick = 10
    elif price < 10000:
        tick = 20
    else:
        tick = 50
    return max(round(price / tick) * tick, tick)


def build_history(base_price: float):
    """Generate a list of daily OHLCV dicts ending today via a gentle random walk
    with a slight upward drift, so analytics/returns look realistic."""
    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=HISTORY_DAYS)
    # work backwards from base so the *first* price is plausible, then walk forward
    price = base_price * random.uniform(0.55, 0.8)
    rows = []
    d = start
    while d <= datetime.utcnow():
        if _is_trading_day(d):
            drift = 0.0004                      # mild long-term growth
            shock = random.gauss(0, 0.012)      # daily volatility
            price = max(price * (1 + drift + shock), 1.0)
            o = price * random.uniform(0.995, 1.005)
            c = price
            hi = max(o, c) * random.uniform(1.0, 1.015)
            lo = min(o, c) * random.uniform(0.985, 1.0)
            vol = round(random.uniform(2_000, 800_000))
            rows.append({
                "date": d, "open": round(o, 2), "high": round(hi, 2),
                "low": round(lo, 2), "close": round(c, 2),
                "volume": vol, "turnover": round(c * vol, 2),
                "trades": random.randint(1, 150),
            })
        d += timedelta(days=1)

    # Anchor the series so the LATEST close equals the real DSE price, keeping the
    # walk's shape but making the current price (and all key stats) realistic.
    factor = base_price / rows[-1]["close"] if rows[-1]["close"] else 1.0
    for r in rows:
        for k in ("open", "high", "low", "close"):
            r[k] = _round_to_tick(r[k] * factor)
        # keep OHLC internally consistent after snapping
        r["high"] = max(r["high"], r["open"], r["close"])
        r["low"] = min(r["low"], r["open"], r["close"])
        r["turnover"] = round(r["close"] * r["volume"], 2)
    return rows


def seed():
    print("Dropping and recreating tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        stocks_by_symbol = {}
        for sym, name, sector, base, shares, listing_year, desc in COMPANIES:
            print(f"  Seeding {sym} ...")
            stock = Stock(
                symbol=sym, name=name, sector=sector, description=desc,
                listing_date=datetime(listing_year, 1, 15),
            )
            db.add(stock)
            db.flush()
            stocks_by_symbol[sym] = stock

            history = build_history(base)
            for row in history:
                db.add(StockPrice(stock_id=stock.id, **row))

            last, prev = history[-1], history[-2]
            stock.price = last["close"]
            stock.prev_close = prev["close"]
            stock.day_change = round(last["close"] - prev["close"], 2)
            stock.day_change_pct = round(stock.day_change / prev["close"] * 100, 2) if prev["close"] else 0.0
            stock.volume = last["volume"]
            stock.turnover = last["turnover"]
            stock.market_cap = round(stock.price * shares)
            stock.eps = round(stock.price / random.uniform(6, 18), 2)
            stock.pe_ratio = round(stock.price / stock.eps, 2) if stock.eps else None

            # Dividends: one per year for the last few years
            latest_div = 0.0
            for yr in range(datetime.utcnow().year - 4, datetime.utcnow().year):
                amount = round(stock.price * random.uniform(0.01, 0.06), 2)
                latest_div = amount
                db.add(Dividend(
                    stock_id=stock.id, amount=amount,
                    record_date=datetime(yr, 6, 30), payment_date=datetime(yr, 8, 15),
                    dividend_yield=round(amount / stock.price * 100, 2), year=yr,
                ))
            stock.dividend_yield = round(latest_div / stock.price * 100, 2) if stock.price else 0.0

            # A couple of recent announcements
            for i in range(2):
                tmpl, cat = random.choice(ANNOUNCEMENT_TEMPLATES)
                db.add(Announcement(
                    stock_id=stock.id, title=tmpl.format(name=name), category=cat,
                    date=datetime.utcnow() - timedelta(days=random.randint(3, 120)),
                ))

        # Market-wide announcements
        db.add(Announcement(stock_id=None, title="DSE All Share Index closes higher on banking rally",
                            category="Market", date=datetime.utcnow() - timedelta(days=1)))
        db.add(Announcement(stock_id=None, title="DSE publishes monthly market statistics report",
                            category="Market", date=datetime.utcnow() - timedelta(days=7)))

        # Demo user with a portfolio + watchlist + alerts
        demo = User(
            email="demo@dse.co.tz", username="demo",
            hashed_password=get_password_hash("demo1234"), role="user",
        )
        db.add(demo)
        db.flush()

        portfolio = Portfolio(
            user_id=demo.id, name="My DSE Portfolio",
            description="Sample long-term Tanzanian equities portfolio",
            cash_balance=15_000_000.0,
        )
        db.add(portfolio)
        db.flush()

        for sym, qty in [("CRDB", 10_000), ("NMB", 1_200), ("VODA", 6_000), ("TPCC", 800)]:
            s = stocks_by_symbol[sym]
            cost = round(s.price * random.uniform(0.7, 0.95), 2)
            db.add(PortfolioItem(
                portfolio_id=portfolio.id, stock_id=s.id, quantity=qty, average_cost=cost,
            ))

        watchlist = Watchlist(user_id=demo.id, name="Banking & Telecom",
                              description="Stocks I'm tracking")
        db.add(watchlist)
        db.flush()
        for sym in ["CRDB", "NMB", "VODA", "TBL"]:
            watchlist.stocks.append(stocks_by_symbol[sym])

        db.add(Alert(user_id=demo.id, stock_id=stocks_by_symbol["CRDB"].id,
                     condition="ABOVE", target_price=round(stocks_by_symbol["CRDB"].price * 1.2, 2)))
        db.add(Alert(user_id=demo.id, stock_id=stocks_by_symbol["NMB"].id,
                     condition="BELOW", target_price=round(stocks_by_symbol["NMB"].price * 0.8, 2)))

        db.commit()
        n_prices = db.query(StockPrice).count()
        print(f"\nDone. {len(COMPANIES)} stocks, {n_prices} price rows.")
        print("Demo login -> email: demo@dse.co.tz  password: demo1234")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
