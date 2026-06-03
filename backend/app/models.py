from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Table
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

# Association table for many-to-many watchlist relationship
watchlist_stocks = Table(
    'watchlist_stocks',
    Base.metadata,
    Column('watchlist_id', Integer, ForeignKey('watchlist.id')),
    Column('stock_id', Integer, ForeignKey('stock.id'))
)


class User(Base):
    __tablename__ = "user"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True)
    role = Column(String, default="user")  # "user" or "admin"
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    portfolios = relationship("Portfolio", back_populates="owner")
    watchlists = relationship("Watchlist", back_populates="owner")
    transactions = relationship("Transaction", back_populates="user")
    alerts = relationship("Alert", back_populates="user", cascade="all, delete-orphan")


class Stock(Base):
    __tablename__ = "stock"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, unique=True, index=True)
    name = Column(String)
    sector = Column(String, index=True)
    description = Column(String, nullable=True)
    price = Column(Float, default=0.0)
    market_cap = Column(Float, nullable=True)
    pe_ratio = Column(Float, nullable=True)
    eps = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    # Latest trading-day snapshot used by the market overview / tables
    prev_close = Column(Float, default=0.0)
    day_change = Column(Float, default=0.0)
    day_change_pct = Column(Float, default=0.0)
    volume = Column(Float, default=0.0)
    turnover = Column(Float, default=0.0)
    listing_date = Column(DateTime, nullable=True)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    portfolio_items = relationship("PortfolioItem", back_populates="stock")
    watchlists = relationship("Watchlist", secondary=watchlist_stocks, back_populates="stocks")
    prices = relationship("StockPrice", back_populates="stock", cascade="all, delete-orphan",
                          order_by="StockPrice.date")
    dividends = relationship("Dividend", back_populates="stock", cascade="all, delete-orphan",
                             order_by="Dividend.record_date")
    announcements = relationship("Announcement", back_populates="stock", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="stock", cascade="all, delete-orphan")


class StockPrice(Base):
    """One row per stock per trading day (historical price database)."""
    __tablename__ = "stock_price"

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stock.id"), index=True)
    date = Column(DateTime, index=True)
    open = Column(Float, default=0.0)
    high = Column(Float, default=0.0)
    low = Column(Float, default=0.0)
    close = Column(Float, default=0.0)
    volume = Column(Float, default=0.0)
    turnover = Column(Float, default=0.0)
    trades = Column(Integer, default=0)

    stock = relationship("Stock", back_populates="prices")


class Dividend(Base):
    __tablename__ = "dividend"

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stock.id"), index=True)
    amount = Column(Float)            # dividend per share (TZS)
    record_date = Column(DateTime)
    payment_date = Column(DateTime, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    year = Column(Integer, index=True)

    stock = relationship("Stock", back_populates="dividends")


class Announcement(Base):
    __tablename__ = "announcement"

    id = Column(Integer, primary_key=True, index=True)
    stock_id = Column(Integer, ForeignKey("stock.id"), nullable=True, index=True)
    title = Column(String)
    category = Column(String, default="General")  # Dividend, Annual Report, Rights Issue, AGM...
    date = Column(DateTime, default=datetime.utcnow)
    link = Column(String, nullable=True)

    stock = relationship("Stock", back_populates="announcements")


class Portfolio(Base):
    __tablename__ = "portfolio"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"))
    name = Column(String)
    description = Column(String, nullable=True)
    total_value = Column(Float, default=0.0)
    cash_balance = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner = relationship("User", back_populates="portfolios")
    items = relationship("PortfolioItem", back_populates="portfolio", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="portfolio")


class PortfolioItem(Base):
    __tablename__ = "portfolio_item"

    id = Column(Integer, primary_key=True, index=True)
    portfolio_id = Column(Integer, ForeignKey("portfolio.id"))
    stock_id = Column(Integer, ForeignKey("stock.id"))
    quantity = Column(Float)
    average_cost = Column(Float)
    current_value = Column(Float, default=0.0)
    gain_loss = Column(Float, default=0.0)
    gain_loss_percentage = Column(Float, default=0.0)
    purchase_date = Column(DateTime, default=datetime.utcnow)

    portfolio = relationship("Portfolio", back_populates="items")
    stock = relationship("Stock", back_populates="portfolio_items")


class Watchlist(Base):
    __tablename__ = "watchlist"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"))
    name = Column(String)
    description = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner = relationship("User", back_populates="watchlists")
    stocks = relationship("Stock", secondary=watchlist_stocks, back_populates="watchlists")


class Transaction(Base):
    __tablename__ = "transaction"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"))
    portfolio_id = Column(Integer, ForeignKey("portfolio.id"))
    stock_symbol = Column(String)
    transaction_type = Column(String)  # "BUY" or "SELL"
    quantity = Column(Float)
    price = Column(Float)
    total_amount = Column(Float)
    commission = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="transactions")
    portfolio = relationship("Portfolio", back_populates="transactions")


class Alert(Base):
    __tablename__ = "alert"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"), index=True)
    stock_id = Column(Integer, ForeignKey("stock.id"))
    condition = Column(String)        # "ABOVE" or "BELOW"
    target_price = Column(Float)
    is_active = Column(Boolean, default=True)
    is_triggered = Column(Boolean, default=False)
    triggered_at = Column(DateTime, nullable=True)
    triggered_price = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="alerts")
    stock = relationship("Stock", back_populates="alerts")


class MarketOverview(Base):
    __tablename__ = "market_overview"

    id = Column(Integer, primary_key=True, index=True)
    total_volume = Column(Float, default=0.0)
    total_turnover = Column(Float, default=0.0)
    gainers_count = Column(Integer, default=0)
    losers_count = Column(Integer, default=0)
    unchanged_count = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
