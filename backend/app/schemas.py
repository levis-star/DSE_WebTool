from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# ==================== User ====================
class UserBase(BaseModel):
    email: EmailStr
    username: str


class UserCreate(UserBase):
    password: str


class UserResponse(UserBase):
    id: int
    is_active: bool
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== Stock ====================
class StockBase(BaseModel):
    symbol: str
    name: str
    sector: str


class StockCreate(StockBase):
    price: float = 0.0
    description: Optional[str] = None


class StockResponse(StockBase):
    id: int
    description: Optional[str] = None
    price: float
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    eps: Optional[float] = None
    dividend_yield: Optional[float] = None
    prev_close: float
    day_change: float
    day_change_pct: float
    volume: float
    turnover: float
    listing_date: Optional[datetime] = None
    last_updated: datetime

    class Config:
        from_attributes = True


class StockUpdate(BaseModel):
    price: Optional[float] = None
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    eps: Optional[float] = None
    dividend_yield: Optional[float] = None


class StockPriceResponse(BaseModel):
    date: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: float
    trades: int

    class Config:
        from_attributes = True


class StockAnalytics(BaseModel):
    symbol: str
    current_price: float
    return_1m: Optional[float] = None
    return_6m: Optional[float] = None
    return_1y: Optional[float] = None
    return_3y: Optional[float] = None
    return_5y: Optional[float] = None
    return_all: Optional[float] = None
    highest: float
    lowest: float
    average: float
    volatility: float


# ==================== Dividend ====================
class DividendResponse(BaseModel):
    id: int
    amount: float
    record_date: datetime
    payment_date: Optional[datetime] = None
    dividend_yield: Optional[float] = None
    year: int

    class Config:
        from_attributes = True


# ==================== Announcement ====================
class AnnouncementResponse(BaseModel):
    id: int
    stock_id: Optional[int] = None
    title: str
    category: str
    date: datetime
    link: Optional[str] = None

    class Config:
        from_attributes = True


# ==================== Sector ====================
class SectorStock(BaseModel):
    symbol: str
    name: str
    price: float
    day_change_pct: float


class SectorResponse(BaseModel):
    sector: str
    stock_count: int
    avg_change_pct: float
    total_market_cap: float
    leader: Optional[str] = None
    stocks: List[SectorStock]


# ==================== Portfolio ====================
class PortfolioItemBase(BaseModel):
    stock_id: int
    quantity: float
    average_cost: float


class PortfolioItemCreate(PortfolioItemBase):
    pass


class PortfolioItemResponse(PortfolioItemBase):
    id: int
    portfolio_id: int
    current_value: float
    gain_loss: float
    gain_loss_percentage: float
    stock: StockResponse

    class Config:
        from_attributes = True


class PortfolioBase(BaseModel):
    name: str
    description: Optional[str] = None


class PortfolioCreate(PortfolioBase):
    cash_balance: float = 100000.0


class PortfolioResponse(PortfolioBase):
    id: int
    user_id: int
    total_value: float
    cash_balance: float
    created_at: datetime
    items: List[PortfolioItemResponse]

    class Config:
        from_attributes = True


# ==================== Watchlist ====================
class WatchlistBase(BaseModel):
    name: str
    description: Optional[str] = None


class WatchlistCreate(WatchlistBase):
    pass


class WatchlistResponse(WatchlistBase):
    id: int
    user_id: int
    created_at: datetime
    stocks: List[StockResponse]

    class Config:
        from_attributes = True


class WatchlistUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


# ==================== Transaction ====================
class TransactionBase(BaseModel):
    stock_symbol: str
    transaction_type: str
    quantity: float
    price: float


class TransactionCreate(TransactionBase):
    portfolio_id: int
    commission: float = 0.0


class TransactionResponse(TransactionBase):
    id: int
    user_id: int
    portfolio_id: int
    total_amount: float
    commission: float
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== Alert ====================
class AlertCreate(BaseModel):
    stock_id: int
    condition: str   # "ABOVE" or "BELOW"
    target_price: float


class AlertResponse(BaseModel):
    id: int
    user_id: int
    stock_id: int
    condition: str
    target_price: float
    is_active: bool
    is_triggered: bool
    triggered_at: Optional[datetime] = None
    triggered_price: Optional[float] = None
    created_at: datetime
    stock: StockResponse

    class Config:
        from_attributes = True


# ==================== Market Overview ====================
class MarketOverviewResponse(BaseModel):
    total_volume: float
    total_turnover: float
    gainers_count: int
    losers_count: int
    unchanged_count: int
    last_updated: datetime
    top_gainers: List[StockResponse] = []
    top_losers: List[StockResponse] = []
    most_active: List[StockResponse] = []


# ==================== Search ====================
class SearchResult(BaseModel):
    symbol: str
    name: str
    sector: str
    price: float


# ==================== Suggestions ====================
class Suggestion(BaseModel):
    symbol: str
    name: str
    price: float
    action: str            # "BUY" | "HOLD" | "SELL"
    reason: str
    score: float
    timing: str = ""       # when to act, e.g. "Buy within ~2 weeks (by 17 Jun)"
    horizon: str = ""      # how long to hold, e.g. "Hold 6–12 months"
    valid_until: Optional[datetime] = None


class SuggestionsResponse(BaseModel):
    buys: List[Suggestion] = []
    holds: List[Suggestion] = []
    sells: List[Suggestion] = []
    generated_at: datetime


# ==================== Trading Signal (per stock) ====================
class SignalFactor(BaseModel):
    label: str
    value: str
    sentiment: str          # "positive" | "negative" | "neutral"


class StockSignal(BaseModel):
    symbol: str
    name: str
    price: float
    action: str             # "BUY" | "HOLD" | "SELL"
    score: float            # net score, negative = bearish, positive = bullish
    confidence: str         # "Low" | "Moderate" | "High"
    summary: str
    timing: str = ""        # when to act
    horizon: str = ""       # how long to hold
    valid_until: Optional[datetime] = None
    reasons: List[str] = []
    factors: List[SignalFactor] = []
    generated_at: datetime


# ==================== Auth ====================
class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    email: Optional[str] = None
