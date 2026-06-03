# DSE Investor Intelligence Platform

A full-stack web platform for investors on the **Dar es Salaam Stock Exchange (DSE)** —
the "TradingView for DSE investors." Track stocks, view 5-year historical performance and
charts, analyse dividends, compare sectors, manage portfolios, build watchlists and set
price alerts.

- **backend/** — FastAPI + SQLAlchemy (SQLite) REST API
- **frontend/** — Next.js (App Router) + TypeScript + TailwindCSS + Recharts

---

## Quick start (one command)

```bash
./start.sh
```

This starts both services and prints the URLs:

- Frontend: **http://localhost:3000**
- Backend API: **http://localhost:8000**  (interactive docs at **/docs**)

Press `Ctrl+C` to stop both. First run installs dependencies, seeds the database and
builds the frontend, so it takes a few minutes; subsequent runs are fast.

**Demo login:** `demo@dse.co.tz` / `demo1234` (comes pre-loaded with a portfolio,
a watchlist and alerts).

---

## Running the services individually

### Backend
```bash
cd backend
./run.sh
# or manually:
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed          # first time only: seed stocks + history + demo data
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
./run.sh
```

---

## What the platform includes

| Page | Route | Features |
|------|-------|----------|
| Market Overview | `/` | Gainers/losers, total volume & turnover, market breadth, top movers, most active, announcements, **Refresh market** button, **Investment Suggestions** (buy/sell ideas when logged in) |
| Stocks | `/stocks` | All listed companies, filter by name/sector |
| Stock Detail | `/stocks/{symbol}` | Price & volume charts (1M–MAX), 1/3/5-year & all-time returns, volatility, key stats, dividend history, announcements, quick actions (watchlist, alerts) |
| Sectors | `/sectors` | Sector performance, leaders and comparison |
| Portfolio | `/portfolio` | Buy/sell, summary cards (value, invested, P/L, cash), holdings, best performers, allocation |
| Watchlist | `/watchlist` | Create lists, add/remove stocks, live prices |
| Alerts | `/alerts` | Price alerts (above/below), active & triggered |
| Auth | `/login`, `/register` | JWT authentication |

Global stock search is in the top navigation bar.

### Key API endpoints
`/api/stocks`, `/api/stocks/{symbol}`, `/api/stocks/{symbol}/history`,
`/api/stocks/{symbol}/analytics`, `/api/stocks/{symbol}/dividends`,
`/api/market/overview`, `/api/market/refresh` (update prices), `/api/sectors`,
`/api/search`, `/api/suggestions` (buy/sell ideas, auth), `/api/portfolio`,
`/api/watchlist`, `/api/alerts`, `/auth/register`, `/auth/login`, `/auth/me`.

---

## Data & the DSE scraper

The database is seeded with the listed DSE companies, ~5.5 years of daily price history,
dividend records and announcements (see `backend/app/seed.py`).

### Using REAL DSE data

`backend/app/scraper.py` is the **daily market-data import** service. The source is
chosen with `DSE_DATA_SOURCE`:

| `DSE_DATA_SOURCE` | Behaviour |
|---|---|
| `synthetic` (default) | Demo mode — simulates a trading day. No network/keys needed. |
| `eodhd` | **Real DSE OHLCV** via the EODHD market-data API (needs `EODHD_API_KEY`). |

Why EODHD: the DSE's own real-time feed (data.dse.co.tz) is a paid/contracted product
and the public dse.co.tz pages render prices with JavaScript, so EODHD's clean JSON API
(`{SYMBOL}.DSE`) is the most practical drop-in for real data. Any other provider — or the
official DSE feed once you have a contract — plugs in the same way (return `PriceRecord`s).

Configure the source in **`backend/.env`** (loaded automatically; keep it private):

```ini
DSE_DATA_SOURCE=eodhd
EODHD_API_KEY=your_key_here       # from eodhd.com
EODHD_EXCHANGE=DSE
```

Then:

```bash
cd backend && source .venv/bin/activate
python -m app.scraper --bootstrap           # one-time: replace history with REAL OHLCV
python -m app.scraper                        # daily: import the latest prices
```

#### EODHD plan notes (important)

The free tier works but has limits that shape the integration:

- **No bulk endpoint** (`eod-bulk-last-day` returns HTTP 423). The scraper detects this
  and falls back to **per-symbol end-of-day** (`eod/{SYMBOL}.DSE`), ~1 API call per stock.
- **History capped at 1 year.** `--bootstrap` will load ~1y of real OHLCV; 3-year and
  5-year returns then show as empty (analytics returns null when history doesn't cover
  the window) — this is intentional.
- **~20 API calls/day.** With 18 tracked stocks a per-symbol refresh nearly uses the daily
  quota. For frequent/automatic updates, upgrade to a plan that includes the **bulk** endpoint
  (one call refreshes the whole exchange) — the code already prefers it when available.
- DSE **real-time** quotes return `NA` on the free plan, so end-of-day is the source used.

DSE tickers map 1:1 to EODHD codes (CRDB, NMB, TPCC, KCB, …), so no symbol mapping is needed.

With a live source configured, the **Refresh market** button and `POST /api/market/refresh`
also pull real prices.

**Efficient & automatic (no lag):** the daily job fetches the latest prices for the *whole
exchange in a single bulk API call* (`eod-bulk-last-day` — no per-stock requests, no PDF
report downloads) and only writes new/changed rows. Ingestion is fully decoupled from
request serving: the API only ever reads the local DB, so pages stay fast no matter what
the feed is doing.

Turn on automatic background importing (runs in a daemon thread, never blocks requests):

```bash
export DSE_AUTO_IMPORT=1                 # enable the scheduler
# default: runs Mon–Fri at 17:00 (after market close)
export DSE_IMPORT_INTERVAL_MIN=15        # OR poll every 15 min (intraday feeds)
```

Prefer external cron for production (more robust than in-process scheduling):

```cron
0 17 * * 1-5  cd /path/to/backend && DSE_DATA_SOURCE=eodhd EODHD_API_KEY=xxx .venv/bin/python -m app.scraper
```

The database is otherwise seeded with simulated data (`backend/app/seed.py`) so the app
works out of the box without any external account.

---

## Note on the Next.js compiler (WASM fallback)

On some machines/kernels the prebuilt **native SWC binary that Next.js ships crashes with
`SIGBUS`** during compilation. This project works around that automatically:

- `.babelrc` makes Next compile with Babel instead of native SWC.
- `next.config.js` sets `swcMinify: false` (uses Terser).
- `@next/swc-wasm-nodejs` (pure WASM SWC) is used for the build; the npm scripts set
  `NEXT_FORCE_WASM=1` and `scripts/fix-next-swc.js` (a `postinstall` hook) patches Next's
  loader to prefer the WASM compiler.

If your machine's native SWC works fine, this is harmless. The `frontend/run.sh` script
does a one-time production build and serves it with `next start` (the WASM dev server can
be unreliable on affected kernels).

## Requirements
- Python 3.11+
- Node.js 18+ and npm
